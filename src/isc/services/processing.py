"""One Qt-independent oriented-original pipeline for output preview and export."""

import hashlib
import io
from collections import OrderedDict
from dataclasses import dataclass, replace
from threading import Lock

from PIL import Image, ImageOps, PngImagePlugin

from isc.core.processing import processing_geometry, processing_limit_problem
from isc.services.background import REMOVER
from isc.services.super_resolution import UPSCALER, backend_key, check_resources
from isc.services.web_import import check_cancel

ENCODINGS = {"png": "PNG", "jpeg": "JPEG", "webp": "WEBP", "bmp": "BMP"}


@dataclass(frozen=True)
class Rendered:
    payload: bytes | None
    format: str
    width: int
    height: int
    processed: bool
    representative: str
    has_transparency: bool | None = None
    warnings: tuple[str, ...] = ()
    upscale_key: tuple | None = None
    upscale_notice: str = ""


def encoder_available(format_name):
    Image.init()
    return format_name.upper() in Image.SAVE


def needs_pixels(recipe, original_format):
    return (
        recipe.ai_upscale
        or recipe.remove_background
        or recipe.crop is not None
        or recipe.resize != "none"
        or (recipe.format != "preserve" and ENCODINGS[recipe.format] != original_format)
        or (original_format == "JPEG" and recipe.jpeg_quality != 90)
        or (original_format == "WEBP" and (recipe.webp_quality != 90 or recipe.webp_lossless))
    )


def will_process(recipe, original_format, width, height):
    if (
        recipe.resize == "fit"
        and recipe.width
        and recipe.height
        and not recipe.allow_upscale
        and recipe.crop is None
        and recipe.width >= width
        and recipe.height >= height
        and not needs_pixels(replace(recipe, resize="none"), original_format)
    ):
        return False
    return needs_pixels(recipe, original_format)


def _metadata(original, oriented, output_format, changed_geometry):
    info = original.info
    result = {}
    exif = oriented.getexif()
    for key in (274, 256, 257, 40962, 40963):
        exif.pop(key, None)
    if 34665 in exif:
        nested = exif.get_ifd(34665)
        nested.pop(40962, None)
        nested.pop(40963, None)
    if exif and output_format in {"PNG", "JPEG", "WEBP"}:
        result["exif"] = exif.tobytes()
    if info.get("icc_profile") and original.mode in {"RGB", "RGBA"} and output_format != "BMP":
        result["icc_profile"] = info["icc_profile"]
    if (
        not changed_geometry
        and output_format == original.format
        and info.get("xmp")
        and output_format in {"PNG", "JPEG", "WEBP"}
    ):
        result["xmp"] = info["xmp"]
    if info.get("dpi") and output_format in {"PNG", "JPEG", "BMP"}:
        result["dpi"] = info["dpi"]
    if output_format == "PNG":
        png = PngImagePlugin.PngInfo()
        for key, value in getattr(original, "text", {}).items():
            if isinstance(value, str) and key not in {
                "XML:com.adobe.xmp",
                "exif",
                "Raw profile type exif",
            }:
                png.add_text(key, value)
        result["pnginfo"] = png
    return result


def representative_image(original):
    if original.format == "ICO":
        largest = max(original.ico.sizes(), key=lambda size: (size[0] * size[1], size))
        return original.ico.getimage(largest), f"largest ICO resolution {largest[0]}×{largest[1]}"
    index = 1 if original.format == "PNG" and original.info.get("default_image", False) else 0
    original.seek(index)
    return original, f"frame/page {index}" if getattr(
        original, "n_frames", 1
    ) > 1 else "static image"


