# Optional Real-ESRGAN preprocessing

Current design: DEC-046, extended by DEC-048–050 and DEC-052; [official optional Vulkan](vulkan.md) now accompanies CPU.
CPU-specific details follow; current artifact evidence: [public ONNX comparison](verification/public-onnx.md).
The [original conversion record](verification/super-resolution.md) is historical backup evidence.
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

**Prepare CPU model…** (the AI model preparation action) checks asynchronously. An exact
verified installation reports Already installed and ready without network I/O. Otherwise it
shows the immutable public URL, size (~67.05 MB), SHA-256, terms and application destination,
then asks before downloading. Preparation streams into a sibling temporary file, verifies
size/hash and publishes atomically; cancellation/failure preserves existing files. No local
conversion or conversion environment is required. Preview, export, opening and setting edits
never acquire models. A separate public-artifact filename preserves the prior installed local
artifact; there is no second-model selector. Restart ISC after updating code to use the new pin.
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

## Default public FP32 artifact (accessed 2026-12-07)

| Item | Recorded evidence |
| --- | --- |
| Publisher | [othytenk/realesrgan-x4plus](https://huggingface.co/othytenk/realesrgan-x4plus/tree/b20f3321199c8f4fd0a681642adcd3af86609c05) |
| Immutable revision | `b20f3321199c8f4fd0a681642adcd3af86609c05` |
| Download | https://huggingface.co/othytenk/realesrgan-x4plus/resolve/b20f3321199c8f4fd0a681642adcd3af86609c05/realesrgan_x4plus.onnx |
| Size / SHA-256 | **67,051,650 bytes** / `ec90f9f71386729be0d7ffb324ac4c61a55f3539c8e7ff42ab57984952005ce9` |
| Integrity evidence | Publisher README and Hugging Face LFS SHA-256/size, independently verified against downloaded bytes; not an invented/local-only publisher digest |
| Installed filename | `%LOCALAPPDATA%/ISC/models/realesrgan-x4plus-othytenk-fp32.onnx` |
| Actual checked graph | FP32, ONNX opset 17, one `input` `[batch,3,height,width]`, one `output` `[batch,3,height_x4,width_x4]`; symbolic batch/spatial axes, no external data |
| Inference | Batch one, RGB float32 NCHW /255, clamp [0,1] and round to uint8 after inference; 4× spatial output. ISC prepad/tiling/alpha unchanged. No fixed-size or multiple-of-eight constraint found; tiny/odd/rectangular sizes exercised, not an exhaustive dimensions guarantee. ISC resource/40-MP limits still apply. |
| Export evidence | [pinned exporter](https://huggingface.co/othytenk/realesrgan-x4plus/blob/b20f3321199c8f4fd0a681642adcd3af86609c05/export.py): strict official `params_ema`, RRDBNet23, 64 features/growth32, opset17, dynamic batch/spatial, torch2.15.0 producer confirmed in graph |
| Terms | [pinned BSD-3-Clause LICENSE](https://huggingface.co/othytenk/realesrgan-x4plus/blob/b20f3321199c8f4fd0a681642adcd3af86609c05/LICENSE), Copyright (c) 2021 Xintao Wang; model card credits Wang, Xie, Dong & Shan / Real-ESRGAN, ICCVW2021 |

Not the publisher's FP16 artifact. Both graphs' 702 named parameter arrays and 1187 node
operations/inputs/outputs/attributes compare exactly; the published export derives from the
same official EMA checkpoint as ISC's local backup. Sample tensor/pixel/tile/removal comparisons
and limitations are in the linked verification. Dynamic batch is accepted by the session check;
ISC still submits batch one. Artifact hash/revision/filename update existing stage and processed
preview keys, so previous CPU results are not mislabeled as replacement results. Vulkan pins,
routing and processing remain unchanged; their earlier parameter comparison still applies.

## Local artifact backup and upstream attribution

The existing binary stays at
`C:\Users\Nicholas\Documents\ChatGPT\ISC\.tools\realesrgan-export\realesrgan-x4plus.onnx`.
It is **67,051,641 bytes**, SHA-256
`43c406760a1e6ddb5521a99b2eee6b069a502b9543a2a859857a6ff4ffa76481`.
The already-existing `%LOCALAPPDATA%/ISC/models/realesrgan-x4plus.onnx` is also untouched;
no additional backup copies/caches were created. Neither binary is committed or packaged.
Keeping/using the ONNX backup needs only normal ORT runtime, not PyTorch or the conversion env.

To restore the local artifact as the default in a checkout, edit only the single Model
entry in `src/isc/services/super_resolution.py`, then restart ISC and choose **CPU** execution
(Auto may intentionally use Vulkan):

| Descriptor field | Restore value |
| --- | --- |
| filename | `realesrgan-x4plus.onnx` (existing application-level copy) |
| url | `None` |
| checksum | `43c406760a1e6ddb5521a99b2eee6b069a502b9543a2a859857a6ff4ffa76481` |
| size | `67051641` |
| revision | `rrdb23-ema-op17-rgb-reflect10-tile128-context32-alpha-lanczos-v1` |

If the original application copy is absent, verify the backup with `Get-FileHash -Algorithm
SHA256 .tools/realesrgan-export/realesrgan-x4plus.onnx`, then copy it to that old application
filename. This is an explicit manual recovery, not an extra model option or accepted second
hash in the default reader. Changing the descriptor invalidates existing artifact-specific
cache keys. The new GUI preparation prompt describes the public artifact; restore/reinstall
backup bytes manually rather than using that download prompt after changing only the pin.

Upstream: [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN/tree/a4abfb2979a7bbff3f69f58f58ae324608821e27),
[exporter](https://github.com/xinntao/Real-ESRGAN/blob/a4abfb2979a7bbff3f69f58f58ae324608821e27/scripts/pytorch2onnx.py),
[RGB/tiling utilities](https://github.com/xinntao/Real-ESRGAN/blob/a4abfb2979a7bbff3f69f58f58ae324608821e27/realesrgan/utils.py),
and [BasicSR](https://github.com/XPixelGroup/BasicSR/tree/8d56e3a045f9fb3e1d8872f92ee4a4f07f886b0a).
Official [v0.1.0 checkpoint](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.1.0):
`RealESRGAN_x4plus.pth`, 67,040,989 bytes, SHA-256
`4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1`.
ISC calculated that checkpoint hash; the public exporter checks the same hash. No separate
checkpoint licence/training-data assurance is claimed. Real-ESRGAN BSD-3-Clause and BasicSR
Apache-2.0 notices remain separate from ISC's MIT licence. No binary was uploaded by ISC.

The local backup graph is opset17, fixed batch one with dynamic spatial axes, exported on
Windows x64 with CPython3.13.18/torch2.9.1+cpu/onnx1.20.0, constant folding and legacy exporter
(`dynamo=False`), without external data. The following development-only scripts are retained.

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

## Deferred investigations

- ICC colour handling only if colour-related inference problems arise: Pillow RGB/RGBA
  conversion does not necessarily perform a colour-managed transformation to sRGB. No ICC
  normalization, controls or dependency changes are implemented here.
- Previously agreed refactoring for reuse across workflows remains deferred: consolidate
  reusable processing orchestration behind existing core/service boundaries when separately
  scoped. This artifact substitution performs no such refactor or new backend/interface work.
