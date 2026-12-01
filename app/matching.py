from functools import lru_cache
from pathlib import Path

import numpy as np
import torch

from app import config, db
from app.embedding import embed_text
from app.preprocess import attribute_prompts, clean, expand, extract_attributes


@lru_cache(maxsize=256)
def _embed_prompt(prompt: str) -> torch.Tensor:
    """Embed (and cache) a single attribute prompt."""
    return embed_text(prompt)


def _attribute_score(gallery: torch.Tensor, prompts: list[str]) -> torch.Tensor:
    prompt_vectors = torch.cat([_embed_prompt(prompt) for prompt in prompts], dim=0)
    return (gallery @ prompt_vectors.T).mean(dim=1)


def score_items(
    description: str,
    gallery: torch.Tensor,
    alpha: float | None = None,
) -> torch.Tensor:
    """Return hybrid CLIP + attribute scores for a description against a gallery."""
    query = embed_text(expand(clean(description)))
    cosine = (gallery @ query.T).squeeze(1)

    prompts = attribute_prompts(extract_attributes(description))
    if prompts:
        weight = config.ALPHA if alpha is None else alpha
        return weight * cosine + (1 - weight) * _attribute_score(gallery, prompts)
    return cosine


def search(
    description: str,
    k: int = 5,
    place: str | None = None,
    alpha: float | None = None,
) -> list[dict]:
    rows = db.list_items(status="unclaimed", include_embedding=True)
    if place is not None:
        target = place.strip().casefold()
        if target:
            rows = [
                row for row in rows
                if (row["place"] or "").strip().casefold() == target
            ]
    if not rows:
        return []

    gallery = torch.from_numpy(
        np.stack([row["embedding"] for row in rows]).astype(np.float32)
    )
    scores = score_items(description, gallery, alpha=alpha)

    top = torch.topk(scores, k=min(k, len(scores)))

    results = []
    for index, score in zip(top.indices.tolist(), top.values.tolist()):
        row = rows[index]
        results.append(
            {
                "item_id": row["item_id"],
                "score": float(score),
                "image_url": f"/images/{Path(row['image_path']).name}",
                "place": row["place"],
                "note": row["note"],
            }
        )
    return results
