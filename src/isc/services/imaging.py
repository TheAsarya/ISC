"""Content-based representative image inspection and bounded preview bytes; no Qt."""

import io
import warnings
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from isc.core.issues import Issue, Location
from isc.core.models import Asset, ImageRequirements, KnownMetadata
from isc.core.planning import ExtensionResolution

SUPPORTED_FORMATS = frozenset({"PNG", "JPEG", "WEBP", "GIF", "BMP", "TIFF", "TGA", "ICO", "AVIF"})


@dataclass(frozen=True)
class SourceSignature:
    path: str
    device: int
    inode: int
    size: int
    mtime_ns: int
    ctime_ns: int


def source_signature(path: Path) -> SourceSignature | None:
    try:
        stat = path.stat()
        return SourceSignature(
            str(path.absolute()),
            stat.st_dev,
            stat.st_ino,
            stat.st_size,
            stat.st_mtime_ns,
            stat.st_ctime_ns,
        )
    except OSError:
        return None


@dataclass(frozen=True)
class Inspection:
    status: str
    signature: SourceSignature | None = None
    format: str | None = None
    byte_size: int | None = None
    width: int | None = None
    height: int | None = None
    alpha_capable: bool = False
    has_transparency: bool = False
    frame_count: int = 0
    animated: bool = False
    page_count: int = 0
    resolutions: tuple[tuple[int, int], ...] = ()
    representative: str = "Not decoded"
    message: str = ""
    extension: ExtensionResolution | None = None
    suffix_warning: str = ""

    def known_metadata(self) -> KnownMetadata:
        return KnownMetadata(self.byte_size, self.width, self.height, self.format)


@dataclass(frozen=True)
class ImagePreview:
    inspection: Inspection
    png: bytes = b""
    pixel_bytes: int = 0

    @property
    def memory_cost(self) -> int:
        return len(self.png) + self.pixel_bytes


def inspect_image(path: Path, *, preview_edge: int = 240) -> ImagePreview:
    """Decode only the selected representative; keep original bytes/pages untouched.

    Bomb warnings are errors, never disabled. EXIF transpose affects only a detached
    preview. All opened images/handles close before returning.
    """
    before = source_signature(path)
    if before is None:
        return ImagePreview(
            Inspection("missing", message="Missing or inaccessible source; assignment retained")
        )
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as original:
                actual_format = original.format
                if actual_format not in SUPPORTED_FORMATS:
                    return ImagePreview(
                        Inspection(
                            "unsupported",
                            before,
                            message=f"{actual_format or 'Unknown'} is deferred or unsupported",
                        )
                    )
                frame_count = getattr(original, "n_frames", 1)
                animated = bool(getattr(original, "is_animated", False))
                resolutions = ()
                representative = "Static image"
                frame_index = 0
                if actual_format == "ICO":
                    resolutions = tuple(sorted(original.ico.sizes()))
                    largest = max(resolutions, key=lambda size: (size[0] * size[1], size))
                    selected = original.ico.getimage(largest)
                    representative = f"Largest ICO resolution: {largest[0]}×{largest[1]}"
                else:
                    if actual_format == "PNG" and original.info.get("default_image", False):
                        frame_index = 1
                    original.seek(frame_index)
                    selected = original
                    if actual_format == "TIFF":
                        representative = (
                            f"First TIFF page (1 of {frame_count}); other pages not validated"
                        )
                    elif animated or frame_count > 1:
                        representative = (
                            f"First displayed animation frame (file index {frame_index}); "
                            f"{frame_count} stored frames; other frames not validated"
                        )
                try:
                    if (
                        Image.MAX_IMAGE_PIXELS is not None
                        and selected.width * selected.height > Image.MAX_IMAGE_PIXELS
                    ):
                        raise Image.DecompressionBombWarning(
                            "Representative exceeds the safe pixel limit"
                        )
                    selected.load()
                    alpha_capable = "A" in selected.getbands() or "transparency" in selected.info
                    if preview_edge <= 0:
                        # Property inspection only: no preview geometry, resizing or encoding.
                        width, height = selected.size
                        if selected.getexif().get(274, 1) in {5, 6, 7, 8}:
                            width, height = height, width
                        transparent = (
                            selected.convert("RGBA").getchannel("A").getextrema()[0] < 255
                            if alpha_capable
                            else False
                        )
                        thumbnail, pixel_bytes = b"", 0
                    else:
                        with ImageOps.exif_transpose(selected) as oriented:
                            width, height = oriented.size
                            with oriented.convert("RGBA") as rgba:
                                with rgba.getchannel("A") as alpha:
                                    transparent = alpha.getextrema()[0] < 255
                                rgba.thumbnail(
                                    (preview_edge, preview_edge), Image.Resampling.LANCZOS
                                )
                                with io.BytesIO() as output:
                                    rgba.save(output, format="PNG")
                                    thumbnail = output.getvalue()
                                pixel_bytes = rgba.width * rgba.height * 4
                finally:
                    if selected is not original:
                        selected.close()
                suffix = path.suffix.removeprefix(".")
                extension = ExtensionResolution(actual_format, suffix or None)
                suffix_warning = ""
                if not suffix or extension.resolved() is None:
                    extension = ExtensionResolution(actual_format)
                    suffix_warning = (
                        f"Source suffix {path.suffix or '(none)'} "
                        f"does not identify {actual_format}; "
                        f"Preserve-source naming uses .{extension.resolved()}. "
                        "Bytes are not converted during original inspection."
                    )
                after = source_signature(path)
                if before != after:
                    return ImagePreview(
                        Inspection(
                            "changed",
                            after,
                            message="Source changed during decoding; refresh to retry",
                        )
                    )
                return ImagePreview(
                    Inspection(
                        "ready",
                        before,
                        actual_format,
                        before.size,
                        width,
                        height,
                        alpha_capable,
                        transparent,
                        frame_count,
                        animated,
                        frame_count if actual_format == "TIFF" else 0,
                        resolutions,
                        representative,
                        "",
                        extension,
                        suffix_warning,
                    ),
                    thumbnail,
                    pixel_bytes,
                )
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        return ImagePreview(
            Inspection(
                "oversized", before, message=f"Image exceeds Pillow's safe pixel limit: {error}"
            )
        )
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError) as error:
        return ImagePreview(
            Inspection("unreadable", before, message=f"Image could not be decoded: {error}")
        )


