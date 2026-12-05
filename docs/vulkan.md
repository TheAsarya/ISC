# Optional official Vulkan execution

Selected design: DEC-048–049. [Actual verification](verification/vulkan-inspection.md)
is separate from upstream documentation and owner acceptance. ISC remains MIT; see
[third-party notices](../THIRD_PARTY_NOTICES.md) for executable/model terms.

## Use

Install ordinary desktop/imaging support and launch ISC:

```powershell
uv sync --locked --extra desktop --extra imaging
uv run isc
```

In a processing settings form, **Execution (this computer)** selects:

- **Auto** (default): use prepared, usable official Vulkan; otherwise use ONNX CPU and
  report the reason in nonmodal progress/output details. Failed GPU health is remembered
  briefly; a fallback stays CPU for the remainder of that operation.
- **Vulkan**: request Vulkan. Failure asks whether to retry on CPU for this operation.
  Declining leaves the affected output unavailable. The preference and model are unchanged.
- **CPU**: use the existing ONNX Runtime CPU implementation.

Cancellation never authorizes CPU retry. CPU fallback requires the optional
`super-resolution` extra and the separately prepared pinned ONNX artifact described in
[the CPU guide](super-resolution.md). There is no ordinary-resize substitute for missing AI.
Vulkan itself needs Pillow and the external executable, not NumPy, ORT, torch or a Python
NCNN binding. Only Windows x64 is supplied by this integration; other systems use CPU.

**Prepare Vulkan…** discloses two official downloads, approximately **47.63 MB**, their
sources and application storage before confirmation. It checks an existing installation
first and reports readiness without downloading again. Components live at
`%LOCALAPPDATA%/ISC/models/vulkan-x4plus-v0.2.0/`, separate from projects. Downloads and
selected components are size/hash checked, paths validated and installed atomically.
Cancellation/failure retains the previously working installation. No preview/export/open
operation downloads or installs anything.

A working Vulkan driver and Microsoft Visual C++ OpenMP runtime (`vcomp140.dll`) are
required. The executable also imports the driver's `vulkan-1.dll`; ISC does not distribute
either DLL. Missing runtime/device or initialization errors are actionable backend failures.
Preparation verifies bytes, not GPU compatibility: the first explicit inference tests the
device. One generated bright control detects the documented black-output fault; user-image
brightness is never used to reject legitimate dark images.

Execution preference is machine-local QSettings `processing/upscale_backend`. The authored
application contract also documents `[processing] upscale_backend = "auto"` (`vulkan` or
`cpu` are alternatives), as in `examples/application.toml`. Project JSON retains only the
stable `realesrgan-x4plus` model/processing choices. GUI application state is not imported
from an arbitrary TOML automatically. Changing the execution selector is an application
preference even if the project-processing draft is later cancelled.

## Primary-source evidence, accessed 2026-12-05

The [official implementation](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan)
and [v0.2.0 release](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan/releases/tag/v0.2.0)
establish the independent executable, published 2022-04-24, source revision
`37026f49824c5cf84062e7c6a5dd71445dcf610f`. Its
[main program](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan/blob/37026f49824c5cf84062e7c6a5dd71445dcf610f/src/main.cpp)
defaults to animevideov3. ISC explicitly selects **realesrgan-x4plus**, native **4×**,
GPU **0**, tile **64**, threads **1:1:1**, PNG intermediate and verbose diagnostics.
There is no Upscayl fork/dependency or TTA. Model paths beyond the upstream fixed-buffer
limit produce a clear error instead of being passed unsafely.

The executable-only archive contains no weights. The separate official
[Real-ESRGAN v0.2.5.0 release](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.5.0)
supplies the 20220424 Windows archive containing x4plus weights. Neither release API
provided publisher checksums when inspected. **Every SHA-256 below was calculated locally**;
these pins detect subsequent changes, rather than claiming publisher signature verification.

| Download | Bytes | SHA-256 |
| --- | ---: | --- |
| [Executable archive](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan/releases/download/v0.2.0/realesrgan-ncnn-vulkan-v0.2.0-windows.zip) | 2,159,606 | `1bbbdb12d470af80b035c773682e144c6c2f6ece9210832a289af0a48ce3fa9a` |
| [Model archive](https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip) | 45,474,481 | `abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d` |

Only the following components are installed (about 39.70 MB). Other models, demo artwork,
video, readmes and bundled DLLs in upstream archives are not extracted or redistributed.

