"""Text cleaning, prompt expansion and rule-based attribute extraction."""

import re

from app.vocab import BRANDS, COLOURS, ITEM_TYPES

# Filler phrases that add no retrieval signal. Content words are always kept.
FILLER_PHRASES = [
    "i have lost",
    "i lost my",
    "i lost",
    "i have misplaced",
    "i misplaced",
    "please help",
    "please help me",
    "help me find",
    "help me",
    "can you find",
    "looking for",
    "i am looking for",
    "im looking for",
    "my",
]


def _normalise(text: str) -> str:
    """Lowercase, replace punctuation with spaces and collapse whitespace."""
    if not text:
        return ""
    lowered = text.casefold()
    without_punctuation = re.sub(r"[^\w\s]", " ", lowered)
    return re.sub(r"\s+", " ", without_punctuation).strip()


def clean(text: str) -> str:
    """Lowercase, strip punctuation and remove filler phrases only."""
    cleaned = _normalise(text)
    for phrase in FILLER_PHRASES:
        cleaned = re.sub(
            rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", " ", cleaned
        )
    return re.sub(r"\s+", " ", cleaned).strip()


def expand(text: str) -> str:
    """Wrap cleaned text in a CLIP-friendly caption."""
    return f"a photo of {clean(text)}".strip()


def _find_terms(text: str, terms: list[str]) -> list[str]:
    """Find vocab terms in text, preferring the longest non-overlapping match."""
    matches = []
    for term in terms:
        pattern = rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])"
        for match in re.finditer(pattern, text):
            matches.append((match.start(), match.end(), term))

    # Longest first, then leftmost.
    matches.sort(key=lambda entry: (-(entry[1] - entry[0]), entry[0]))

    chosen: list[tuple[int, str]] = []
    occupied: list[tuple[int, int]] = []
    for start, end, term in matches:
        if any(start < taken_end and end > taken_start for taken_start, taken_end in occupied):
            continue
        occupied.append((start, end))
        chosen.append((start, term))

    chosen.sort(key=lambda entry: entry[0])
    return [term for _, term in chosen]


def extract_attributes(text: str) -> dict[str, list[str]]:
    """Extract colours, item types and brands from free text."""
    normalised = _normalise(text)
    return {
        "colours": _find_terms(normalised, COLOURS),
        "item_types": _find_terms(normalised, ITEM_TYPES),
        "brands": _find_terms(normalised, BRANDS),
    }


def attribute_prompts(attributes: dict[str, list[str]]) -> list[str]:
    """Build up to four short CLIP prompts from extracted attributes."""
    colours = attributes.get("colours") or []
    item_types = attributes.get("item_types") or []
    brands = attributes.get("brands") or []

    prompts: list[str] = []

    def add(prompt: str) -> None:
        if prompt not in prompts:
            prompts.append(prompt)

    if item_types:
        for item_type in item_types:
            for brand in brands[:1]:
                add(f"a {brand} {item_type}")
            for colour in colours[:2]:
                add(f"a {colour} {item_type}")
            add(f"a {item_type}")
    elif brands:
        for brand in brands:
            add(f"a {brand} object")
        for colour in colours[:2]:
            add(f"a {colour} object")
    elif colours:
        for colour in colours[:2]:
            add(f"a {colour} object")

    return prompts[:4]
