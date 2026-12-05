"""Development-only pinned upstream RRDBNet export; never imported by ISC runtime.

Requires isolated torch==2.9.1+cpu, onnx==1.20.0. See docs/super-resolution.md.
Loads upstream definitions directly, excluding unrelated training/torchvision imports.
"""

import argparse
import ast
import hashlib
import json
from pathlib import Path

SOURCE_SHA = {
    "rrdbnet_arch.py": "6aa8eb3f77e918b90eeff4ebfaf8745abe0c40eb8fcc03abbc1928693d70ab58",
    "arch_util.py": "be2cec6482fba5455cc1f03ff40da84a89e27feadf886018a4fa7b97b8a1bb55",
    "RealESRGAN_x4plus.pth": "4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1",
}


def reference_model(directory):
    import torch
    from torch import nn
    from torch.nn import init
    from torch.nn.modules.batchnorm import _BatchNorm

    for name, checksum in SOURCE_SHA.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Pinned upstream/checkpoint checksum mismatch: {name}")

    class Registry:
        def register(self):
            return lambda cls: cls

    namespace = {
        "torch": torch,
        "nn": nn,
        "init": init,
        "_BatchNorm": _BatchNorm,
        "F": torch.nn.functional,
        "ARCH_REGISTRY": Registry(),
    }
    # Use exact upstream function/class AST bodies. Registration is metadata only.
    for filename, names in [
        ("arch_util.py", {"default_init_weights", "make_layer", "pixel_unshuffle"}),
        ("rrdbnet_arch.py", {"ResidualDenseBlock", "RRDB", "RRDBNet"}),
    ]:
        tree = ast.parse((directory / filename).read_text(encoding="utf-8"))
        tree.body = [
            node
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names
        ]
        exec(compile(tree, filename, "exec"), namespace)
    model = namespace["RRDBNet"](
        num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4
    )
    checkpoint = torch.load(
        directory / "RealESRGAN_x4plus.pth", map_location="cpu", weights_only=True
    )
    key = "params_ema" if "params_ema" in checkpoint else "params"
    model.load_state_dict(checkpoint[key], strict=True)
    return model.cpu().eval(), key


def main():
    import onnx
    import torch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(0)
    model, key = reference_model(args.source_dir)
    with torch.inference_mode():
        torch.onnx.export(
            model,
            torch.zeros(1, 3, 32, 32),
            args.output,
            input_names=["input"],
            output_names=["output"],
            opset_version=17,
            dynamic_axes={
                "input": {2: "height", 3: "width"},
                "output": {2: "out_height", 3: "out_width"},
            },
            dynamo=False,
            external_data=False,
            do_constant_folding=True,
        )
    graph = onnx.load(args.output)
    onnx.checker.check_model(graph)
    metadata = {
        "checkpoint_key": key,
        "torch": torch.__version__,
        "onnx": onnx.__version__,
        "opset": [i.version for i in graph.opset_import],
        "size": args.output.stat().st_size,
        "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "inputs": [str(i) for i in graph.graph.input],
        "outputs": [str(i) for i in graph.graph.output],
    }
    args.output.with_suffix(".provenance.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
