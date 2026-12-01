"""Offline evaluation of the hybrid matcher on eval/testset.

Run with: python -m eval.evaluate
"""

import csv
import time
from pathlib import Path

import torch

EVAL_DIR = Path(__file__).resolve().parent
QUERIES_CSV = EVAL_DIR / "testset" / "queries.csv"
IMAGES_DIR = EVAL_DIR / "testset" / "images"
RESULTS_CSV = EVAL_DIR / "results.csv"
FAILURES_CSV = EVAL_DIR / "failures.csv"
ABSENT_QUERIES_CSV = EVAL_DIR / "testset" / "absent_queries.csv"
CALIBRATION_CSV = EVAL_DIR / "calibration.csv"

ALPHAS = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5]
METRIC_KS = (1, 3, 5)
CALIBRATION_ALPHA = 0.7


def recall_at_k(ranks: list[int], k: int) -> float:
    """Fraction of queries whose correct item is ranked at k or better."""
    if not ranks:
        return 0.0
    return sum(rank <= k for rank in ranks) / len(ranks)


def mrr(ranks: list[int]) -> float:
    """Mean reciprocal rank of the correct item."""
    if not ranks:
        return 0.0
    return sum(1.0 / rank for rank in ranks) / len(ranks)


def load_queries() -> list[dict]:
    """Read queries.csv (columns: query, correct_image), skipping empty queries."""
    queries = []
    with QUERIES_CSV.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            query = (row.get("query") or "").strip()
            correct_image = (row.get("correct_image") or "").strip()
            if not query:
                continue
            queries.append({"query": query, "correct_image": correct_image})
    return queries


def load_images() -> list[Path]:
    """Return the image files in the testset images folder, sorted by name."""
    if not IMAGES_DIR.is_dir():
        raise SystemExit(f"Images folder not found: {IMAGES_DIR}")
    images = sorted(
        path
        for path in IMAGES_DIR.iterdir()
        if path.is_file() and path.suffix.casefold() in {".jpg", ".jpeg", ".png", ".webp"}
    )
    if len(images) < 5:
        raise SystemExit(
            f"Need at least 5 images in {IMAGES_DIR}, found {len(images)}."
        )
    return images


def validate_queries(queries: list[dict], images: list[Path]) -> None:
    """Ensure every correct_image refers to a real file in the images folder."""
    names = {path.name for path in images}
    missing = [
        entry["correct_image"]
        for entry in queries
        if entry["correct_image"] not in names
    ]
    if missing:
        listed = ", ".join(sorted(set(missing)))
        raise SystemExit(
            f"correct_image not found in {IMAGES_DIR}: {listed}"
        )


def load_absent_queries() -> list[str]:
    """Read absent_queries.csv (column: query), or return [] when it is missing."""
    if not ABSENT_QUERIES_CSV.is_file():
        return []
    queries = []
    with ABSENT_QUERIES_CSV.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            query = (row.get("query") or "").strip()
            if query:
                queries.append(query)
    return queries


def calibrate(score, present: list[dict], absent: list[str],
              gallery: torch.Tensor) -> list[dict]:
    """Record top-1 scores for present vs absent queries and suggest a threshold."""
    rows = []
    for entry in present:
        with torch.no_grad():
            top1 = score(entry["query"], gallery, alpha=CALIBRATION_ALPHA).max()
        rows.append({"type": "present", "query": entry["query"],
                     "top1_score": float(top1)})
    for query in absent:
        with torch.no_grad():
            top1 = score(query, gallery, alpha=CALIBRATION_ALPHA).max()
        rows.append({"type": "absent", "query": query, "top1_score": float(top1)})

    present_scores = [row["top1_score"] for row in rows if row["type"] == "present"]
    absent_scores = [row["top1_score"] for row in rows if row["type"] == "absent"]
    if not present_scores or not absent_scores:
        return rows

    p_min, p_mean = min(present_scores), sum(present_scores) / len(present_scores)
    a_max, a_mean = max(absent_scores), sum(absent_scores) / len(absent_scores)

    print(f"\nCalibration (alpha={CALIBRATION_ALPHA:.1f}, "
          f"{len(present_scores)} present / {len(absent_scores)} absent)")
    print(f"  Present top-1: min={p_min:.3f}  mean={p_mean:.3f}")
    print(f"  Absent  top-1: max={a_max:.3f}  mean={a_mean:.3f}")
    if a_max < p_min:
        print(f"  Recommended LOW_CONFIDENCE = {(a_max + p_min) / 2:.3f}")
    else:
        print("  WARNING: absent and present top-1 scores overlap "
              "(max absent >= min present); no clean threshold.")
    return rows


