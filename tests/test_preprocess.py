from app.preprocess import (
    attribute_prompts,
    clean,
    expand,
    extract_attributes,
)


def test_extract_attributes_finds_colour_brand_and_type():
    attrs = extract_attributes("black bag with a red thing, lenovo laptop inside")

    assert "black" in attrs["colours"]
    assert "lenovo" in attrs["brands"]
    assert "bag" in attrs["item_types"]


def test_extract_attributes_longest_match_wins():
    attrs = extract_attributes("my blue water bottle")

    assert "water bottle" in attrs["item_types"]
    assert "blue" in attrs["colours"]


def test_clean_removes_filler_only():
    cleaned = clean("I lost my  Black   Bag!, please help")

    assert cleaned == "black bag"


def test_expand_wraps_cleaned_text():
    assert expand("I lost my black bag") == "a photo of black bag"


def test_attribute_prompts_with_colour_and_brand():
    prompts = attribute_prompts(
        {"colours": ["black"], "item_types": ["bag"], "brands": ["lenovo"]}
    )

    assert "a lenovo bag" in prompts
    assert "a black bag" in prompts
    assert len(prompts) <= 4


def test_attribute_prompts_colour_only():
    assert attribute_prompts(
        {"colours": ["red"], "item_types": [], "brands": []}
    ) == ["a red object"]


def test_attribute_prompts_empty():
    assert attribute_prompts({"colours": [], "item_types": [], "brands": []}) == []