def reload_thumbnail(path, inspection, *, preview_edge=240):
    """Reload disposable pixels without recalculating known inspection metadata."""
    if inspection.signature != source_signature(path):
        return inspect_image(path, preview_edge=preview_edge)
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(path) as original:
            if original.format == "ICO":
                size = max(original.ico.sizes(), key=lambda size: (size[0] * size[1], size))
                selected = original.ico.getimage(size)
            else:
                original.seek(
                    1 if original.format == "PNG" and original.info.get("default_image") else 0
                )
                selected = original
            try:
                with ImageOps.exif_transpose(selected) as oriented:
                    with oriented.convert("RGBA") as image:
                        image.thumbnail((preview_edge, preview_edge), Image.Resampling.LANCZOS)
                        output = io.BytesIO()
                        image.save(output, "PNG")
                        result = ImagePreview(
                            inspection, output.getvalue(), image.width * image.height * 4
                        )
            finally:
                if selected is not original:
                    selected.close()
    if inspection.signature != source_signature(path):
        return ImagePreview(Inspection("changed", message="Source changed while loading thumbnail"))
    return result


def image_issues(
    inspection: Inspection, requirements: ImageRequirements | None, location: Location
) -> list[Issue]:
    """Requirements apply independently per slot, not once per shared asset."""
    if inspection.status != "ready":
        return [Issue("source_" + inspection.status, "readiness", inspection.message, location)]
    issues = []
    if requirements is not None:
        if requirements.width is not None and requirements.width != inspection.width:
            issues.append(
                Issue(
                    "image_width",
                    "readiness",
                    f"Width {inspection.width}; expected {requirements.width}",
                    location,
                )
            )
        if requirements.height is not None and requirements.height != inspection.height:
            issues.append(
                Issue(
                    "image_height",
                    "readiness",
                    f"Height {inspection.height}; expected {requirements.height}",
                    location,
                )
            )
        if requirements.transparency == "required" and not inspection.has_transparency:
            issues.append(
                Issue(
                    "image_transparency",
                    "readiness",
                    "Requires at least one nonopaque pixel in the representative",
                    location,
                )
            )
        if requirements.transparency == "forbidden" and inspection.has_transparency:
            issues.append(
                Issue(
                    "image_transparency",
                    "readiness",
                    "Representative contains nonopaque pixels, which are forbidden",
                    location,
                )
            )
    return issues


def extension_for_asset(asset: Asset, inspection: Inspection) -> ExtensionResolution | None:
    """Only a successful current inspection can supply a planner extension."""
    return inspection.extension if inspection.status == "ready" else None
