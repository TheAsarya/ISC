# Optional local background removal

Current selection (2026-12-04, DEC-039): **InSPyReNet Base ONNX is the default model**.
Removal defaults **off overall**, inherited through project/set/type/slot; explicit slot Booleans can enable or disable it. **U²-NetP/rembg 2.0.88** remains an explicit alternative.
This owner amendment supersedes the attachment's evaluation-only U²-NetP default.
Images stay local; no cloud API, mask editor, background replacement or implicit fallback.

## Model selection and preparation

Install the optional extra, then restart ISC:

```text
uv sync --locked --extra desktop --extra imaging --extra background-removal
```

Ordinary ISC/core/processing needs no removal dependencies or model. The extra declares
numpy and CPU ONNX Runtime directly, alongside rembg. No PyTorch, torchvision or
transparent-background runtime installation is needed. InSPyReNet never imports rembg.
Windows may need the Visual C++ 2019-or-newer runtime. This is development CPU verification,
not every-Windows-version or packaged-release certification.

Optional `background_model` values are `inspyrenet-base` and `u2netp`. Active project
`output.processing`, set `overrides.processing`, then image-type-in-set processing
settings supply defaults; optional `slot_processing[].background_model` overrides them.
Omitted model inherits and ultimately resolves to InSPyReNet. Optional removal Booleans
inherit through the same scopes and ultimately resolve false; explicit true/false are retained.
Selection never enables removal.
The editor shows the effective model, scope and slot selectors with `inherit`, plus the
existing Restore inheritance action. Choices save even with removal off/missing dependencies.
No version dispatch, aliases, migration or alternate representations are added.

Prepare model acts on the effective selected model. A default-No confirmation discloses
identity, terms, source, approximate size and exact local destination **before** downloading:

| Model | Actual pinned size | Application model filename |
| --- | --- | --- |
| InSPyReNet Base ONNX v1.0.0 | 395,399,874 bytes (~395.4 MB / 377.1 MiB) | `inspyrenet_base.onnx` |
| U²-NetP | 4,574,861 bytes (~4.57 MB / 4.36 MiB) | `u2netp.onnx` |