| Component | Bytes | SHA-256 |
| --- | ---: | --- |
| `realesrgan-ncnn-vulkan.exe` | 6,161,408 | `07e49f7cbb4ede01ae4dd4c399d3a7e5846e3d2085c3128eff881e55cb7b1a0c` |
| `LICENSE` | 2,274 | `b14514ee5a83e198178f0cdb7369ca5f12eb2ba8712f23959bb3d4e1fe0a726a` |
| `models/realesrgan-x4plus.param` | 116,029 | `35330ececcea33b6c397a72548e788d5d53becee4734c50b7fada36e89f10a86` |
| `models/realesrgan-x4plus.bin` | 33,424,520 | `713ee713b0353afaa27976f0563a64a5043bd70b9bd8936c2e26e25ebcdbcddf` |

### Relationship to ONNX weights

ISC did not infer equivalence from filenames. `tools/verify_ncnn_weights.py` compares all
351 convolution layers against the official `RealESRGAN_x4plus.pth` **params_ema** checkpoint
used for ISC's ONNX export (checkpoint/hash in the CPU guide). All **16,684,416** NCNN weights
match that EMA after float16 truncation toward zero; all float32 biases match exactly and
the entire weight file is consumed. Maximum weight rounding error is 0.0034809112548828125.
This establishes parameter provenance, not pixel-identical CPU/GPU graph execution.

With the isolated development torch/NumPy environment from the CPU guide:

```powershell
.tools/sr-export-env/Scripts/python.exe tools/verify_ncnn_weights.py .tools/realesrgan-export/RealESRGAN_x4plus.pth .tools/vulkan-research/selected/models/realesrgan-x4plus.param .tools/vulkan-research/selected/models/realesrgan-x4plus.bin
```

Those paths are local verification inputs, not bundled artifacts or a required runtime setup.
Upstream executable MIT covers Xintao Wang/nihui; its pinned NCNN dependency is BSD-3-Clause
and libwebp has BSD/patent notices. The x4plus checkpoint uses the previously recorded
Real-ESRGAN BSD evidence; no separate model grant or training-data assurance is invented.

## Execution, limits and caches

The external process receives structured arguments without a shell or visible Windows
console, unique temporary directories and stripped-metadata lossless RGB PNG input.
ISC retains final encoding/metadata and resamples alpha separately with Pillow LANCZOS,
matching its CPU alpha policy. No transparent source is silently flattened. Default order:
oriented original → optional AI → optional removal → manual crop → resize/fit/pad → encoding.
Optional crop-before moves only the manual crop before both optional AI stages; see processing.md.

Validate exit status, output presence, decodability, PNG and exact 4× dimensions. Drain
diagnostics concurrently with bounded storage; retain GPU identity independently of verbose
percentage logs. Cancellation terminates, kills if necessary, reaps and cleans temporary files.
Timeout is 600 seconds. A single shared inference gate bounds neural operations; subprocess
tiles use NCNN's own memory policy, not the CPU adapter's 128/32 context assumption.

Current guardrails: **40,000,000 AI intermediate pixels, inclusive**; no blanket input-side cap; conservative host-memory
estimate ≤70% available RAM; temporary free space checked; output PNG ≤128 MiB. Tile64 bounds
GPU work, but VRAM/driver failures remain possible and are reported. GPU selection, adaptive
tiling and non-Windows executable preparation are not implemented.

CPU and Vulkan each retain at most four compressed intermediates/32 MiB. Keys distinguish
source pixels, artifact hashes/fingerprints, backend/build/device, precision and tile/alpha
parameters. Cropping before AI changes those stage inputs; crop-after preserves reusable
full-image stages. Resolve the effective backend before looking up output; fallback records CPU,
never labels a CPU cache hit as Vulkan. This build uses FP16 storage/packing and FP32
arithmetic. Crop-after and downstream size/encoding edits reuse unchanged upstream results.
Crop-before eligibility uses the integer selected region, while source-buffer memory still counts.
Cached pixels do not authorize export writes. Resource estimates are not allocation guarantees.

## Explicit output and incremental inspection

Only **Refresh output preview** requests preview processing. Confirmed export is a separate
explicit request. Assignment, opening/edits/crop/model changes, card refresh, set/layout
switching and export-review opening/cancellation never schedule processed outputs. Existing
exact valid cached output may display immediately; edits otherwise show stale output.
Original thumbnails and crop editing remain independent, automatic source-only work.

Inspection keeps current stat signatures/results; only new, changed or genuinely missing
results are inspected. Duplicate pending sources share work across assignments. Metadata
has a separate bounded cache from disposable thumbnails; evicted pixels can be reloaded
without invalidating known metadata. Routine unchanged display does not hash full files.
Explicit source refresh may recheck; external-change monitoring remains active.

Save does not fully reinspect. Review has an operation token separate from project/source
generation; pending results can still update the same document while editing is locked.
Cancel resumes monitoring without clearing results. Review reuses only signature-current
metadata and still hashes/verifies source/destination state independently. Actual retention
updates invalidate affected references, preserving unrelated results. No cached display state
is authorization to write. Identical-stat external edits remain a display-monitoring limit;
export's full content/state checks remain authoritative.
