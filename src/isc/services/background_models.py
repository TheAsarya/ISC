"""Two built-in mask backends. Optional numeric/runtime imports stay lazy."""

from dataclasses import dataclass

from isc.services.web_import import check_cancel


@dataclass(frozen=True)
class Model:
    id: str
    label: str
    filename: str
    url: str
    algorithm: str
    checksum: str
    size: int
    revision: str
    terms: str


MODELS = {
    "inspyrenet-base": Model(
        "inspyrenet-base",
        "InSPyReNet Base ONNX",
        "inspyrenet_base.onnx",
        "https://github.com/yashmishra12/inspyrenet-onnx/releases/download/v1.0.0/inspyrenet_base.onnx",
        "sha256",
        "31b7b16a77407d0c4a0d00c6c0e2790a53dacf8c0baf0eaa8ab0cc094951d016",
        395399874,
        "fixed1024-aligncorners-v1",
        "MIT; copyright Taehun Kim (see notices)",
    ),
    "u2netp": Model(
        "u2netp",
        "U2-NetP",
        "u2netp.onnx",
        "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx",
        "md5",
        "8e83ca70e441ab06c318d82300c84806",
        4574861,
        "rembg-2.0.88-v1",
        "Apache-2.0 model; MIT rembg (see notices)",
    ),
}


def dependencies(model_id):
    import numpy  # noqa: F401
    import onnxruntime as ort

    if model_id == "u2netp":
        from rembg.sessions.u2netp import U2netpSession  # noqa: F401
    return ort


def create_session(model, path):
    ort = dependencies(model.id)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    if model.id == "u2netp":
        from rembg.sessions.u2netp import U2netpSession

        class LocalSession(U2netpSession):
            @classmethod
            def download_models(cls, *args, **kwargs):
                return str(path)  # No automatic rembg download.

        return LocalSession("u2netp", options, providers=["CPUExecutionProvider"])
    session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
    inputs, outputs = session.get_inputs(), session.get_outputs()
    if (
        len(inputs) != 1
        or inputs[0].name != "input"
        or inputs[0].type != "tensor(float)"
        or inputs[0].shape[1:] != [3, 1024, 1024]
        or len(outputs) != 1
        or outputs[0].name != "output"
        or outputs[0].type != "tensor(float)"
        or len(outputs[0].shape) != 4
        or any(
            isinstance(actual, int) and actual != expected
            for actual, expected in zip(outputs[0].shape[1:], [1, 1024, 1024], strict=True)
        )
    ):
        raise ValueError("Unexpected InSPyReNet graph input/output contract")
    return session


def preprocess(image):
    import numpy as np
    from PIL import Image

    rgb = image.convert("RGB").resize((1024, 1024), Image.Resampling.BILINEAR)
    values = np.asarray(rgb, dtype=np.float32) / np.float32(255)
    values = (values - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array(
        [0.229, 0.224, 0.225], dtype=np.float32
    )
    return np.ascontiguousarray(values.transpose(2, 0, 1)[None])


def resize_align_corners(mask, size, cancel=None):
    """Float bilinear interpolation matching F.interpolate(..., align_corners=True).

    Destination coordinates include both source endpoints. Degenerate output uses
    source coordinate zero. Row-wise evaluation bounds intermediates for large originals.
    """
    import numpy as np

    width, height = size
    sh, sw = mask.shape
    x = np.linspace(0, sw - 1, width) if width > 1 else np.zeros(1)
    y = np.linspace(0, sh - 1, height) if height > 1 else np.zeros(1)
    x0, y0 = x.astype(int), y.astype(int)
    x1, y1 = np.minimum(x0 + 1, sw - 1), np.minimum(y0 + 1, sh - 1)
    dx = x - x0
    result = np.empty((height, width), dtype=np.float32)
    for row in range(height):
        if row % 64 == 0:
            check_cancel(cancel)
        upper = mask[y0[row], x0] * (1 - dx) + mask[y0[row], x1] * dx
        lower = mask[y1[row], x0] * (1 - dx) + mask[y1[row], x1] * dx
        result[row] = upper * (1 - (y[row] - y0[row])) + lower * (y[row] - y0[row])
    check_cancel(cancel)
    return result


def infer_mask(model, session, image, cancel=None):
    import numpy as np
    from PIL import Image

    check_cancel(cancel)
    if model.id == "u2netp":
        mask = session.predict(image)[0].convert("L")
        check_cancel(cancel)
        if mask.size != image.size:
            raise ValueError("U2-NetP returned a mask with incorrect dimensions")
        return mask
    tensor = preprocess(image)
    check_cancel(cancel)
    output = np.asarray(session.run(["output"], {"input": tensor})[0])
    check_cancel(cancel)
    if output.shape != (1, 1, 1024, 1024) or not np.isfinite(output).all():
        raise ValueError(f"Invalid InSPyReNet output shape/values: {output.shape}")
    # The pinned graph includes sigmoid and min/max normalization. Never repeat them.
    if output.min() < -1e-5 or output.max() > 1.00001:
        raise ValueError("InSPyReNet mask values are outside [0, 1]")
    soft = resize_align_corners(np.clip(output[0, 0], 0, 1), image.size, cancel)
    return Image.fromarray((soft * 255).astype(np.uint8))
