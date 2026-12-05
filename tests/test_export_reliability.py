"""Active-reference protection and actual output reporting with generated images only."""

import os
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("PIL")
from PIL import Image

from isc.core.models import (
    AssetReference,
    CropRect,
    ImageRequirements,
    PathReference,
    ProcessingPreferences,
    SlotId,
    SlotProcessing,
)
from isc.core.operations import (
    add_set,
    assign_asset,
    change_count,
    create_project,
    register_template,
)
from isc.core.processing import set_slot_processing
from isc.services import exporting, processing
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.exporting import checked_destination, execute_export, prepare_export
from isc.services.persistence import load_project, reference_path, save_project
from isc.services.projects import parse_template


@pytest.fixture
def document(tmp_path):
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    kind = replace(
        template.image_types[0],
        filename_pattern="portrait-{index}.{ext}",
        requirements=ImageRequirements(64, 64, "required"),
        cardinality=replace(template.image_types[0].cardinality, maximum=2),
    )
    template = replace(template, image_types=(kind,))
    project = create_project("reliability", "Reliability", PathReference("project", "output"))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    path = tmp_path / "project.json"
    source = tmp_path / "source.png"
    Image.new("RGBA", (200, 100), (20, 120, 190, 128)).save(source)
    assign_local_image(project, path, SlotId("one", "portrait", 1), source)
    return save_project(project, path)


def choices(review):
    return {
        i.key: "omit"
        if i.blockers
        else "replace"
        if i.existing in {"different", "unknown"}
        else "copy"
        for i in review.items
    }


def test_shared_and_other_set_sources_protected_with_full_context(document):
    project = document.project
    asset = project.assets[0]
    change_count(project, "one", "portrait", 2)
    assign_asset(project, SlotId("one", "portrait", 2), asset.id)
    add_set(project, "two", project.sets[0].template_id)
    assign_asset(project, SlotId("two", "portrait", 1), asset.id)
    source = reference_path(asset.reference, document.path)
    with pytest.raises(ValueError) as caught:
        checked_destination(source.parent, source.name, document)
    message = str(caught.value)
    assert str(source) in message and "assigned source" in message and asset.id in message
    assert "one/portrait/2" in message and "two/portrait/1" in message
    source.unlink()
    with pytest.raises(ValueError, match="assigned source"):
        checked_destination(source.parent, source.name, document)  # Missing still protected.


def test_orphan_path_not_reserved_or_pruned_and_original_survives(document):
    first = prepare_export(document).items[0]
    first.destination.parent.mkdir(parents=True)
    Image.new("RGB", (64, 64), "red").save(first.destination)
    orphan = replace(
        document.project.assets[0],
        id="orphan",
        reference=AssetReference("local", "absolute", str(first.destination)),
    )
    document.project.assets.append(orphan)
    document = save_project(document.project, document.path)
    review = prepare_export(document)
    assert not review.items[0].blockers
    result = execute_export(review, choices(review))
    assert (
        result.complete
        and review.items[0].destination.read_bytes() == review.items[0].source.read_bytes()
    )
    assert review.items[0].source.exists() and orphan in result.document.project.assets


def make_derivative(document):
    document.project.output = replace(
        document.project.output,
        processing=ProcessingPreferences(active=True, resize="pad", width=64, height=64),
    )
    saved = save_project(document.project, document.path)
    review = prepare_export(saved)
    assert execute_export(review, choices(review)).complete
    return load_project(document.path)


def test_owned_derivative_replacement_agrees_at_every_phase(document):
    document = make_derivative(document)
    asset_id = document.project.sets[0].assignments[0].asset_id
    asset = next(a for a in document.project.assets if a.id == asset_id)
    original = reference_path(asset.original_reference, document.path)
    before = original.read_bytes()
    document.project.output = replace(
        document.project.output,
        processing=ProcessingPreferences(active=True, resize="pad", width=32, height=32),
    )
    document = save_project(document.project, document.path)
    review = prepare_export(document)
    assert not review.items[0].blockers and review.items[0].existing == "unknown"
    result = execute_export(review, choices(review))
    assert result.complete
    with Image.open(review.items[0].destination) as output:
        assert output.size == (32, 32)
    assert original.read_bytes() == before
    with pytest.raises(ValueError, match="retained original"):
        checked_destination(
            original.parent,
            original.name,
            document,
            **exporting.destination_context(document, review.items[0]),
        )


def test_derivative_exception_cannot_bypass_another_assigned_source(document):
    document = make_derivative(document)
    asset = next(
        a
        for a in document.project.assets
        if a.id == document.project.sets[0].assignments[0].asset_id
    )
    add_set(document.project, "two", document.project.sets[0].template_id)
    other = replace(asset, id="other-source", original_reference=None, is_derivative=None)
    document.project.assets.append(other)
    assign_asset(document.project, SlotId("two", "portrait", 1), other.id)
    review = prepare_export(document, {"one"})
    assert "assigned source" in review.items[0].blockers[0]
    assert "two/portrait/1" in review.items[0].blockers[0]


