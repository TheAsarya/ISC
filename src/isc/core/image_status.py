"""Advisory source/output predictions without decoding, encoding or inference."""

from dataclasses import dataclass

from isc.core.processing import UPSCALE_SCALES, processing_geometry, processing_limit_problem


@dataclass(frozen=True)
class ImageStatus:
    information: tuple[str, ...]
    warnings: tuple[str, ...]
    details: str


def image_status(width, height, source_format, transparent, recipe, requirements):
    information, warnings = [], []
    if recipe.ai_upscale:
        information.append(
            f"AI preprocessing will upscale {UPSCALE_SCALES[recipe.upscale_model]}×; "
            f"manual crop {recipe.crop_order} processing."
        )
    if recipe.crop is not None:
        information.append("Will be manually cropped.")
    if recipe.resize == "crop":
        information.append("Will be cropped to target ratio.")
    elif recipe.resize == "fit":
        information.append("Will be resized to fit.")
    elif recipe.resize == "pad":
        information.append("Will be padded to target dimensions.")
    if not width or not height:
        return ImageStatus(
            tuple(information),
            ("Predicted output unknown until source inspection.",),
            "Source geometry unavailable; saved processing choices are retained.",
        )
    try:
        geometry = processing_geometry(width, height, recipe)
    except ValueError as error:
        return ImageStatus(tuple(information), (f"Predicted output unknown: {error}",), str(error))
    if problem := processing_limit_problem(width, height, recipe):
        warnings.append(problem)
    w, h = geometry.output_size
    if recipe.resize == "fit" and geometry.resized_size == geometry.cropped_size:
        information = [
            "Fit selected; no size change at the current target."
            if text == "Will be resized to fit."
            else text
            for text in information
        ]
    if requirements:
        if requirements.width is not None and w != requirements.width:
            warnings.append(f"Predicted width {w}; recommended {requirements.width}.")
        if requirements.height is not None and h != requirements.height:
            warnings.append(f"Predicted height {h}; recommended {requirements.height}.")
        if (
            requirements.width
            and requirements.height
            and w * requirements.height != h * requirements.width
        ):
            warnings.append("Predicted aspect ratio differs from the recommendation.")
        if warnings and recipe.resize in {"fit", "crop"} and not recipe.allow_upscale:
            warnings.append("Upscaling is disabled; the requested size may not be reached.")
    output_format = source_format if recipe.format == "preserve" else recipe.format.upper()
    output_format = "JPEG" if output_format in {"JPG", "JFIF"} else output_format
    opaque = output_format in {"JPEG", "BMP"}
    # Geometry/removal may discard all transparent pixels, so do not claim their survival.
    adds_transparency = (
        recipe.resize == "pad"
        and geometry.resized_size != geometry.output_size
        and len(recipe.background) == 9
        and recipe.background[-2:].lower() != "ff"
    )
    if opaque:
        alpha = False
    elif recipe.remove_background:
        alpha = None
    elif transparent is False:
        alpha = False
    elif recipe.ai_upscale:
        alpha = None if transparent else False
    elif (
        geometry.crop_box is not None and geometry.crop_box != (0, 0, width, height)
    ) or geometry.resized_size != geometry.cropped_size:
        alpha = None
    else:
        alpha = transparent
    if not opaque and adds_transparency:
        alpha = True
    if requirements and requirements.transparency == "required" and alpha is not True:
        warnings.append(
            "Output will be opaque; transparency is recommended."
            if alpha is False
            else (
                "Output transparency is unknown until processing; removal does not guarantee it."
                if recipe.remove_background
                else "Output transparency is unknown until processing."
            )
        )
    if requirements and requirements.transparency == "forbidden" and alpha is not False:
        warnings.append(
            "Output contains transparency, which is not recommended."
            if alpha is True
            else "Output transparency is unknown until processing; opaque output is recommended."
        )
    if recipe.resize == "pad":
        information.append("Canvas geometry does not mean the image content fills it.")
    if recipe.remove_background:
        information.append("Background removal planned.")
    details = (
        f"Oriented source: {width}×{height} {source_format or 'unknown format'}; "
        f"transparency: {transparent}.\n"
        f"Manual crop {recipe.crop_order} processing; source-space coordinates.\n"
        f"AI-stage input: {geometry.neural_input_size[0]}×{geometry.neural_input_size[1]}; "
        f"working intermediate {geometry.intermediate_size[0]}×{geometry.intermediate_size[1]}.\n"
        f"After crop/AI stages: {geometry.cropped_size[0]}×{geometry.cropped_size[1]}.\n"
        f"Fitted image: {geometry.resized_size[0]}×{geometry.resized_size[1]}.\n"
        f"Predicted output canvas: {w}×{h} {output_format or 'unknown format'}; "
        f"transparency: {'unknown' if alpha is None else alpha}.\n"
        "Geometry prediction only; no rendering, codec or model availability verification."
    )
    return ImageStatus(tuple(information), tuple(warnings), details)
