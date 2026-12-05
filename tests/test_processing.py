"""Generated-image processing, naming, retention and failure regressions; no network."""

import io
import os
import threading
from dataclasses import replace
from pathlib import Path

import pytest

if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PIL")
from PIL import Image, PngImagePlugin

from isc.core.models import (
    CropRect,
    FormatPreference,
    PathReference,
    ProcessingPreferences,
    SlotId,
    SlotProcessing,
)
from isc.core.operations import add_set, assign_asset, create_project, register_template
from isc.core.processing import Recipe, effective_recipe, largest_crop, set_slot_processing
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.exporting import execute_export, prepare_export
from isc.services.persistence import load_project, reference_path, save_project
from isc.services.processing import RENDERS, preview_output, render_uncached
from isc.services.projects import parse_template, project_data
from isc.services.web_import import Cancelled, WebInput, prepare_web_import


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "source.png"
    image = Image.new("RGBA", (200, 100), (240, 20, 10, 128))
    info = PngImagePlugin.PngInfo()
    info.add_text("parameters", "synthetic prompt, seed 123")
    image.save(path, "PNG", pnginfo=info)
    return path


@pytest.mark.parametrize(
    "format_name,expected", [("png", "PNG"), ("jpeg", "JPEG"), ("webp", "WEBP"), ("bmp", "BMP")]
)
def test_real_encoders_extensions_alpha_and_metadata(source, format_name, expected):
    before = source.read_bytes()
    recipe = Recipe(
        format=format_name,
        resize="fit",
        width=100,
        height=100,
        background="#102030",
        webp_lossless=True,
    )
    result = render_uncached(source, recipe)
    assert (
        result.processed
        and result.format == expected
        and (result.width, result.height) == (100, 50)
    )
    with Image.open(io.BytesIO(result.payload)) as image:
        assert image.format == expected and image.size == (100, 50)
        if expected in ("JPEG", "BMP"):
            assert image.mode == "RGB"
            if expected == "BMP":
                assert int.from_bytes(result.payload[28:30], "little") == 24
        else:
            assert image.convert("RGBA").getpixel((20, 20))[3] in range(120, 136)
        if expected == "PNG":
            assert image.text["parameters"] == "synthetic prompt, seed 123"
    assert source.read_bytes() == before


@pytest.mark.parametrize(
    "mode,upscale,target,size",
    [
        ("fit", False, (80, 80), (80, 40)),
        ("crop", False, (80, 80), (80, 80)),
        ("pad", False, (80, 80), (80, 80)),
        ("fit", False, (400, 400), (200, 100)),
        ("crop", False, (400, 400), (100, 100)),
        ("pad", False, (400, 400), (400, 400)),
        ("fit", True, (400, 400), (400, 200)),
        ("crop", True, (400, 400), (400, 400)),
        ("crop", True, (210, 330), (210, 330)),
    ],
)
def test_resize_geometry_without_stretching(source, mode, upscale, target, size):
    result = render_uncached(
        source, Recipe(resize=mode, width=target[0], height=target[1], allow_upscale=upscale)
    )
    assert (result.width, result.height) == size


def test_portrait_crop_bounds_and_preview_geometry_agree(source):
    crop = largest_crop(200, 100, 1 / 2)
    assert crop == CropRect(0.375, 0, 0.25, 1)
    recipe = Recipe(format="png", crop=crop, resize="fit", width=25, height=50)
    rendered = render_uncached(source, recipe)
    preview = preview_output(source, recipe)
    assert rendered == preview.result
    assert (rendered.width, rendered.height) == (25, 50)
    with pytest.raises(ValueError, match="inside"):
        render_uncached(source, replace(recipe, crop=CropRect(0.9, 0, 0.5, 1)))
    assert render_uncached(source, Recipe()).payload is None
    assert render_uncached(source, Recipe(resize="fit", width=1000, height=1000)).payload is None


