"""Opt-in numerical verification against pinned EMA PyTorch, outside normal tests.

Usage: isolated-python tools/verify_realesrgan.py source-directory
Requires the development environment documented in docs/super-resolution.md.
"""

import json
import sys
import time
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parents[1] / "src"),
    str(Path(__file__).resolve().parent),
]


def main():
    import numpy as np
    import torch
    from export_realesrgan import reference_model
    from PIL import Image

    from isc.services.super_resolution import create_session, descriptor, infer_tiled

    root = Path(sys.argv[1])
    torch.set_num_threads(2)
    model, key = reference_model(root)
    session = create_session(descriptor(), root / "realesrgan-x4plus.onnx")
    rng = np.random.default_rng(42)
    values = rng.random((1, 3, 17, 19), dtype=np.float32)
    with torch.inference_mode():
        ref = model(torch.from_numpy(values)).numpy()
    actual = session.run(["output"], {"input": values})[0]
    report = {
        "checkpoint_key": key,
        "tensor_max_abs": float(np.max(np.abs(actual - ref))),
        "tensor_mean_abs": float(np.mean(np.abs(actual - ref))),
    }
    image = Image.fromarray(rng.integers(0, 256, (57, 65, 4), dtype=np.uint8))
    start = time.perf_counter()
    tiled = infer_tiled(image, session, descriptor(), tile=32, context=32)
    report["tiled_seconds"] = time.perf_counter() - start
    start = time.perf_counter()
    whole = infer_tiled(image, session, descriptor(), tile=128, context=32)
    report["whole_seconds"] = time.perf_counter() - start
    error = np.abs(np.asarray(tiled).astype("float32") - np.asarray(whole).astype("float32"))
    report.update(
        tiled_max_pixel=float(error.max()),
        tiled_mean_pixel=float(error.mean()),
        output_size=tiled.size,
    )
    # Reference uses the same declared alpha policy and right/bottom reflection.
    rgb = np.asarray(image.convert("RGB"))
    padded = np.pad(rgb, ((0, 10), (0, 10), (0, 0)), mode="reflect").astype("float32") / 255
    with torch.inference_mode():
        out = model(torch.from_numpy(np.ascontiguousarray(padded.transpose(2, 0, 1)[None]))).numpy()
    pixels = np.rint(np.clip(out[0, :, : 57 * 4, : 65 * 4].transpose(1, 2, 0), 0, 1) * 255).astype(
        "uint8"
    )
    reference = Image.fromarray(pixels)
    reference.putalpha(image.getchannel("A").resize(reference.size, Image.Resampling.LANCZOS))
    diff = np.abs(np.asarray(reference).astype("float32") - np.asarray(whole).astype("float32"))
    report.update(
        reference_max_pixel=float(diff.max()),
        reference_mean_pixel=float(diff.mean()),
        alpha_equal=bool(
            np.array_equal(np.asarray(reference)[:, :, 3], np.asarray(whole)[:, :, 3])
        ),
    )
    assert report["tensor_max_abs"] < 1e-3 and report["reference_max_pixel"] <= 1
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
