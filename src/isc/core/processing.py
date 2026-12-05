"""Serializable effective recipes and geometry, without image libraries or I/O."""

from dataclasses import asdict, dataclass, replace

from isc.core.models import CropRect, ProcessingPreferences, SlotProcessing

FORMATS = ("preserve", "png", "jpeg", "webp", "bmp")
BACKGROUND_MODELS = ("inspyrenet-base", "u2netp")
DEFAULT_BACKGROUND_MODEL = "inspyrenet-base"
UPSCALE_SCALES = {"realesrgan-x4plus": 4}
UPSCALE_MODELS = tuple(UPSCALE_SCALES)
MAX_AI_PIXELS = 40_000_000
CROP_ORDERS = ("after", "before")
DEFAULT_UPSCALE_MODEL = UPSCALE_MODELS[0]
RESIZES = ("none", "fit", "crop", "pad")


@dataclass(frozen=True)
class Recipe:
    format: str = "preserve"
    format_origin: str = "template (preserve)"
    resize: str = "none"
    width: int | None = None
    height: int | None = None
    allow_upscale: bool = False
    background: str = "#ffffff"
    jpeg_quality: int = 90
    webp_quality: int = 90
    webp_lossless: bool = False
    representative: bool = False
    crop: CropRect | None = None
    remove_background: bool = False
    background_model: str = DEFAULT_BACKGROUND_MODEL
    ai_upscale: bool = False
    upscale_model: str = DEFAULT_UPSCALE_MODEL
    crop_order: str = "after"


def effective_recipe(project, instance=None, image_type=None, index=None):
    """Resolve only the supplied scope; omitted contexts never borrow a real slot."""
    settings = {k: getattr(Recipe(), k) for k in asdict(ProcessingPreferences()) if k != "active"}
    template_format = image_type.output_format if image_type else None
    chosen = template_format or "preserve"
    origin = (
        "template"
        if template_format
        else "template (preserve)"
        if image_type
        else "built-in (preserve)"
    )
    layers = [
        (
            "project",
            {
                "output_format": asdict(project.output.output_format),
                "processing": asdict(project.output.processing),
            },
        ),
        ("set", instance.overrides if instance else {}),
        (
            "image type in set",
            instance.overrides.get("image_types", {}).get(image_type.id, {})
            if instance and image_type
            else {},
        ),
    ]
    for label, layer in layers:
        fmt = layer.get("output_format", {})
        if fmt.get("active", False):
            chosen, origin = fmt.get("format", "preserve"), label
        prefs = layer.get("processing", {})
        if prefs.get("active", False):
            settings.update({k: v for k, v in prefs.items() if k != "active" and v is not None})
    settings.pop("active", None)
    # Omitted or zero dimensions use recommendations, not an implicit resize request.
    requirements = image_type.requirements if image_type else None
    settings["width"] = settings.get("width") or (requirements.width if requirements else None)
    settings["height"] = settings.get("height") or (requirements.height if requirements else None)
    slot = (
        next(
            (
                s
                for s in (instance.slot_processing or ())
                if index is not None
                if (s.image_type_id, s.index) == (image_type.id, index)
            ),
            None,
        )
        if instance and image_type
        else None
    )
    if slot and slot.remove_background is not None:
        settings["remove_background"] = slot.remove_background
    if slot and slot.background_model is not None:
        settings["background_model"] = slot.background_model
    if slot and slot.ai_upscale is not None:
        settings["ai_upscale"] = slot.ai_upscale
    if slot and slot.upscale_model is not None:
        settings["upscale_model"] = slot.upscale_model
    if slot and slot.crop_order is not None:
        settings["crop_order"] = slot.crop_order
    return Recipe(
        chosen,
        origin,
        **settings,
        crop=slot.crop if slot else None,
    )


def slot_processing(instance, image_type_id, index):
    return next(
        (
            s
            for s in instance.slot_processing or ()
            if (s.image_type_id, s.index) == (image_type_id, index)
        ),
        SlotProcessing(image_type_id, index),
    )


def set_slot_processing(instance, value):
    instance.slot_processing = [
        s
        for s in instance.slot_processing or ()
        if (s.image_type_id, s.index) != (value.image_type_id, value.index)
    ]
    instance.slot_processing.append(value)


def largest_crop(width, height, ratio=None):
    if not ratio:
        return CropRect(0, 0, 1, 1)
    if width / height > ratio:
        w = height * ratio / width
        return CropRect((1 - w) / 2, 0, w, 1)
    h = width / ratio / height
    return CropRect(0, (1 - h) / 2, 1, h)


