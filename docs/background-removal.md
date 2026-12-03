# Optional automatic background removal

Selected 2026-12-03: **rembg 2.0.88**, CPU ONNX Runtime, explicit **U²-NetP**. No
cloud API, default-model auto-selection, mask editor or replacement-background feature.
Images stay local. Model output is a best-effort salient-object mask; the small model
can miss hair/transparent objects or keep the wrong subject. Owner inspection is required.

## Sources and terms checked

| Primary source (accessed 2026-12-03) | Established facts |
| --- | --- |
| [rembg release metadata](https://pypi.org/project/rembg/2.0.88/) and [MIT licence](https://github.com/danielgatis/rembg/blob/main/LICENSE.txt) | Maintained Python library, CPU extra, Python 3.13 support, MIT software licence; weights have separate terms. ISC pins 2.0.88 and does not choose its default model. |
| [Official U²-Net repository/licence](https://github.com/xuebinqin/U-2-Net) and [author's model-licence clarification #208](https://github.com/xuebinqin/U-2-Net/issues/208) | Apache-2.0 repository; author says released models follow that licence and identifies DUTS training data. The author separately cautions that dataset licences are outside their control. This is not a blanket legal guarantee for every downstream commercial use. |
| [rembg U2-NetP implementation](https://github.com/danielgatis/rembg/blob/v2.0.88/rembg/sessions/u2netp.py) | Explicit model name, upstream ONNX download and published MD5 `8e83ca70e441ab06c318d82300c84806`; mask inference uses a 320×320 model input. |
| [ONNX Runtime installation requirements](https://onnxruntime.ai/docs/install/) | Windows CPU installation and Visual C++ 2019-or-newer runtime requirement; GPU dependencies are unnecessary here. |

Retain upstream attribution/licence notices when redistributing optional software or
weights. ISC does not bundle model weights and does not select a licence for ISC itself.
Dataset and redistribution obligations need release-specific review; no paid/cloud model
terms are implicitly accepted. BRIA/default rembg or third-party hosted API models are not used.

## Setup and first use

Ordinary processing needs only desktop/imaging extras. Optional removal setup:

```text
uv sync --locked --extra desktop --extra imaging --extra background-removal
```

Restart ISC after installing dependencies. Windows may also need Microsoft's Visual C++
runtime noted above. No GPU/CUDA installation is required. The locked Windows verification
used ONNX Runtime 1.32.0; this is not packaged-release or every-Windows-version certification.
The optional extra includes ONNX Runtime and scientific Python dependencies; their install
downloads/disk usage are additional to the model-weight size disclosed below.

The per-slot Remove background checkbox is off by default. It runs before crop/resize/pad
and final encoding, preserves existing alpha, and is saved independently of shared sources.
Original and output are shown separately in the selected-slot editor. PNG/WebP preserve
the mask's alpha; JPEG/BMP flatten against the configured RGB background.

Prepare model discloses the model, terms, source, approximate 4.7 MB download and destination
before offering a default-No confirmation. Actual ONNX size verified: 4,574,861 bytes
(about 4.57 MB / 4.36 MiB). Source:
[rembg U2-NetP ONNX release](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx).
Windows storage is `%LOCALAPPDATA%\ISC\models\u2netp.onnx`; non-Windows fallback is
`~/.local/share/ISC/models/u2netp.onnx`. It is application data, separate from project
originals and evictable thumbnails. Download uses a verified temporary file and atomic
publication, size bound and cancellation; it does not overwrite a good model on failure.

Opening a project, previewing or exporting never downloads a model. Missing/corrupt model,
missing optional package/runtime or inference failure produces an operation-specific error;
disable removal to proceed without it. ISC never substitutes an untreated export silently.
The local session adapter returns only the verified selected file and prevents rembg's
automatic download/default selection. One CPU session is reused; compressed results are
bounded. A running ONNX kernel is not interruptible; cancellation prevents its result from
being applied or exported after the kernel returns. Normal tests use fake dependencies/
masks and controlled download bytes. Real inference verification is opt-in and does not
download within the test; see [verification](verification/processing.md).
