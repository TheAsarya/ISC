"""Representative decode evidence using locally generated geometric images only."""

import io
import os
from pathlib import Path

import pytest

if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PIL", reason="Imaging extras are optional for core-only checks")

from PIL import Image

from isc.core.issues import Location
from isc.core.models import Asset, AssetReference, ImageRequirements, KnownMetadata
from isc.services.imaging import extension_for_asset, image_issues, inspect_image
from isc.services.thumbnails import PreviewCache


def make_image(path: Path, format="PNG", *, size=(128, 128), mode="RGB", color=None):
    with Image.new(
        mode, size, color or ((10, 90, 160, 255) if mode == "RGBA" else (10, 90, 160))
    ) as image:
        image.save(path, format=format)
    return path


@pytest.mark.parametrize("format,suffix", [("PNG", ".png"), ("JPEG", ".jfif"), ("WEBP", ".webp")])
def test_required_formats_decode_content_and_preserve_complete_originals(tmp_path, format, suffix):
    path = make_image(tmp_path / ("image" + suffix), format)
    before = path.read_bytes()
    preview = inspect_image(path)
    result = preview.inspection
    assert result.status == "ready", result.message
    assert result.format == format and (result.width, result.height) == (128, 128)
    assert result.byte_size == len(before)
    assert result.extension.resolved() == suffix[1:]
    with Image.open(io.BytesIO(preview.png)) as thumb:
        assert thumb.format == "PNG" and thumb.size == (128, 128)
    assert path.read_bytes() == before
    moved = path.with_name("handle-closed" + suffix)
    path.rename(moved)  # Also exercises prompt release of Windows image handles.
    assert moved.read_bytes() == before


@pytest.mark.parametrize("name", ["misleading.jpg", "without-extension"])
def test_actual_format_wins_over_absent_or_misleading_suffix(tmp_path, name):
    path = make_image(tmp_path / name, "PNG")
    result = inspect_image(path).inspection
    assert result.status == "ready" and result.format == "PNG"
    assert result.extension.resolved() == "png"
    assert "Bytes are not converted" in result.suffix_warning


def test_corrupt_missing_and_deferred_inputs_remain_unresolved(tmp_path):
    path = tmp_path / "broken.png"
    path.write_bytes(b"not an encoded image")
    unreadable = inspect_image(path).inspection
    missing = inspect_image(tmp_path / "missing.png").inspection
    assert unreadable.status == "unreadable" and unreadable.extension is None
    assert missing.status == "missing" and missing.extension is None
    asset = Asset(
        "asset",
        "broken.png",
        AssetReference("local", "project", "broken.png"),
        KnownMetadata(format="PNG", width=128, height=128),
    )
    assert extension_for_asset(asset, unreadable) is None
    assert extension_for_asset(asset, missing) is None
    dds = tmp_path / "deferred.dds"
    make_image(dds, "DDS")
    assert inspect_image(dds).inspection.status == "unsupported"


def test_exif_orientation_affects_dimensions_and_preview_without_rewriting_source(tmp_path):
    path = tmp_path / "oriented.jpg"
    with Image.new("RGB", (40, 20), (200, 30, 50)) as image:
        exif = Image.Exif()
        exif[274] = 6
        image.save(path, exif=exif)
    before = path.read_bytes()
    preview = inspect_image(path)
    assert (preview.inspection.width, preview.inspection.height) == (20, 40)
    with Image.open(io.BytesIO(preview.png)) as thumb:
        assert thumb.size == (20, 40)
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "mode,color,alpha_capable,transparent",
    [
        ("RGB", (1, 2, 3), False, False),
        ("RGBA", (1, 2, 3, 255), True, False),
        ("RGBA", (1, 2, 3, 100), True, True),
    ],
)
def test_alpha_capability_is_distinct_from_nonopaque_pixels(
    tmp_path, mode, color, alpha_capable, transparent
):
    path = make_image(tmp_path / "alpha.png", mode=mode, color=color)
    result = inspect_image(path).inspection
    assert result.alpha_capable is alpha_capable
    assert result.has_transparency is transparent


def test_palette_transparency_is_decoded_and_preserved_in_preview(tmp_path):
    path = tmp_path / "palette.png"
    with Image.new("P", (16, 16), 0) as image:
        image.putpalette([0, 0, 0, 255, 255, 255] + [0] * (768 - 6))
        image.putpixel((8, 8), 1)
        image.save(path, transparency=0)
    preview = inspect_image(path)
    assert preview.inspection.alpha_capable and preview.inspection.has_transparency
    with Image.open(io.BytesIO(preview.png)) as thumb:
        assert thumb.getpixel((0, 0))[3] == 0
        assert thumb.getpixel((8, 8))[3] == 255


