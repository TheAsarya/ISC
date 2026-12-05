"""Pure output geometry and deliberately conservative advisory predictions."""

from dataclasses import replace

import pytest

from isc.core.image_status import image_status
from isc.core.models import CropRect, ImageRequirements
from isc.core.processing import Recipe, processing_geometry


@pytest.mark.parametrize(
    "mode,source,upscale,expected,warning",
    [
        ("fit", (400, 200), False, (100, 50), True),
        ("crop", (400, 200), False, (100, 100), False),
        ("pad", (400, 200), False, (100, 100), False),
        ("crop", (50, 60), False, (50, 50), True),
        ("crop", (50, 60), True, (100, 100), False),
        ("fit", (50, 60), False, (50, 60), True),
    ],
)
def test_geometry_and_advice_do_not_blanket_clear_mismatches(
    mode, source, upscale, expected, warning
):
    recipe = Recipe(resize=mode, width=100, height=100, allow_upscale=upscale)
    assert processing_geometry(*source, recipe).output_size == expected
    status = image_status(*source, "PNG", False, recipe, ImageRequirements(100, 100, "any"))
    assert bool(status.warnings) == warning
    if mode == "pad":
        assert any("content fills" in line for line in status.information)
    if warning and not upscale:
        assert any("Upscaling is disabled" in line for line in status.warnings)


def test_manual_crop_rounding_edges_and_source_vs_output():
    recipe = Recipe(crop=CropRect(0.1, 0.2, 0.3, 0.4))
    geometry = processing_geometry(101, 67, recipe)
    assert geometry.crop_box == (10, 13, 40, 40) and geometry.output_size == (30, 27)
    status = image_status(101, 67, "PNG", False, recipe, ImageRequirements(30, 27))
    assert not status.warnings and "Will be manually cropped." in status.information
    assert "Oriented source: 101×67" in status.details and "30×27" in status.details
    edge = processing_geometry(101, 67, replace(recipe, crop=CropRect(0.999, 0.999, 0.001, 0.001)))
    assert edge.crop_box == (100, 66, 101, 67) and edge.output_size == (1, 1)


@pytest.mark.parametrize(
    "format,removal,expected",
    [("jpeg", True, "opaque"), ("png", True, "unknown"), ("png", False, "opaque")],
)
def test_removal_is_not_transparency_evidence(format, removal, expected):
    status = image_status(
        200,
        100,
        "PNG",
        False,
        Recipe(format=format, remove_background=removal),
        ImageRequirements(transparency="required"),
    )
    assert any(expected in w for w in status.warnings)


def test_cropping_alpha_unknown_padding_geometry_and_unknown_sources():
    status = image_status(
        200,
        100,
        "PNG",
        True,
        Recipe(crop=CropRect(0, 0, 0.5, 1)),
        ImageRequirements(transparency="required"),
    )
    assert any("unknown" in w for w in status.warnings)
    padded = image_status(
        200,
        100,
        "PNG",
        False,
        Recipe(resize="pad", width=100, height=100, background="#00000000"),
        ImageRequirements(transparency="required"),
    )
    assert not padded.warnings
    unknown = image_status(
        None, None, None, None, Recipe(crop=CropRect(0, 0, 0.5, 1)), ImageRequirements(100, 100)
    )
    assert any("unknown" in w for w in unknown.warnings)
    invalid = image_status(200, 100, "PNG", True, Recipe(resize="fit"), None)
    assert "requires target" in invalid.warnings[0]
