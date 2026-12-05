# Optional Real-ESRGAN preprocessing

Current design: DEC-046, extended by DEC-048–049; [official optional Vulkan](vulkan.md) now accompanies CPU.
CPU-specific details follow; verification: [super-resolution record](verification/super-resolution.md).
ISC-owned code licence: [MIT](../LICENSE); [third-party notices](../THIRD_PARTY_NOTICES.md).

## Use and scope

```powershell
uv sync --extra desktop --extra imaging --extra super-resolution
# Also add --extra background-removal to use removal afterwards.
uv run isc
```

Project processing defaults works without any sets/images. Set and image-type-in-set
processing defaults edit that scope. Individual image processing edits only its slot.
**AI preprocessing** and **AI upscale model** have persistent visible labels, short tooltips,
bounded dropdown widths and closed-wheel protection. Enabled/disabled override; inherit
restores parent values. The effective summary identifies the model and state. Selecting
a model does not enable AI or acquire weights. Defaults remain off (`ai_upscale` omitted).

**Prepare AI model…** checks an installed file asynchronously. Verified files report Already
installed and ready. Otherwise it discloses identity, official checkpoint source, ~67.05 MB,
local checksum and application destination, then offers a local ONNX picker. No hosted ONNX
URL has been selected: local verified installation is the current delivery mechanism.
The locally exported development artifact is `.tools/realesrgan-export/realesrgan-x4plus.onnx`
in this checkout; that ignored file is not part of Git or the installed package.
Other users need the exact verified artifact or the development-only reproduction below.
There is no implicit download on open, setting edits or preview. Nothing was published.
A mismatching model, unavailable dependency or failed inference blocks the affected output
with a remedy; disable AI to recover. There is no conventional-resize substitute.

The runtime extra contains ONNX Runtime, NumPy and Pillow. No runtime torch, torchvision,
NCNN bindings, Upscayl or GPU Python packages/providers. Optional Vulkan instead uses the
separately prepared official external executable; see vulkan.md. Windows needs a compatible Microsoft Visual C++
runtime, as ONNX Runtime does. Models live at `%LOCALAPPDATA%/ISC/models/` on Windows,
`~/.local/share/ISC/models/` otherwise. Projects retain settings without containing models.

## Pipeline and data

Default: oriented original → optional 4× AI → optional removal → normalized manual crop →
existing fit/crop/pad/output resizing → encoding. Optional crop_order=before moves the manual
source-space crop before both optional AI stages (DEC-050, processing.md). Native 4× dimensions remain unless a later
explicit operation changes them. `allow_upscale` controls conventional output resizing only.
Geometry predictions multiply working dimensions without pixels, inspection or inference.
InSPyReNet infers a fixed 1024×1024 mask and restores it at the **supplied working image**
size, including 4×. Crop remains normalized to the oriented original; display transforms,
source bytes, stable assignments and retention rules are unchanged.

Optional `ai_upscale` (Boolean) and `upscale_model` (`realesrgan-x4plus`) live in existing
active processing preferences at project/set/type scope and in slot_processing for individual
overrides. Omitted values inherit; built-in state is off, built-in model is this stable ID.
Availability is irrelevant to load/save. No new mode, migration, alias or version gate.

## Artifact provenance (accessed 2026-12-05)