def test_requirements_are_slot_specific_and_use_oriented_dimensions(tmp_path):
    result = inspect_image(make_image(tmp_path / "opaque-alpha.png", mode="RGBA")).inspection
    a = Location(set_id="a", image_type_id="portrait", index=1)
    b = Location(set_id="b", image_type_id="badge", index=2)
    assert image_issues(result, ImageRequirements(128, 128, "forbidden"), a) == []
    issues = image_issues(result, ImageRequirements(64, 64, "required"), b)
    assert {i.code for i in issues} == {"image_width", "image_height", "image_transparency"}
    assert all(i.location == b and i.category == "readiness" for i in issues)


def test_pillow_bomb_protections_are_retained(tmp_path, monkeypatch):
    path = make_image(tmp_path / "oversized.png", size=(15, 10))
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    result = inspect_image(path).inspection
    assert result.status == "oversized" and result.extension is None


def test_bounded_cache_refreshes_changed_and_missing_sources(tmp_path):
    path = make_image(tmp_path / "changing.png")
    cache = PreviewCache(maximum_bytes=100000)
    first = cache.get(path)
    assert first.inspection.width == 128
    make_image(path, size=(64, 32))
    second = cache.get(path)
    assert second.inspection.width == 64
    assert cache.peek(first.inspection.signature) is None
    path.unlink()
    assert cache.get(path).inspection.status == "missing"
    assert cache.byte_size == 0


def test_preview_only_is_resized_and_lru_memory_is_bounded(tmp_path):
    first_path = make_image(tmp_path / "one.png", size=(512, 256))
    second_path = make_image(tmp_path / "two.png", size=(512, 256), color=(200, 30, 50))
    first = inspect_image(first_path, preview_edge=100)
    cache = PreviewCache(first.memory_cost + 100, preview_edge=100)
    cached = cache.get(first_path)
    with Image.open(io.BytesIO(cached.png)) as thumb:
        assert thumb.size == (100, 50)
    assert (cached.inspection.width, cached.inspection.height) == (512, 256)
    cache.get(second_path)
    assert cache.byte_size <= cache.maximum_bytes
    assert cache.peek(cached.inspection.signature) is None


@pytest.mark.parametrize(
    "format,suffix",
    [
        ("GIF", ".gif"),
        ("BMP", ".bmp"),
        ("TIFF", ".tiff"),
        ("TGA", ".tga"),
        ("ICO", ".ico"),
        ("AVIF", ".avif"),
    ],
)
def test_additional_static_format_targets_when_encoder_available(tmp_path, format, suffix):
    try:
        path = make_image(tmp_path / ("optional" + suffix), format, size=(64, 64))
    except (OSError, KeyError) as error:
        pytest.skip(f"Optional {format} encoder not available for a synthetic decode test: {error}")
    before = path.read_bytes()
    result = inspect_image(path).inspection
    assert result.status == "ready", result.message
    assert result.format == format and result.width == 64
    assert path.read_bytes() == before


def test_animation_preview_and_tiff_pages_do_not_flatten_sources(tmp_path):
    with Image.new("RGB", (32, 24), "red") as first, Image.new("RGB", (32, 24), "blue") as second:
        for format, suffix in [("GIF", ".gif"), ("TIFF", ".tiff"), ("WEBP", ".webp")]:
            path = tmp_path / ("sequence" + suffix)
            first.save(
                path, format=format, save_all=True, append_images=[second], duration=100, loop=0
            )
            before = path.read_bytes()
            result = inspect_image(path).inspection
            assert result.status == "ready" and result.frame_count == 2
            assert "other" in result.representative.lower()
            assert result.page_count == (2 if format == "TIFF" else 0)
            assert path.read_bytes() == before


def test_apng_skips_separate_default_image(tmp_path):
    path = tmp_path / "default-image.png"
    with (
        Image.new("RGBA", (20, 20), "red") as default,
        Image.new("RGBA", (20, 20), "blue") as frame,
    ):
        default.save(path, save_all=True, append_images=[frame], default_image=True)
    before = path.read_bytes()
    preview = inspect_image(path)
    assert preview.inspection.status == "ready" and preview.inspection.frame_count == 2
    assert "file index 1" in preview.inspection.representative
    with Image.open(io.BytesIO(preview.png)) as thumb:
        assert thumb.getpixel((10, 10)) == (0, 0, 255, 255)
    assert path.read_bytes() == before


def test_ico_uses_largest_resolution(tmp_path):
    path = tmp_path / "resolutions.ico"
    with Image.new("RGBA", (64, 64), "green") as image:
        image.save(path, sizes=[(16, 16), (32, 32), (64, 64)])
    result = inspect_image(path).inspection
    assert result.width == 64 and result.height == 64
    assert result.resolutions == ((16, 16), (32, 32), (64, 64))
    assert result.representative.startswith("Largest ICO resolution")
