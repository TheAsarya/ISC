"""Pure dimensional eligibility: no image/Qt/model dependencies or large allocations."""

from dataclasses import replace

import pytest

from isc.core.models import CropRect
from isc.core.processing import (
    MAX_AI_PIXELS,
    Recipe,
    processing_geometry,
    processing_limit_problem,
    upscale_problem,
)


@pytest.mark.parametrize(
    "size,pixels,allowed",
    [
        ((2_499_999, 1), 39_999_984, True),  # Adjacent representable x4 pixel counts.
        ((2500, 1000), 40_000_000, True),
        ((2_500_001, 1), 40_000_016, False),
        ((5000, 2), 160_000, True),
    ],
)
def test_inclusive_decimal_limit_and_no_blanket_side_cap(size, pixels, allowed):
    recipe = Recipe(ai_upscale=True)
    geometry = processing_geometry(*size, recipe)
    assert geometry.intermediate_size[0] * geometry.intermediate_size[1] == pixels
    assert (processing_limit_problem(*size, recipe) is None) is allowed
    assert MAX_AI_PIXELS == 40_000_000
    if not allowed:
        assert "40,000,016" in upscale_problem(*size)
        assert "40,000,000" in upscale_problem(*size)


@pytest.mark.parametrize(
    "source,crop,order,intermediate,allowed",
    [
        ((2000, 2000), CropRect(0.25, 0.25, 0.5, 0.5), "after", (8000, 8000), False),
        ((2000, 2000), CropRect(0.25, 0.25, 0.5, 0.5), "before", (4000, 4000), True),
        ((1500, 1500), None, "after", (6000, 6000), True),
        ((2000, 1500), None, "after", (8000, 6000), False),
        ((2000, 1500), None, "before", (8000, 6000), False),
    ],
)
def test_requested_examples_and_intermediate_separate_from_final(
    source, crop, order, intermediate, allowed
):
    recipe = Recipe(ai_upscale=True, crop=crop, crop_order=order, resize="pad", width=20, height=20)
    geometry = processing_geometry(*source, recipe)
    assert geometry.intermediate_size == intermediate and geometry.output_size == (20, 20)
    assert (processing_limit_problem(*source, recipe) is None) is allowed
    assert processing_limit_problem(*source, replace(recipe, ai_upscale=False)) is None


@pytest.mark.parametrize("ai", [False, True])
def test_fractional_crop_rounds_in_source_space_and_maps_identical_region(ai):
    recipe = Recipe(ai_upscale=ai, crop=CropRect(0.1, 0.2, 0.3, 0.4))
    after = processing_geometry(101, 67, recipe)
    before = processing_geometry(101, 67, replace(recipe, crop_order="before"))
    scale = 4 if ai else 1
    assert before.source_crop_box == after.source_crop_box == (10, 13, 40, 40)
    assert before.crop_box == (10, 13, 40, 40)
    assert after.crop_box == tuple(edge * scale for edge in before.crop_box)
    assert before.output_size == after.output_size == (30 * scale, 27 * scale)
    assert before.neural_input_size == (30, 27) and after.neural_input_size == (101, 67)


def test_order_alone_has_no_effect_or_ai_limit():
    recipe = Recipe(crop_order="before")
    before = processing_geometry(10000, 10000, recipe)
    after = processing_geometry(10000, 10000, replace(recipe, crop_order="after"))
    assert before == after and processing_limit_problem(10000, 10000, recipe) is None
