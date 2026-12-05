"""Development-only comparison of official NCNN x4plus weights with the EMA checkpoint.

Run with the isolated torch/NumPy environment documented in docs/super-resolution.md:
python tools/verify_ncnn_weights.py checkpoint.pth model.param model.bin
No model conversion or PyTorch dependency is added to ISC runtime.
"""

import argparse
import json
import struct
from pathlib import Path


def main():
    import numpy as np
    import torch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("parameters", type=Path)
    parser.add_argument("weights", type=Path)
    args = parser.parse_args()
    state = torch.load(args.checkpoint, map_location="cpu", weights_only=True)["params_ema"]
    layers = [
        line.split()
        for line in args.parameters.read_text().splitlines()
        if line.startswith("Convolution ")
    ]
    tensors = [(name, value.numpy()) for name, value in state.items() if name.endswith(".weight")]
    payload = args.weights.read_bytes()
    offset = count = mismatches = bias_mismatches = 0
    largest_error = 0.0
    for layer, (name, tensor) in zip(layers, tensors, strict=True):
        params = dict(item.split("=", 1) for item in layer[4 + int(layer[2]) + int(layer[3]) :])
        size, channels = int(params["6"]), int(params["0"])
        assert size == tensor.size
        assert struct.unpack_from("<I", payload, offset)[0] == 0x01306B47  # NCNN fp16 tag
        offset += 4
        values = np.frombuffer(payload, dtype="<f2", count=size, offset=offset)
        offset += (size * 2 + 3) // 4 * 4
        bias = np.frombuffer(payload, dtype="<f4", count=channels, offset=offset)
        offset += channels * 4
        original = tensor.reshape(-1)
        nearest = original.astype("float16")
        truncated = np.where(
            np.abs(nearest.astype("float32")) > np.abs(original),
            np.nextafter(nearest, np.float16(0)),
            nearest,
        )
        mismatches += int(np.sum(values != truncated))
        bias_mismatches += int(np.sum(bias != state[name.replace(".weight", ".bias")].numpy()))
        largest_error = max(
            largest_error, float(np.max(np.abs(values.astype("float32") - original)))
        )
        count += size
    assert offset == len(payload) and mismatches == bias_mismatches == 0
    print(
        json.dumps(
            {
                "convolutions": len(layers),
                "weights": count,
                "fp16_towards_zero_mismatches": mismatches,
                "bias_mismatches": bias_mismatches,
                "maximum_weight_absolute_error": largest_error,
                "bytes_consumed": offset,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