def test_actual_encoder_quality_and_lossless_options(tmp_path):
    source = tmp_path / "noise.png"
    image = Image.effect_noise((96, 96), 70).convert("RGB")
    image.save(source)
    for fmt, key in [("jpeg", "jpeg_quality"), ("webp", "webp_quality")]:
        low = render_uncached(source, replace(Recipe(format=fmt), **{key: 20}))
        high = render_uncached(source, replace(Recipe(format=fmt), **{key: 95}))
        assert low.payload != high.payload and len(low.payload) < len(high.payload)
    lossless = render_uncached(source, Recipe(format="webp", webp_lossless=True))
    with Image.open(io.BytesIO(lossless.payload)) as restored:
        assert restored.convert("RGB").tobytes() == image.tobytes()


def test_compatible_colour_profile_retained_and_incompatible_profile_dropped(tmp_path):
    from PIL import ImageCms

    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    source = tmp_path / "profile.png"
    Image.new("RGB", (32, 32), "red").save(source, icc_profile=profile)
    result = render_uncached(source, Recipe(format="jpeg"))
    with Image.open(io.BytesIO(result.payload)) as image:
        assert image.info["icc_profile"] == profile
    cmyk = tmp_path / "cmyk.jpg"
    Image.new("CMYK", (32, 32)).save(cmyk, icc_profile=b"opaque source-profile bytes")
    result = render_uncached(cmyk, Recipe(format="png"))
    with Image.open(io.BytesIO(result.payload)) as image:
        assert not image.info.get("icc_profile")


def test_unsupported_output_metadata_is_advisory_not_an_export_blocker(tmp_path):
    source = tmp_path / "large-exif.png"
    exif = Image.Exif()
    exif[37510] = b"x" * 70000
    Image.new("RGB", (16, 16), "blue").save(source, exif=exif)
    original = source.read_bytes()
    result = render_uncached(source, Recipe(format="jpeg"))
    assert result.warnings and "Metadata omitted" in result.warnings[0]
    with Image.open(io.BytesIO(result.payload)) as image:
        assert image.format == "JPEG" and image.size == (16, 16)
    assert source.read_bytes() == original


def test_removal_precedes_crop_resize_padding_and_opaque_flattening(source):
    calls = []

    class Remove:
        def remove(self, image, cancel, progress, model_id):
            calls.append(image.size)
            image = Image.new("RGBA", image.size, (200, 0, 0, 0))
            return image

    recipe = Recipe(
        format="png",
        remove_background=True,
        crop=CropRect(0.25, 0, 0.5, 1),
        resize="pad",
        width=60,
        height=80,
        background="#00ff00",
    )
    png = render_uncached(source, recipe, remover=Remove())
    assert calls == [(200, 100)]
    with Image.open(io.BytesIO(png.payload)) as image:
        assert image.size == (60, 80)
        assert image.getpixel((30, 40))[3] == 0
        assert image.getpixel((0, 0)) == (0, 255, 0, 255)
    bmp = render_uncached(source, replace(recipe, format="bmp"), remover=Remove())
    with Image.open(io.BytesIO(bmp.payload)) as image:
        assert image.getpixel((30, 40)) == (0, 255, 0)


def test_orientation_metadata_and_animation_policy(tmp_path):
    path = tmp_path / "oriented.jpg"
    exif = Image.Exif()
    exif[274] = 6
    exif[315] = "ISC synthetic"
    exif[256] = 200
    Image.new("RGB", (200, 100), "red").save(path, exif=exif)
    result = render_uncached(path, Recipe(format="png", resize="fit", width=50, height=100))
    assert (result.width, result.height) == (50, 100)
    with Image.open(io.BytesIO(result.payload)) as image:
        assert image.getexif().get(274) is None and image.getexif()[315] == "ISC synthetic"
        assert image.getexif().get(256) is None
    animated = tmp_path / "two.gif"
    Image.new("RGB", (40, 20), "red").save(
        animated,
        save_all=True,
        append_images=[Image.new("RGB", (40, 20), "blue")],
        duration=100,
        loop=0,
    )
    assert render_uncached(animated, Recipe()).payload is None
    with pytest.raises(ValueError, match="representative"):
        render_uncached(animated, Recipe(format="png"))
    frame = render_uncached(animated, Recipe(format="png", representative=True))
    assert frame.representative == "frame/page 0"
    with Image.open(io.BytesIO(frame.payload)) as image:
        assert image.convert("RGB").getpixel((0, 0)) == (255, 0, 0)