| Item | Recorded evidence |
| --- | --- |
| Official source | [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN/tree/a4abfb2979a7bbff3f69f58f58ae324608821e27), revision `a4abfb2979a7bbff3f69f58f58ae324608821e27` |
| Export reference | [upstream exporter](https://github.com/xinntao/Real-ESRGAN/blob/a4abfb2979a7bbff3f69f58f58ae324608821e27/scripts/pytorch2onnx.py): RRDBNet 3→3 channels, 64 features, 23 blocks, growth 32, scale 4; prefer EMA |
| Runtime reference | [upstream utilities](https://github.com/xinntao/Real-ESRGAN/blob/a4abfb2979a7bbff3f69f58f58ae324608821e27/realesrgan/utils.py): RGB conversion, [0,1] normalization, right/bottom reflect prepad, tile context/trim, clipping/rounding |
| Architecture | [BasicSR](https://github.com/XPixelGroup/BasicSR/tree/8d56e3a045f9fb3e1d8872f92ee4a4f07f886b0a), revision `8d56e3a045f9fb3e1d8872f92ee4a4f07f886b0a` |
| Checkpoint | [official v0.1.0 release](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.1.0), `RealESRGAN_x4plus.pth`, 67,040,989 bytes, `params_ema` |
| Checkpoint SHA-256 | `4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1` (locally calculated; release API digest absent) |
| ONNX | `realesrgan-x4plus.onnx`, 67,051,641 bytes, SHA-256 `43c406760a1e6ddb5521a99b2eee6b069a502b9543a2a859857a6ff4ffa76481` (locally calculated) |
| Actual graph | Opset 17; float32 input `input` `[1,3,height,width]`; output `output` `[1,3,out_height,out_width]`, observed 4× spatial scale; batch fixed one |
| Export environment | Windows x64, CPython 3.13.18, torch 2.9.1+cpu, onnx 1.20.0; constant folding, legacy exporter (`dynamo=False`), dynamic spatial axes, no external tensor data |

Not Anime 6B or General x4v3. No third-party similarly named ONNX was accepted.
The graph checker passed and real ONNX-vs-PyTorch verification used the same EMA weights.
Repository code is BSD-3-Clause; no separate checkpoint statement was found on the release.
This evidence does not establish every training-data right; full relevant notices are retained.
BasicSR is Apache-2.0. ISC's MIT does not override these terms.

### Reproduce outside the normal runtime

Use an isolated development environment; these packages are not ISC dependencies:

```powershell
uv venv .tools/sr-export-env --python 3.13
uv pip install --python .tools/sr-export-env/Scripts/python.exe torch==2.9.1+cpu --index-url https://download.pytorch.org/whl/cpu
uv pip install --python .tools/sr-export-env/Scripts/python.exe onnx==1.20.0 onnxruntime==1.23.2 numpy==2.3.5 Pillow==12.0.0 jsonschema==4.26.0
New-Item -ItemType Directory -Force .tools/realesrgan-export
curl.exe -fL https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth -o .tools/realesrgan-export/RealESRGAN_x4plus.pth
curl.exe -fL https://raw.githubusercontent.com/XPixelGroup/BasicSR/8d56e3a045f9fb3e1d8872f92ee4a4f07f886b0a/basicsr/archs/rrdbnet_arch.py -o .tools/realesrgan-export/rrdbnet_arch.py
curl.exe -fL https://raw.githubusercontent.com/XPixelGroup/BasicSR/8d56e3a045f9fb3e1d8872f92ee4a4f07f886b0a/basicsr/archs/arch_util.py -o .tools/realesrgan-export/arch_util.py
.tools/sr-export-env/Scripts/python.exe tools/export_realesrgan.py .tools/realesrgan-export .tools/realesrgan-export/realesrgan-x4plus.onnx
.tools/sr-export-env/Scripts/python.exe tools/verify_realesrgan.py .tools/realesrgan-export
```

The exporter checks upstream source/checkpoint hashes, loads exact AST function/class bodies
without unrelated training/torchvision imports, uses strict EMA loading and exports dynamic
opset 17 instead of upstream's older fixed-size opset 11. ONNX checker and a provenance sidecar
record actual outputs. Reproducible tensor behavior is tested; byte-identical exports across
other toolchains/platforms are not promised. Runtime installation accepts only the pinned hash.

## Numerical, alpha and resource policy

RGB float32 NCHW /255; right/bottom reflect prepad 10; context 32 around 128-pixel core tiles;
trim in output coordinates and stitch exact cores. No overlap blending or duplicate edges.
NumPy repeated reflection extends tiny images (including size one) where upstream torch
reflect padding would reject prepad ≥ dimension. Clamp [0,1], round-to-even to uint8, matching
upstream NumPy round. Existing alpha uses Pillow LANCZOS at 4×, independent of RGB inference;
no alpha model. Removal multiplies that alpha; opaque output flattens with configured RGB.
Finite context can produce seams/differences; actual measurements are in the verification record.

Before oriented conversion/output buffers, estimate 16× pixel growth plus conservative tile
headroom. Limit: **40,000,000 AI intermediate pixels, inclusive**; no blanket input-side cap;
estimated working demand ≤70%
of available RAM where OS reporting succeeds. Downstream crop/resize cannot evade these
checks in crop-after mode. Crop-before uses the rounded source-space crop dimensions;
source decoding/orientation memory still counts. Estimate is preflight, not a memory guarantee; failures are
reported. CPU output RGB/RGBA stays in RAM; Vulkan uses bounded isolated lossless disk intermediates. Each neural tile is
bounded to at most 192×192 input. Original Pillow limits and final 64-MP canvas bounds remain.

SR (CPU or Vulkan) and removal serialize execution/session creation through one cancellable gate.
SR keeps one session, four compressed completed intermediates within 32 MiB; keys contain
RGBA content/size, verified artifact fingerprint/hash/revision and tile/context/prepad/alpha
policy. Removal has its separate existing bounded cache keyed by supplied pixels, so originals
and upscaled images never share masks. Crop/format/final-size edits reuse both stages in crop-after mode. Crop-before changes their actual pixel inputs
and reuses only matching content/size results. Final
preview cache includes recipe, source identity and both model identities. Missing models cannot
be hidden by cached output. Concurrent callers serialize per service and reuse completed work;
a cancelled producer may need recomputation, rather than retaining partial-tile state.

Cancellation is cooperative between tiles/stages, not an interrupt inside one ONNX call.
Dialogs close without joining workers; late results are ignored. Settings edits never infer;
Refresh is explicit. Export review resolves plans with zero rendering/inference; confirmed
execution reports Image X/Y and tile progress. Existing source/retention/reference-saving,
collision authorization and atomic publication remain in force.