def test_hardlink_alias_and_managed_storage_remain_protected(document, tmp_path):
    source = reference_path(document.project.assets[0].reference, document.path)
    alias = tmp_path / "alias.png"
    os.link(source, alias)
    with pytest.raises(ValueError) as caught:
        checked_destination(tmp_path, alias.name, document)
    assert str(source) in str(caught.value) and str(alias) in str(caught.value)
    with pytest.raises(ValueError, match="project-managed storage"):
        checked_destination(tmp_path, "assets/sha256/output.png", document)
    with pytest.raises(ValueError, match="project file"):
        checked_destination(tmp_path, document.path.name, document)
    managed = tmp_path / "assets/sha256/owned.png"
    managed.parent.mkdir(parents=True)
    managed.write_bytes(source.read_bytes())
    document.project.assets.append(
        replace(
            document.project.assets[0],
            id="orphan-managed",
            reference=AssetReference("local", "absolute", str(managed)),
        )
    )
    managed_alias = tmp_path / "managed-alias.png"
    os.link(managed, managed_alias)
    with pytest.raises(ValueError, match="project-managed storage alias"):
        checked_destination(tmp_path, managed_alias.name, document)


@pytest.mark.parametrize("change", ["source", "destination", "project", "during publication"])
def test_post_review_changes_fail_without_replacing_output(document, monkeypatch, change):
    review = prepare_export(document)
    item = review.items[0]
    if change == "source":
        item.source.write_bytes(item.source.read_bytes() + b"change")
    elif change == "destination":
        item.destination.parent.mkdir(parents=True)
        item.destination.write_bytes(b"new output since review")
    elif change == "project":
        document.path.write_bytes(document.path.read_bytes() + b" ")
    else:
        original_copy = exporting.shutil.copy2

        def altered(*a, **k):
            result = original_copy(*a, **k)
            item.source.write_bytes(item.source.read_bytes() + b"changed during copy")
            return result

        monkeypatch.setattr(exporting.shutil, "copy2", altered)
    result = execute_export(review, choices(review))
    assert result.outcomes[-1].status == "failed"
    assert item.destination.exists() == (change == "destination")
    if item.destination.exists():
        assert item.destination.read_bytes() == b"new output since review"


@pytest.mark.parametrize(
    "resize,upscale,order,crop,expected_warning",
    [
        ("none", False, "after", CropRect(0, 0, 0.32, 0.64), False),
        ("fit", False, "after", None, True),
        ("crop", False, "before", None, False),
        ("pad", False, "after", None, False),
        ("fit", True, "after", None, True),
        ("crop", True, "before", CropRect(0.1, 0.1, 0.5, 0.5), False),
    ],
)
def test_predictions_replaced_by_verified_output_not_source_mismatches(
    document, monkeypatch, resize, upscale, order, crop, expected_warning
):
    def fake_upscale(image, *a, **k):
        return image.resize((image.width * 4, image.height * 4))

    monkeypatch.setattr(processing, "UPSCALER", SimpleNamespace(upscale=fake_upscale))
    document.project.output = replace(
        document.project.output,
        processing=ProcessingPreferences(
            active=True, resize=resize, width=64, height=64, ai_upscale=upscale
        ),
    )
    set_slot_processing(
        document.project.sets[0], SlotProcessing("portrait", 1, crop=crop, crop_order=order)
    )
    review = prepare_export(document)
    item = review.items[0]
    assert not item.blockers and any("Source observation: Width 200" in s for s in item.information)
    dimensional = [
        s
        for s in item.output_warnings
        if any(word in s.lower() for word in ("width", "height", "aspect"))
    ]
    assert bool(dimensional) == expected_warning
    # Transparency may remain unknown in review; only verified pixels clear that advisory.
    result = execute_export(review, choices(review))
    assert result.complete and bool(item.all_warnings) == expected_warning
    assert any("Verified output:" in s for s in item.output_information)
    assert all("Predicted" not in s for s in item.output_warnings)
    assert all("Width 200" not in s for s in item.all_warnings)


@pytest.mark.parametrize("transparent", [False, True])
def test_removal_transparency_unknown_until_actual_output(document, monkeypatch, transparent):
    def remove(image, *a, **k):
        image = image.copy()
        image.putalpha(100 if transparent else 255)
        return image

    monkeypatch.setattr(processing, "REMOVER", SimpleNamespace(remove=remove))
    document.project.output = replace(
        document.project.output,
        processing=ProcessingPreferences(
            active=True, resize="crop", width=64, height=64, remove_background=True
        ),
    )
    review = prepare_export(document)
    assert any("unknown" in s for s in review.items[0].output_warnings)
    assert execute_export(review, choices(review)).complete
    assert bool(review.items[0].all_warnings) is not transparent


def test_effective_resolution_advisory_survives_correct_dimensions(document):
    source = reference_path(document.project.assets[0].reference, document.path)
    Image.new("RGBA", (16, 16), (20, 90, 150, 128)).save(source)
    document.project.output = replace(
        document.project.output,
        processing=ProcessingPreferences(
            active=True,
            resize="fit",
            width=64,
            height=64,
            allow_upscale=True,
        ),
    )
    review = prepare_export(document)
    assert execute_export(review, choices(review)).complete
    assert review.items[0].output_warnings == []  # Verified geometry/alpha conform.
    assert len(review.items[0].all_warnings) == 1
    assert "effective source resolution" in review.items[0].all_warnings[0]