def test_apng_default_poster_is_not_the_processing_representative(tmp_path):
    path = tmp_path / "poster.png"
    Image.new("RGBA", (24, 24), "green").save(
        path,
        save_all=True,
        append_images=[Image.new("RGBA", (24, 24), "red"), Image.new("RGBA", (24, 24), "blue")],
        default_image=True,
        duration=100,
        loop=0,
    )
    recipe = Recipe(resize="fit", width=12, height=12, representative=True)
    result = render_uncached(path, recipe)
    assert result.representative == "frame/page 1"
    with Image.open(io.BytesIO(result.payload)) as image:
        assert image.getpixel((0, 0)) == (255, 0, 0, 255)
    preview = preview_output(path, recipe)
    with Image.open(io.BytesIO(preview.original_png)) as image:
        assert image.getpixel((0, 0)) == (255, 0, 0, 255)


@pytest.fixture
def document(tmp_path, source):
    template = parse_template(
        load_document(Path(__file__).resolve().parents[1] / "examples/synthetic_pack.toml")
    )
    template = replace(
        template, image_types=(replace(template.image_types[0], output_format="bmp"),)
    )
    project = create_project("processing", "Processing", PathReference("project", "output"))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    assign_local_image(project, tmp_path / "project.json", SlotId("one", "portrait", 1), source)
    return save_project(project, tmp_path / "project.json")


def choices(review):
    return {
        i.key: "omit"
        if i.blockers
        else "replace"
        if i.existing in {"different", "unknown"}
        else "copy"
        for i in review.items
    }


def test_inheritance_optional_settings_roundtrip_and_slot_independence(document):
    p = document.project
    s = p.sets[0]
    t = p.templates[0].template.image_types[0]

    def recipe():
        return effective_recipe(p, s, t, 1)

    assert recipe().format == "bmp" and recipe().format_origin == "template"
    p.output = replace(p.output, output_format=FormatPreference(True, "webp"))
    assert recipe().format == "webp"
    s.overrides["output_format"] = {"active": True, "format": "jpeg"}
    assert recipe().format == "jpeg"
    s.overrides["image_types"] = {"portrait": {"output_format": {"active": True, "format": "png"}}}
    assert recipe().format == "png"
    s.overrides["image_types"]["portrait"]["output_format"]["active"] = False
    assert recipe().format == "jpeg"
    set_slot_processing(s, SlotProcessing("portrait", 1, CropRect(0.25, 0, 0.5, 1), True))
    add_set(p, "two", s.template_id)
    assign_asset(p, SlotId("two", "portrait", 1), s.assignments[0].asset_id)
    assert effective_recipe(p, p.sets[1], t, 1).crop is None
    assert recipe().remove_background
    saved = save_project(p, document.path)
    assert project_data(load_project(saved.path).project) == project_data(p)
    assign_asset(p, SlotId("one", "portrait", 1), None)
    assert recipe().crop is None and recipe().remove_background