def render_uncached(
    source,
    recipe,
    cancel=None,
    progress=lambda value, message: None,
    remover=None,
    *,
    execution=None,
):
    check_cancel(cancel)
    with Image.open(source) as original:
        original_format = original.format
        selected, representative = representative_image(original)
        oriented_size = selected.size
        if selected.getexif().get(274, 1) in {5, 6, 7, 8}:
            oriented_size = tuple(reversed(oriented_size))
        no_effect = not will_process(recipe, original_format, *oriented_size)
        if no_effect:
            return Rendered(
                None,
                original_format,
                *oriented_size,
                False,
                f"complete source file (preview {representative})",
            )
        geometry = processing_geometry(*oriented_size, recipe)
        if problem := processing_limit_problem(*oriented_size, recipe):
            raise ValueError(problem)
        if recipe.ai_upscale:
            check_resources(*geometry.neural_input_size, execution, source_size=oriented_size)
        oriented = ImageOps.exif_transpose(selected)
        multi = getattr(original, "n_frames", 1) > 1 or original_format == "ICO"
        if multi and not recipe.representative:
            raise ValueError(
                f"Processing would export representative {representative} only; "
                "explicitly allow it or disable processing"
            )
        target_format = original_format if recipe.format == "preserve" else ENCODINGS[recipe.format]
        if target_format not in ENCODINGS.values():
            raise ValueError(
                "Pixel processing requires PNG, JPEG, WebP or BMP output; choose an output format"
            )
        if not encoder_available(target_format):
            raise ValueError(f"{target_format} encoder is unavailable; change output format")
        image = oriented.convert("RGBA")
        check_cancel(cancel)
        if recipe.crop_order == "before" and geometry.crop_box:
            image = image.crop(geometry.crop_box)
        upscale_key, upscale_notice = None, ""
        if recipe.ai_upscale:
            options = {"execution": execution} if execution is not None else {}
            image = UPSCALER.upscale(
                image, cancel, progress, model_id=recipe.upscale_model, **options
            )
            upscale_key = image.info.get("isc_upscale_key")
            upscale_notice = image.info.get("isc_upscale_notice", "")
        if recipe.remove_background:
            image = (remover or REMOVER).remove(
                image, cancel, progress, model_id=recipe.background_model
            )
        progress(-1, "Cropping / resizing / padding")
        if recipe.crop_order == "after" and geometry.crop_box:
            image = image.crop(geometry.crop_box)
        check_cancel(cancel)
        if recipe.resize != "none":
            if recipe.resize == "crop":
                image = ImageOps.fit(image, geometry.resized_size, method=Image.Resampling.LANCZOS)
            elif geometry.resized_size != image.size:
                image = image.resize(geometry.resized_size, Image.Resampling.LANCZOS)
            if recipe.resize == "pad":
                w, h = geometry.output_size
                canvas = Image.new("RGBA", (w, h), recipe.background)
                canvas.paste(image, ((w - image.width) // 2, (h - image.height) // 2))
                image = canvas
        check_cancel(cancel)
        if target_format in {"JPEG", "BMP"}:
            canvas = Image.new("RGBA", image.size, recipe.background[:7])
            canvas.alpha_composite(image)
            image = canvas.convert("RGB")
        metadata_warnings = []
        try:
            metadata = _metadata(
                original,
                oriented,
                target_format,
                image.size != original.size
                or bool(recipe.crop)
                or original.getexif().get(274, 1) != 1,
            )
        except (ValueError, TypeError, OSError, OverflowError) as error:
            metadata = {}
            metadata_warnings.append(f"Metadata omitted: {error}")
        options = {}
        if target_format == "JPEG":
            options.update(quality=recipe.jpeg_quality)
        elif target_format == "WEBP":
            options.update(quality=recipe.webp_quality, lossless=recipe.webp_lossless)
        progress(-1, f"Encoding {target_format} {image.width}×{image.height}")
        stream = io.BytesIO()
        # Pillow can implicitly reuse info even when no encoder argument is supplied.
        # Only the explicitly selected compatible metadata may cross this boundary.
        image.info.clear()
        try:
            image.save(stream, target_format, **metadata, **options)
        except (ValueError, TypeError, OSError, OverflowError) as error:
            if not metadata:
                raise
            metadata_warnings.append(f"Metadata omitted after encoder rejection: {error}")
            stream = io.BytesIO()
            image.save(stream, target_format, **options)
        payload = stream.getvalue()
        with Image.open(io.BytesIO(payload)) as verified:
            verified.load()
            if verified.format != target_format or verified.size != image.size:
                raise ValueError("Generated output format/dimensions failed verification")
            transparency = (
                verified.getchannel("A").getextrema()[0] < 255
                if "A" in verified.getbands()
                else verified.convert("RGBA").getchannel("A").getextrema()[0] < 255
                if "transparency" in verified.info
                else False
            )
        check_cancel(cancel)

        return Rendered(
            payload,
            target_format,
            *image.size,
            True,
            representative,
            transparency,
            tuple(metadata_warnings),
            upscale_key,
            upscale_notice,
        )


class RenderCache:
    def __init__(self, budget=32 * 1024 * 1024):
        self.budget = budget
        self.values = OrderedDict()
        self.lock = Lock()

    def render(self, source, recipe, cancel=None, progress=lambda v, m: None, *, execution=None):
        check_cancel(cancel)
        if recipe.remove_background or recipe.ai_upscale:
            # The optional stages has its own bounded cache and rechecks backend/model availability.
            # Do not let a derived-output cache hide a now-missing model/dependency.
            return render_uncached(source, recipe, cancel, progress, execution=execution)
        with source.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        key = (digest, recipe)
        with self.lock:
            cached = self.values.get(key)
            if cached:
                self.values.move_to_end(key)
                return cached
        result = render_uncached(source, recipe, cancel, progress)
        if result.payload and len(result.payload) <= self.budget:
            with self.lock:
                self.values[key] = result
                while (
                    len(self.values) > 4
                    or sum(len(v.payload) for v in self.values.values()) > self.budget
                ):
                    self.values.popitem(last=False)
        return result


RENDERS = RenderCache()


@dataclass(frozen=True)
class OutputPreview:
    original_png: bytes
    output_png: bytes
    original_size: tuple[int, int]
    result: Rendered


def preview_output(source, recipe, cancel=None, progress=lambda v, m: None, *, execution=None):
    before = source.stat()
    result = RENDERS.render(source, recipe, cancel, progress, execution=execution)

    def thumbnail(image):
        image.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
        data = io.BytesIO()
        image.info.clear()
        image.save(data, "PNG")
        return data.getvalue()

    with Image.open(source) as image:
        selected, _ = representative_image(image)
        original = ImageOps.exif_transpose(selected).convert("RGBA")
        size = original.size
        original_png = thumbnail(original)
    if result.payload:
        with Image.open(io.BytesIO(result.payload)) as image:
            output_png = thumbnail(image.convert("RGBA"))
    else:
        output_png = original_png
    check_cancel(cancel)
    after = source.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
    ):
        raise ValueError("Source changed during processing; refresh the preview")
    return OutputPreview(original_png, output_png, size, result)


class OutputPreviewCache:
    """Small completed-preview cache. Stat-only lookup is safe for the GUI thread."""

    def __init__(self):
        self.values = OrderedDict()
        self.lock = Lock()

    def key(self, source, recipe, execution=None):
        from isc.services.background import descriptor, fingerprint, model_path
        from isc.services.imaging import source_signature

        signature = source_signature(source)
        if signature is None:
            return None
        try:
            model = (
                (
                    descriptor(recipe.background_model).revision,
                    fingerprint(model_path(recipe.background_model)),
                )
                if recipe.remove_background
                else None
            )
        except OSError:
            return None
        upscale = backend_key(recipe.upscale_model, execution) if recipe.ai_upscale else None
        if recipe.ai_upscale and upscale is None:
            return None
        return (str(source.absolute()), signature, recipe, model, upscale)

    def get(self, source, recipe, execution=None):
        key = self.key(source, recipe, execution)
        with self.lock:
            value = self.values.get(key) if key else None
        if value is not None and recipe.ai_upscale and value.result.upscale_key is not None:
            from isc.services.super_resolution import selection

            backend, reason = selection(execution)
            if backend == "vulkan":
                value = replace(
                    value,
                    result=replace(
                        value.result,
                        upscale_notice="Vulkan cached output · " + value.result.upscale_notice,
                    ),
                )
            if backend == "cpu":
                value = replace(
                    value,
                    result=replace(value.result, upscale_notice="CPU cached output · " + reason),
                )
        return value

    def put(self, source, recipe, value, execution=None):
        key = self.key(source, recipe, execution)
        if value.result.upscale_key is not None and (
            key is None or key[-1] != value.result.upscale_key
        ):
            return  # A CPU fallback never masquerades as a Vulkan result.
        # Preview caching must not retain the full-resolution encoded export payload.
        value = replace(value, result=replace(value.result, payload=None))
        size = len(value.original_png) + len(value.output_png)
        if key and size <= 32 * 1024 * 1024:
            with self.lock:
                self.values[key] = value
                self.values.move_to_end(key)
                while (
                    len(self.values) > 8
                    or sum(len(v.original_png) + len(v.output_png) for v in self.values.values())
                    > 32 * 1024 * 1024
                ):
                    self.values.popitem(last=False)


OUTPUT_PREVIEWS = OutputPreviewCache()


from isc.services.thumbnails import PreviewCache  # noqa: E402

ORIGINALS = PreviewCache(preview_edge=1000)


def original_preview(source, cancel=None, inspection=None):
    """Only source pixels/thumbnail work. Never call the output-processing pipeline."""
    check_cancel(cancel)
    if inspection is not None and inspection.signature is not None:
        ORIGINALS.remember(inspection)
    preview = ORIGINALS.get(source)
    check_cancel(cancel)
    result = preview.inspection
    if result.status != "ready":
        raise ValueError(result.message or "Original image unavailable")
    return OutputPreview(
        preview.png,
        preview.png,
        (result.width, result.height),
        Rendered(None, result.format, result.width, result.height, False, result.representative),
    )
