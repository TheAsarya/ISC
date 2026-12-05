"""Pixel order, persistence, preflight and reviewed partial export, without real inference."""

import io
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("PIL")
from PIL import Image, ImageOps

from isc.core.models import CropRect, PathReference, ProcessingPreferences, SlotId, SlotProcessing
from isc.core.operations import add_set, change_count, create_project, register_template
from isc.core.processing import (
    Recipe,
    effective_recipe,
    processing_geometry,
    set_slot_processing,
)
from isc.services import processing, super_resolution, vulkan
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.exporting import execute_export, prepare_export
from isc.services.persistence import ProjectDocument, load_project, save_project
from isc.services.projects import parse_template, project_data


@pytest.mark.parametrize("order", ["before", "after"])
@pytest.mark.parametrize("ai", [False, True])
@pytest.mark.parametrize("removal", [False, True])
@pytest.mark.parametrize("crop", [None, CropRect(0.13, 0.17, 0.61, 0.57)])
def test_oriented_fractional_region_order_and_framing(
    tmp_path, monkeypatch, order, ai, removal, crop
):
    path = tmp_path / "oriented.png"
    image = Image.new("RGBA", (19, 13))
    image.putdata([(x * 11, y * 17, (x + y) * 7, 157) for y in range(13) for x in range(19)])
    exif = Image.Exif()
    exif[274] = 6
    image.save(path, exif=exif)
    original = path.read_bytes()
    calls = []

    def upscale(image, *args, **kwargs):
        calls.append(("upscale", image.size))
        return image.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST)

    def remove(image, *args, **kwargs):
        calls.append(("removal", image.size))
        return image

    monkeypatch.setattr(processing, "UPSCALER", SimpleNamespace(upscale=upscale))
    recipe = Recipe(
        format="png", ai_upscale=ai, remove_background=removal, crop=crop, crop_order=order
    )
    geometry = processing_geometry(13, 19, recipe)
    result = processing.render_uncached(path, recipe, remover=SimpleNamespace(remove=remove))
    expected_calls = []
    if ai:
        expected_calls.append(("upscale", geometry.neural_input_size))
    if removal:
        expected_calls.append(("removal", geometry.intermediate_size))
    assert calls == expected_calls
    with Image.open(path) as source:
        expected = ImageOps.exif_transpose(source).convert("RGBA")
        if geometry.source_crop_box:
            expected = expected.crop(geometry.source_crop_box)
        if ai:
            expected = expected.resize(
                (expected.width * 4, expected.height * 4), Image.Resampling.NEAREST
            )
    if result.payload is None:
        assert crop is None and not ai and not removal
        assert (result.width, result.height) == (13, 19)
        assert path.read_bytes() == original
        return
    with Image.open(io.BytesIO(result.payload)) as output:
        assert output.size == geometry.output_size == expected.size
        assert output.tobytes() == expected.tobytes()  # Same selected pixels; crop exactly once.
    assert path.read_bytes() == original


def test_both_backends_accept_long_side_and_retain_dynamic_limits(monkeypatch):
    monkeypatch.setattr(super_resolution, "available_memory", lambda: None)
    monkeypatch.setattr(vulkan.shutil, "disk_usage", lambda p: SimpleNamespace(free=10**12))
    for dimensions in [(5000, 2), (2500, 1000)]:
        assert super_resolution.resource_estimate(*dimensions) > 0
        assert vulkan.resource_check(*dimensions) > 0
    for function in (super_resolution.resource_estimate, vulkan.resource_check):
        with pytest.raises(ValueError, match="40,000,000"):
            function(2_500_001, 1)
    monkeypatch.setattr(super_resolution, "available_memory", lambda: 1024)
    with pytest.raises(ValueError, match="memory"):
        vulkan.resource_check(100, 100)
    monkeypatch.setattr(super_resolution, "resource_estimate", lambda *a: 100)
    with pytest.raises(ValueError, match="oriented source"):
        super_resolution.check_resources(
            1, 1, super_resolution.ExecutionOptions("cpu"), source_size=(50, 50)
        )


@pytest.fixture
def document(tmp_path):
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    template = replace(template, image_types=(template.image_types[0],))
    project = create_project("crop-order", "Crop order", PathReference("project", "output"))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    return ProjectDocument(project, tmp_path / "project.json")