def test_processed_export_uses_original_reexport_and_safe_replacement(document, source):
    before = source.read_bytes()
    review = prepare_export(document)
    assert not review.items[0].blockers
    assert review.items[0].destination.suffix == ".bmp"
    result = execute_export(review, choices(review))
    assert result.complete
    asset = result.document.project.assets[0]
    assert asset.is_derivative and asset.original_reference.kind == "local"
    with Image.open(review.items[0].destination) as image:
        assert image.format == "BMP"
    repeated = prepare_export(load_project(document.path))
    assert not repeated.items[0].blockers and repeated.items[0].existing == "unknown"
    assert execute_export(repeated, choices(repeated)).complete
    assert source.read_bytes() == before
    review.items[0].destination.write_bytes(b"different")
    changed = prepare_export(load_project(document.path))
    assert changed.items[0].existing == "unknown"
    assert execute_export(changed, choices(changed)).complete


@pytest.mark.parametrize("policy", ["keep", "archive", "discard"])
def test_processed_web_retention_preserves_original_until_success(document, source, policy):
    p = document.project
    p.web_original_retention = policy
    imported = prepare_web_import(
        p, document.path, WebInput(payload=source.read_bytes(), original_name="web.png")
    )
    p.assets = [imported.asset]
    assign_asset(p, SlotId("one", "portrait", 1), imported.asset.id)
    document = save_project(p, document.path)
    original = reference_path(imported.asset.reference, document.path)
    review = prepare_export(document)
    result = execute_export(review, choices(review))
    assert result.complete
    replacement = next(
        a
        for a in result.document.project.assets
        if a.id == result.document.project.sets[0].assignments[0].asset_id
    )
    assert replacement.is_derivative
    assert original.exists() == (policy == "keep")
    assert (replacement.original_reference is None) == (policy == "discard")
    if policy != "discard":
        retained = reference_path(replacement.original_reference, document.path)
        assert retained.read_bytes() == source.read_bytes()
        assert not prepare_export(load_project(document.path)).items[0].blockers
    else:
        reopened = load_project(document.path)
        copied = prepare_export(reopened)
        assert not copied.items[0].blockers and not copied.items[0].processed
        reopened.project.sets[0].overrides["processing"] = {
            "active": True,
            "resize": "fit",
            "width": 50,
            "height": 50,
        }
        assert "discarded" in prepare_export(reopened).items[0].blockers[0]


def test_processing_failure_cancellation_and_failed_save_keep_originals(
    document, source, monkeypatch
):
    import isc.services.exporting as exporting

    p = document.project
    p.web_original_retention = "archive"
    imported = prepare_web_import(p, document.path, WebInput(payload=source.read_bytes()))
    p.assets = [imported.asset]
    assign_asset(p, SlotId("one", "portrait", 1), imported.asset.id)
    document = save_project(p, document.path)
    original = reference_path(imported.asset.reference, document.path)
    review = prepare_export(document)
    monkeypatch.setattr(
        exporting, "save_project", lambda *a, **k: (_ for _ in ()).throw(OSError("save failure"))
    )
    result = execute_export(review, choices(review))
    assert original.exists() and result.retention_errors and not result.complete
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(Cancelled):
        render_uncached(source, Recipe(format="bmp"), cancel)
    with pytest.raises(Cancelled):
        prepare_export(document, cancel=cancel)
    set_slot_processing(p.sets[0], SlotProcessing("portrait", 1, remove_background=True))
    monkeypatch.setattr(
        RENDERS,
        "render",
        lambda *a, **k: (_ for _ in ()).throw(ValueError("Remove background unavailable")),
    )
    broken = prepare_export(document)
    assert not broken.items[0].blockers
    failed = execute_export(broken, choices(broken))
    assert "Remove background" in failed.outcomes[0].message
    assert original.exists()