def _format_table(rows: list[dict]) -> str:
    header = (
        "| alpha | Recall@1 | Recall@3 | Recall@5 | MRR "
        "| Latency (ms/query) | No-attribute queries |"
    )
    separator = "|" + "---|" * 7
    lines = [header, separator]
    for row in rows:
        lines.append(
            f"| {row['alpha']:.1f} "
            f"| {row['recall@1']:.3f} "
            f"| {row['recall@3']:.3f} "
            f"| {row['recall@5']:.3f} "
            f"| {row['mrr']:.3f} "
            f"| {row['latency_ms']:.2f} "
            f"| {row['no_attributes']} |"
        )
    return "\n".join(lines)


def evaluate() -> None:
    from app.embedding import embed_image
    from app.matching import score_items
    from app.preprocess import attribute_prompts, extract_attributes

    queries = load_queries()
    if not queries:
        raise SystemExit(f"No usable queries found in {QUERIES_CSV}")
    images = load_images()
    validate_queries(queries, images)

    name_to_index = {path.name: index for index, path in enumerate(images)}
    gallery = torch.cat([embed_image(path) for path in images], dim=0)

    # Warm-up: pay the one-off model/query cost before any timing.
    with torch.no_grad():
        score_items(queries[0]["query"], gallery, alpha=ALPHAS[0])

    calibration_rows = calibrate(
        score_items, queries, load_absent_queries(), gallery
    )
    if calibration_rows:
        with CALIBRATION_CSV.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle, fieldnames=["type", "query", "top1_score"]
            )
            writer.writeheader()
            writer.writerows(calibration_rows)
        print(f"Saved {CALIBRATION_CSV}")

    no_attributes = sum(
        1
        for entry in queries
        if not attribute_prompts(extract_attributes(entry["query"]))
    )

    results: list[dict] = []
    failures_by_alpha: dict[float, list[dict]] = {}

    for alpha in ALPHAS:
        ranks: list[int] = []
        failures: list[dict] = []
        elapsed_total = 0.0

        for entry in queries:
            start = time.perf_counter()
            with torch.no_grad():
                scores = score_items(entry["query"], gallery, alpha=alpha)
            elapsed_total += time.perf_counter() - start

            order = torch.argsort(scores, descending=True).tolist()
            correct = name_to_index[entry["correct_image"]]
            rank = order.index(correct) + 1
            ranks.append(rank)

            if rank > 1:
                top_three = [images[index].name for index in order[:3]]
                failures.append(
                    {
                        "query": entry["query"],
                        "correct_image": entry["correct_image"],
                        "top_1": top_three[0] if len(top_three) > 0 else "",
                        "top_2": top_three[1] if len(top_three) > 1 else "",
                        "top_3": top_three[2] if len(top_three) > 2 else "",
                    }
                )

        results.append(
            {
                "alpha": alpha,
                "recall@1": recall_at_k(ranks, 1),
                "recall@3": recall_at_k(ranks, 3),
                "recall@5": recall_at_k(ranks, 5),
                "mrr": mrr(ranks),
                "latency_ms": (elapsed_total / len(queries)) * 1000,
                "no_attributes": no_attributes,
            }
        )
        failures_by_alpha[alpha] = failures

    print(_format_table(results))

    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)

    best = max(results, key=lambda row: row["mrr"])
    with FAILURES_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["query", "correct_image", "top_1", "top_2", "top_3"],
        )
        writer.writeheader()
        writer.writerows(failures_by_alpha[best["alpha"]])

    print(f"\nSaved {RESULTS_CSV}")
    print(f"Best alpha by MRR: {best['alpha']:.1f} -> saved {FAILURES_CSV}")


if __name__ == "__main__":
    evaluate()