def crop_problem(crop):
    if crop is not None and not (
        0 <= crop.x < 1
        and 0 <= crop.y < 1
        and crop.width > 0
        and crop.height > 0
        and crop.x + crop.width <= 1.00000001
        and crop.y + crop.height <= 1.00000001
    ):
        return "Crop rectangle must be positive and inside the oriented original"
    return None


def lock_crop(crop, width, height, ratio):
    """Shrink inside the existing rectangle, keeping its centre when target aspect changes."""
    if not ratio:
        return crop
    inner = largest_crop(crop.width * width, crop.height * height, ratio)
    return CropRect(
        crop.x + inner.x * crop.width,
        crop.y + inner.y * crop.height,
        inner.width * crop.width,
        inner.height * crop.height,
    )


def reset_crop(instance, image_type_id, index):
    old = slot_processing(instance, image_type_id, index)
    if old.crop is not None:
        set_slot_processing(instance, replace(old, crop=None))


@dataclass(frozen=True)
class ProcessingGeometry:
    crop_box: tuple[int, int, int, int] | None
    cropped_size: tuple[int, int]
    resized_size: tuple[int, int]
    output_size: tuple[int, int]
    source_crop_box: tuple[int, int, int, int] | None
    neural_input_size: tuple[int, int]
    intermediate_size: tuple[int, int]


def crop_bounds(width, height, crop):
    """Round in oriented source space once; map those integer edges at model scale."""
    if crop is None:
        return None
    if problem := crop_problem(crop):
        raise ValueError(problem)
    left, top = round(crop.x * width), round(crop.y * height)
    right = round((crop.x + crop.width) * width)
    bottom = round((crop.y + crop.height) * height)
    left, top = min(width - 1, left), min(height - 1, top)
    return (left, top, max(left + 1, min(width, right)), max(top + 1, min(height, bottom)))


def upscale_dimensions(width, height, model=DEFAULT_UPSCALE_MODEL):
    scale = UPSCALE_SCALES[model]
    return width * scale, height * scale


def upscale_problem(width, height, model=DEFAULT_UPSCALE_MODEL):
    w, h = upscale_dimensions(width, height, model)
    pixels = w * h
    if pixels > MAX_AI_PIXELS:
        return (
            f"AI-upscaled intermediate {w}×{h} = {pixels:,} pixels exceeds the "
            f"{MAX_AI_PIXELS:,}-pixel limit; use a smaller source or crop before processing"
        )
    return None


def processing_limit_problem(width, height, recipe):
    geometry = processing_geometry(width, height, recipe)
    return (
        upscale_problem(*geometry.neural_input_size, recipe.upscale_model)
        if recipe.ai_upscale
        else None
    )


def processing_geometry(width, height, recipe):
    """Exact source crop, stage inputs and final sizes, shared without pixels or I/O."""
    source_box = crop_bounds(width, height, recipe.crop)
    selected = (
        (source_box[2] - source_box[0], source_box[3] - source_box[1])
        if source_box
        else (width, height)
    )
    neural_input = selected if recipe.crop_order == "before" else (width, height)
    scale = UPSCALE_SCALES[recipe.upscale_model] if recipe.ai_upscale else 1
    intermediate = tuple(side * scale for side in neural_input)
    box = (
        source_box
        if recipe.crop_order == "before"
        else tuple(edge * scale for edge in source_box)
        if source_box
        else None
    )
    width, height = (side * scale for side in selected)
    cropped = (width, height)
    resized = cropped
    output = cropped
    if recipe.resize != "none":
        w, h = recipe.width, recipe.height
        if not w or not h:
            raise ValueError(
                "Resizing requires target width and height "
                "(explicit values or template recommendations)"
            )
        if w * h > 64 * 1024 * 1024:
            raise ValueError("Target canvas exceeds the 64-megapixel processing limit")
        if recipe.resize == "crop":
            scale = 1 if recipe.allow_upscale else min(1, width / w, height / h)
            resized = (max(1, round(w * scale)), max(1, round(h * scale)))
        else:
            scale = min(w / width, h / height)
            if not recipe.allow_upscale:
                scale = min(1, scale)
            resized = (max(1, round(width * scale)), max(1, round(height * scale)))
        output = (w, h) if recipe.resize == "pad" else resized
    return ProcessingGeometry(box, cropped, resized, output, source_box, neural_input, intermediate)