def test_effective_encoding_collisions_and_processed_write_failure(document, source, monkeypatch):
    import isc.services.exporting as exporting
    from isc.core.models import FolderPolicy
    from isc.core.operations import change_folder

    p = document.project
    add_set(p, "two", p.sets[0].template_id)
    assign_asset(p, SlotId("two", "portrait", 1), p.sets[0].assignments[0].asset_id)
    for instance in p.sets:
        change_folder(p, instance.id, FolderPolicy("root"))
    p.sets[1].overrides["output_format"] = {"active": True, "format": "png"}
    review = prepare_export(document)
    assert not any(i.duplicate_claim for i in review.items)
    p.sets[1].overrides["output_format"] = {"active": True, "format": "bmp"}
    assert all(i.duplicate_claim for i in prepare_export(document).items)
    selected = prepare_export(document, {"one"})
    item = selected.items[0]
    item.destination.parent.mkdir(parents=True, exist_ok=True)
    item.destination.write_bytes(b"owner file")
    selected = prepare_export(document, {"one"})
    monkeypatch.setattr(
        exporting.RENDERS,
        "render",
        lambda *a, **k: (_ for _ in ()).throw(ValueError("processing failed")),
    )
    result = execute_export(selected, choices(selected))
    assert result.outcomes[0].status == "failed"
    assert item.destination.read_bytes() == b"owner file" and source.exists()


def test_shared_processed_web_original_respects_other_keep_reference(document, source):
    p = document.project
    imported = prepare_web_import(p, document.path, WebInput(payload=source.read_bytes()))
    p.assets = [imported.asset]
    add_set(p, "two", p.sets[0].template_id)
    for instance in p.sets:
        assign_asset(p, SlotId(instance.id, "portrait", 1), imported.asset.id)
    p.sets[1].overrides["web_original_retention"] = "keep"
    document = save_project(p, document.path)
    managed = reference_path(imported.asset.reference, document.path)
    review = prepare_export(document)
    result = execute_export(review, choices(review))
    assert result.complete and managed.exists()
    p = result.document.project
    p.sets[1].overrides["web_original_retention"] = "archive"
    document = save_project(p, document.path)
    review = prepare_export(document, {"two"})
    result = execute_export(review, choices(review))
    assert result.complete and not managed.exists()
    assert all(
        a.is_derivative and a.original_reference.kind == "exported"
        for a in result.document.project.assets
    )


def test_model_inheritance_default_slot_override_and_disabled_roundtrip(document):
    p = document.project
    s = p.sets[0]
    t = p.templates[0].template.image_types[0]

    def recipe():
        return effective_recipe(p, s, t, 1)

    assert recipe().background_model == "inspyrenet-base" and not recipe().remove_background
    p.output = replace(p.output, processing=ProcessingPreferences(True, background_model="u2netp"))
    assert recipe().background_model == "u2netp"
    s.overrides["processing"] = {"active": True, "background_model": "inspyrenet-base"}
    assert recipe().background_model == "inspyrenet-base"
    s.overrides["image_types"] = {
        "portrait": {"processing": {"active": True, "background_model": "u2netp"}}
    }
    assert recipe().background_model == "u2netp"
    crop = CropRect(0.25, 0, 0.5, 1)
    assignment = s.assignments[:]
    set_slot_processing(s, SlotProcessing("portrait", 1, crop, False, "inspyrenet-base"))
    assert recipe().background_model == "inspyrenet-base"
    assert not recipe().remove_background and recipe().crop == crop and s.assignments == assignment
    saved = save_project(p, document.path)
    restored = load_project(saved.path).project
    assert project_data(restored) == project_data(p)
    assert effective_recipe(restored, restored.sets[0], t, 1) == recipe()
    set_slot_processing(s, replace(s.slot_processing[0], background_model=None))
    assert recipe().background_model == "u2netp" and recipe().crop == crop
    s.overrides["image_types"]["portrait"]["processing"]["active"] = False
    assert recipe().background_model == "inspyrenet-base"
    s.overrides["processing"]["active"] = False
    assert recipe().background_model == "u2netp"