Windows storage: `%LOCALAPPDATA%\ISC\models\`; non-Windows fallback:
`~/.local/share/ISC/models/`. Models never live in projects or thumbnail caches.
Optional Python packages add their own installation size. InSPyReNet is substantially
heavier than U²-NetP (several GB of process memory measured); see the evaluation record.

Streaming downloads are size-bounded, cancellable, checked in chunks, and atomically
published from a temporary file. Failure preserves an existing model. Opening, previewing
and exporting never download. Missing/corrupt models, dependencies or inference failures
produce model-specific actionable errors: prepare/install or disable removal. No silent
model fallback or untreated export. Source files remain unchanged.

## InSPyReNet sources, terms and fixed-input contract

Primary sources checked 2026-12-04:

- [Published export and attribution](https://github.com/yashmishra12/inspyrenet-onnx):
  unmodified upstream Base weights repackaged as ONNX, MIT terms; references checkpoint
  from transparent-background 1.2.12. This is documentary attribution, not an ISC training claim.
- [Release v1.0.0](https://github.com/yashmishra12/inspyrenet-onnx/releases/tag/v1.0.0)
  and [GitHub release metadata](https://api.github.com/repos/yashmishra12/inspyrenet-onnx/releases/tags/v1.0.0):
  asset size and SHA-256 verified against actual downloaded bytes. Pinned artifact:
  https://github.com/yashmishra12/inspyrenet-onnx/releases/download/v1.0.0/inspyrenet_base.onnx
- SHA-256: `31b7b16a77407d0c4a0d00c6c0e2790a53dacf8c0baf0eaa8ab0cc094951d016`.
- [Export script](https://github.com/yashmishra12/inspyrenet-onnx/blob/main/export_onnx.py):
  opset 17, named input/output, fixed 1024 square, dynamic batch. Actual graph inspection
  confirmed opset/input and terminal sigmoid/min/max normalization operations. ORT metadata
  declares symbolic output spatial dimensions; actual output is checked as `[1,1,1024,1024]`.
- [Upstream inference](https://github.com/plemeri/transparent-background/blob/1.2.12/transparent_background/InSPyReNet.py)
  applies sigmoid then min/max normalization; ISC does neither again.
- [Upstream preprocessing/restoration](https://github.com/plemeri/transparent-background/blob/1.2.12/transparent_background/Remover.py)
  and [utilities](https://github.com/plemeri/transparent-background/blob/1.2.12/transparent_background/utils.py):
  RGB, bilinear fixed resize, /255, ImageNet means/std, tensor layout; restoration uses
  bilinear `align_corners=True`. ISC implements the fixed-input case only. Upstream's
  normal Base path can use dynamic resolution; **no equivalence/parity is claimed**.
- MIT copyright/permission notices retained in
  [export notice](../src/isc/notices/inspyrenet-onnx-MIT.txt) and
  [upstream notice](../src/isc/notices/transparent-background-MIT.txt), included in the wheel.
  ISC-owned code is MIT (DEC-047); release redistribution still needs its own review.

ISC uses RGB bilinear resize to 1024x1024, float32 /255, means [0.485,0.456,0.406],
standard deviations [0.229,0.224,0.225], contiguous batch-one NCHW. The full-resolution
soft foreground mask is reconstructed by endpoint-aligned bilinear interpolation without
PyTorch or thresholding; malformed shapes, nonfinite or out-of-range values fail clearly.
Shared code multiplies this mask with existing alpha while leaving RGB content unchanged.
Default order: orientation -> optional AI upscale -> removal -> manual crop -> resize/pad
-> final encoding. Crop-before instead applies the manual source-space crop before both
optional AI stages; see processing.md. PNG/WebP
preserve alpha; JPEG/BMP flatten with the configured colour. Original/output comparison stays.

## Sources and terms checked

| Primary source (accessed 2026-12-03) | Established facts |
| --- | --- |
| [rembg release metadata](https://pypi.org/project/rembg/2.0.88/) and [MIT licence](https://github.com/danielgatis/rembg/blob/main/LICENSE.txt) | Maintained Python library, CPU extra, Python 3.13 support, MIT software licence; weights have separate terms. ISC pins 2.0.88 and does not choose its default model. |
| [Official U²-Net repository/licence](https://github.com/xuebinqin/U-2-Net) and [author's model-licence clarification #208](https://github.com/xuebinqin/U-2-Net/issues/208) | Apache-2.0 repository; author says released models follow that licence and identifies DUTS training data. The author separately cautions that dataset licences are outside their control. This is not a blanket legal guarantee for every downstream commercial use. |
| [rembg U2-NetP implementation](https://github.com/danielgatis/rembg/blob/v2.0.88/rembg/sessions/u2netp.py) | Explicit model name, upstream ONNX download and published MD5 `8e83ca70e441ab06c318d82300c84806`; mask inference uses a 320×320 model input. |
| [ONNX Runtime installation requirements](https://onnxruntime.ai/docs/install/) | Windows CPU installation and Visual C++ 2019-or-newer runtime requirement; GPU dependencies are unnecessary here. |

Retain upstream attribution/licence notices when redistributing optional software or
weights. ISC does not bundle model weights. ISC-owned code is MIT; this does not relicense
models or optional dependencies. See ../THIRD_PARTY_NOTICES.md.
Dataset and redistribution obligations need release-specific review; no paid/cloud model
terms are implicitly accepted. BRIA/default rembg or third-party hosted API models are not used.

## Shared lifecycle and verification

A small built-in descriptor registry and model-specific session/mask functions serve only
these two models. Shared preparation, lifecycle, errors, alpha composition and cache live
in `services.background`; model details live in `services.background_models`. Core resolves
only serializable identifiers/recipes and has no numeric runtime or I/O imports.

Inference is serialized with cancellable lock waiting. Retain at most one heavyweight CPU
session; release it before switching models. File identity includes path, size, timestamps
and file identity; successful integrity verification is reused only while unchanged. After
changes, rehash/reload before use. Source content, artifact identity/checksum, model ID and
pre/postprocessing revision distinguish cached results across models. Compressed cache is
bounded to eight entries / 32 MiB globally across models, independent of the derived cache.
Checksummed model reads stream in 1 MiB chunks; never load the whole artifact just to hash it.

Inference/download work is off the GUI thread. Cancellation is checked while waiting and
between phases/chunks. A running ONNX operation may finish before cancellation takes effect;
its cancelled/stale result cannot update the preview or authorize export. Model selection
invalidates pending previews without changing assignments/crops/other settings. File changes
during inference fail rather than publishing results from a superseded model.

Normal tests use small controlled bytes and mocked inference: no network or heavy model
loads. Separate real Windows CPU results, memory definitions, source dimensions and missing
PyTorch comparison are in [InSPyReNet evaluation](verification/inspyrenet.md). The earlier
[U²-NetP processing checkpoint](verification/processing.md) is historical evidence.
The extension is implemented / pending owner inspection only after delivery checks pass.

## Explicit output and shared work (DEC-040)

Opening the editor loads the original only; removal needs Refresh output preview. Crop,
dimensions and encoder changes mark output stale and reuse a valid full-image inference result
when refreshed in crop-after mode. Crop-before uses/caches only the selected source region,
so crop changes can invalidate upstream results. No U²-NetP substitute for an InSPyReNet preview.
After inference begins it completes shared cache work even if one consumer cancels; downstream
work for that consumer stops, queued consumers may reuse it, and closed widgets ignore delivery.
The dialog never joins worker threads. Export review never runs removal; execution does so
only after scope/overwrite review. Inference progress is indeterminate with the selected model.

Preparation is idempotent in the service, not just the button: valid expected weights report
Already installed and ready without downloading. Missing/corrupt weights follow the explicit
consent/atomic repair workflow. Optional explicit service `force=True` re-download retains
existing valid bytes if the replacement fails. No model/content/prompt downloads occur on load.


Optional Real-ESRGAN preprocessing now precedes removal (DEC-046). InSPyReNet still receives
1024×1024 for inference, then reconstructs its mask at the supplied working image size,
including 4× dimensions. Its result cache distinguishes input RGBA dimensions and content.
See [super-resolution](super-resolution.md); neither operation implies a quality improvement.