def test_omission_inheritance_slot_override_and_reduction_safeguard(document):
    project = document.project
    instance = project.sets[0]
    image_type = project.templates[0].template.image_types[0]
    assert effective_recipe(project, instance, image_type, 1).crop_order == "after"
    assert "crop_order" not in project_data(project)["output"]["processing"]
    project.output = replace(
        project.output, processing=ProcessingPreferences(active=True, crop_order="before")
    )
    assert effective_recipe(project, instance, image_type, 1).crop_order == "before"
    instance.overrides["processing"] = {"active": True, "crop_order": "after"}
    assert effective_recipe(project, instance, image_type, 1).crop_order == "after"
    instance.overrides["image_types"] = {
        image_type.id: {"processing": {"active": True, "crop_order": "before"}}
    }
    assert effective_recipe(project, instance, image_type, 1).crop_order == "before"
    set_slot_processing(instance, SlotProcessing(image_type.id, 1, crop_order="after"))
    assert effective_recipe(project, instance, image_type, 1).crop_order == "after"
    save_project(project, document.path)
    assert project_data(load_project(document.path).project) == project_data(project)
    # Crop order alone counts as a meaningful customization on an optional trailing slot.
    optional = replace(
        image_type, cardinality=replace(image_type.cardinality, minimum=0, maximum=2)
    )
    project.templates[0] = replace(
        project.templates[0],
        template=replace(project.templates[0].template, image_types=(optional,)),
    )
    assert not change_count(project, instance.id, image_type.id, 0).accepted


@pytest.mark.parametrize("scope", ["project", "set", "image type", "slot"])
def test_current_contract_rejects_uninterpretable_crop_orders(document, scope):
    from jsonschema import ValidationError

    from isc.services.contracts import validate

    data = project_data(document.project)
    if scope == "project":
        target = data["output"]["processing"]
    elif scope == "slot":
        target = {"image_type_id": "portrait", "index": 1}
        data["sets"][0]["slot_processing"] = [target]
    else:
        layer = data["sets"][0]["overrides"]
        if scope == "image type":
            layer = layer.setdefault("image_types", {}).setdefault("portrait", {})
        target = layer.setdefault("processing", {"active": True})
    for bad in ("sometimes", True, 1, None):
        target["crop_order"] = bad
        with pytest.raises(ValidationError):
            validate("project", data)


def test_early_rejection_and_partial_review_without_inference(document, tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Known ineligible/review entry invoked inference")

    monkeypatch.setattr(processing, "UPSCALER", SimpleNamespace(upscale=forbidden))
    monkeypatch.setattr(processing, "REMOVER", SimpleNamespace(remove=forbidden))
    large, small = tmp_path / "large.png", tmp_path / "small.png"
    Image.new("RGB", (2000, 2000), "blue").save(large)
    Image.new("RGB", (19, 13), "red").save(small)
    blocked = Recipe(ai_upscale=True, remove_background=True, crop=CropRect(0.25, 0.25, 0.5, 0.5))
    with pytest.raises(ValueError, match="64,000,000.*40,000,000"):
        processing.render_uncached(large, blocked)
    project = document.project
    add_set(project, "two", project.sets[0].template_id)
    assign_local_image(project, document.path, SlotId("one", "portrait", 1), large)
    assign_local_image(project, document.path, SlotId("two", "portrait", 1), small)
    set_slot_processing(
        project.sets[0], SlotProcessing("portrait", 1, blocked.crop, ai_upscale=True)
    )
    before = project_data(project)
    review = prepare_export(document)
    first, second = review.items
    assert first.blockers and "64,000,000" in first.blockers[0]
    assert not second.blockers and project_data(project) == before
    decisions = {first.key: "omit", second.key: "copy"}
    with pytest.raises(ValueError, match="partial"):
        execute_export(review, decisions, partial=False)
    result = execute_export(review, decisions, partial=True)
    assert not result.complete and any(o.status == "omitted" for o in result.outcomes)
    assert second.destination.read_bytes() == small.read_bytes()
    assert not first.destination.exists() and large.exists()
    # Before order is dimensionally eligible in review, without performing any AI work.
    set_slot_processing(
        project.sets[0], replace(project.sets[0].slot_processing[0], crop_order="before")
    )
    assert not prepare_export(document).items[0].blockers