@pytest.mark.parametrize("model_id", ["inspyrenet-base", "u2netp"])
def test_model_recipe_reaches_preview_review_and_export_without_fallback(
    document, source, monkeypatch, model_id
):
    from types import SimpleNamespace

    import isc.services.processing as processing

    called = []

    def remove(image, cancel, progress, model_id):
        called.append(model_id)
        result = image.convert("RGBA")
        result.putalpha(128)
        return result

    monkeypatch.setattr(processing, "REMOVER", SimpleNamespace(remove=remove))
    project = document.project
    set_slot_processing(
        project.sets[0],
        SlotProcessing("portrait", 1, remove_background=True, background_model=model_id),
    )
    project.sets[0].overrides["output_format"] = {"active": True, "format": "png"}
    document = save_project(project, document.path)
    t = project.templates[0].template.image_types[0]
    preview = preview_output(source, effective_recipe(project, project.sets[0], t, 1))
    review = prepare_export(document)
    assert review.items[0].recipe.background_model == model_id
    result = execute_export(review, choices(review))
    assert result.complete and called == [model_id] * 2
    with Image.open(review.items[0].destination) as exported:
        assert exported.getchannel("A").getextrema() == (128, 128)
        assert exported.size == (preview.result.width, preview.result.height)
    assert source.exists()


def test_count_reduction_preserves_independent_model_choice(document):
    from isc.core.models import Cardinality
    from isc.core.operations import change_count

    p = document.project
    entry = p.templates[0]
    image_type = replace(entry.template.image_types[0], cardinality=Cardinality(0, 4, 1, 1))
    p.templates[0] = replace(entry, template=replace(entry.template, image_types=(image_type,)))
    assert change_count(p, "one", "portrait", 2).accepted
    set_slot_processing(p.sets[0], SlotProcessing("portrait", 2, background_model="u2netp"))
    assignments = p.sets[0].assignments[:]
    assert not change_count(p, "one", "portrait", 1).accepted
    assert p.sets[0].assignments == assignments
    set_slot_processing(p.sets[0], SlotProcessing("portrait", 2))
    assert change_count(p, "one", "portrait", 1).accepted


@pytest.mark.parametrize(
    "mode,upscale,expected",
    [
        ("none", False, (30, 27)),
        ("fit", False, (30, 27)),
        ("crop", False, (27, 27)),
        ("pad", False, (50, 50)),
        ("crop", True, (50, 50)),
        ("fit", True, (50, 45)),
    ],
)
def test_shared_prediction_matches_real_pixels_after_fractional_crop(
    tmp_path, mode, upscale, expected
):
    from isc.core.processing import processing_geometry

    source = tmp_path / "odd.png"
    Image.new("RGBA", (101, 67), (80, 140, 200, 128)).save(source)
    recipe = Recipe(
        format="png",
        crop=CropRect(0.1, 0.2, 0.3, 0.4),
        resize=mode,
        width=50,
        height=50,
        allow_upscale=upscale,
    )
    assert processing_geometry(101, 67, recipe).output_size == expected
    rendered = render_uncached(source, recipe)
    assert (rendered.width, rendered.height) == expected
    with Image.open(io.BytesIO(rendered.payload)) as output:
        assert output.size == expected


def test_ai_export_review_no_inference_execution_once(document, monkeypatch):
    import isc.services.processing as processing

    calls = []

    class Upscale:
        def upscale(self, image, *a, **k):
            calls.append(image.size)
            return image.resize((image.width * 4, image.height * 4))

    monkeypatch.setattr(processing, "UPSCALER", Upscale())
    p = document.project
    p.output = replace(p.output, processing=ProcessingPreferences(active=True, ai_upscale=True))
    before = project_data(p)
    source = next(a for a in p.assets if a.id == p.sets[0].assignments[0].asset_id)
    source_path = reference_path(source.reference, document.path)
    original = source_path.read_bytes()
    review = prepare_export(document)
    assert not calls and project_data(p) == before
    result = execute_export(review, choices(review))
    assert result.complete and calls == [(200, 100)]
    with Image.open(review.items[0].destination) as image:
        assert image.size == (800, 400)
    assert source_path.read_bytes() == original
