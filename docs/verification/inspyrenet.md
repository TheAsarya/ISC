# InSPyReNet extension verification — 2026-12-04

Status: implemented / pending owner inspection after the delivery checks below.
The owner's latest instruction selects InSPyReNet by default; removal remains off.
No stage renumbering or complete Stage 4 acceptance. No screenshots/walkthrough requested.

## Documentary and graph verification

Release API size/digest and actual downloaded bytes match the pinned descriptor.
Upstream/export MIT notices are retained under `src/isc/notices/` and included in the wheel.
Primary source/terms links and preprocessing details are in [the model guide](../background-removal.md).
Actual graph inspection used isolated `onnx 1.23.2`, outside ISC's normal dependencies:
opset 17; float input `input`, `['batch',3,1024,1024]`; float output `output` with symbolic
metadata dimensions. Terminal nodes include Sigmoid, ReduceMin/Sub, ReduceMax/Sub and
Div. Runtime output verified `[1,1,1024,1024]`, finite probabilities. No second normalization.
No PyTorch/torchvision/transparent-background runtime dependency. PyTorch/torchvision are
not installed in the development environment. An equivalent upstream fixed-input PyTorch
comparison was not performed; neither conversion parity nor dynamic-resolution parity is
claimed. Interpolation tests use small known endpoint/interior/degenerate-axis examples.

## Real Windows CPU evaluation (separate from ordinary tests)

Windows 11 build 26200; CPython 3.13.18; Intel Core i5-12400F (6 cores / 12 logical);
17,007,964,160 physical RAM bytes (~15.84 GiB); ORT CPUExecutionProvider 1.32.0,
numpy 2.5.5, Pillow 12.3.0, rembg 2.0.88. Intra-op threads 2 / inter-op 1.
Models ran serially in separate processes, with no network in inference.
Sources: two locally generated drawings (hair/patterned clothing and intricate silhouette),
plus three owner-provided photographic samples selected from the supplied local paths.
Sources and cutouts are private ignored evaluation data, never included in Git/builds.
All five inputs matched between models; checksums were recorded locally and input bytes
were unchanged. Drawings are synthetic diagnostic illustrations, not game artwork.

Session load is the session factory alone. The first uncached end-to-end operation also
includes lazy dependency imports where needed; those costs are not labelled inference.
Warm inference explicitly clears the compressed result cache, reusing the session.
Cached measurements perform no ONNX run. ONNX columns time `session.run` only; end-to-end
includes preprocessing, restoration, alpha composition and cache encoding/decoding.
A separate fresh process was used for the larger third photo. These are observations on
small chosen inputs, not thresholds, benchmarks, quality guarantees or application gates.

| Model | Storage bytes | Session load, first / larger-photo process (s) | Maximum process peak working set / peak commit (GiB) |
| --- | ---: | ---: | ---: |
| inspyrenet-base | 395,399,874 | 1.650 / 1.854 | 3.415 / 5.057 |
| u2netp | 4,574,861 | 0.062 / 0.083 | 0.714 / 1.416 |

Memory is Windows `GetProcessMemoryInfo(PROCESS_MEMORY_COUNTERS_EX)` lifetime
`PeakWorkingSetSize` and `PeakPagefileUsage` (peak private commit), not Python tracemalloc,
instantaneous array size or GPU memory. It includes interpreter/imports/ORT arenas, decoded
images, caches and masks. See [Microsoft's field definitions](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters_ex).

| Input | Oriented dimensions | Model | First uncached total / ONNX (s) | Warm total / ONNX (s) | Cached total (s) |
| --- | --- | --- | ---: | ---: | ---: |
| Generated portrait/hair/clothing | 600x800 | inspyrenet-base | 12.920 / 11.085 | 11.494 / 11.404 | 0.005 |
| Generated intricate silhouette | 800x600 | inspyrenet-base | 11.641 / 11.564 | 12.966 / 12.880 | 0.007 |
| Owner photo A | 570x763 | inspyrenet-base | 12.867 / 12.740 | 11.943 / 11.823 | 0.013 |
| Owner photo B | 640x800 | inspyrenet-base | 11.733 / 11.603 | 11.852 / 11.704 | 0.019 |
| Owner photo C | 1440x2160 | inspyrenet-base | 16.361 / 13.654 | 13.996 / 13.254 | 0.113 |
| Generated portrait/hair/clothing | 600x800 | u2netp | 2.165 / 0.285 | 0.299 / 0.268 | 0.006 |
| Generated intricate silhouette | 800x600 | u2netp | 0.323 / 0.292 | 0.328 / 0.297 | 0.007 |
| Owner photo A | 570x763 | u2netp | 0.343 / 0.283 | 0.359 / 0.299 | 0.013 |
| Owner photo B | 640x800 | u2netp | 0.387 / 0.306 | 0.373 / 0.299 | 0.015 |
| Owner photo C | 1440x2160 | u2netp | 2.587 / 0.333 | 0.876 / 0.311 | 0.108 |

Both models returned original-oriented-resolution RGBA with alpha extrema 0–255 on each
input. This confirms pipeline execution, not fine-hair/clothing quality or a quality win.
The owner will inspect cutout quality. The existing-alpha multiplication and exact RGB
preservation are additionally covered with controlled known masks, not inferred from photos.
First integrity hash cost was ~0.366 s InSPyReNet / 0.014 s U²-NetP in the first process;
subsequent unchanged-file verification reuses the successful fingerprint. InSPyReNet's
fixed 1024 path is materially slower/heavier than the 320 U²-NetP path on this CPU.

## Delivery checks

Commands used from the repository root (local uv is `.tools/uv.exe` here):

```powershell
uv sync --locked --offline --extra desktop --extra imaging --extra background-removal
$env:QT_QPA_PLATFORM='offscreen'
$env:ISC_REQUIRE_RUNTIME_TESTS='1'
python -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/inspyrenet-release --junitxml=.tools/inspyrenet-release.xml
python -m ruff check .
python -m ruff format --check .
uv build --offline
# Explicit opt-in; models must already be prepared. No downloads in the test:
$env:ISC_TEST_REAL_MODEL='1'
python -m pytest tests/test_background.py::test_real_local_inference_already_prepared_model -q
Remove-Item Env:ISC_TEST_REAL_MODEL
```

Final full suite: **463 passed, 3 skipped, 4 warnings in 66.18 s**. Skips are one Windows
directory-symlink privilege limitation and two deliberately opt-in real-model cases. The
warnings are existing Qt drag-event constructor deprecations. Two already-prepared real-model
opt-in tests passed in 16.98 s, separate from the five-input CPU evaluation above. Ruff
passed (83 Python files formatted). All 11 current examples passed structural/semantic,
project round-trip and embedded-template parity checks. Source/wheel builds passed offline.
Archive inspection confirmed both notices/new backend/three schemas; no models, evaluation
images, local tools or environments included. Isolated installed wheel with only desktop/
imaging extras (no numpy, ONNX Runtime or rembg) passed import/schemas, four real encoders, BMP export, original
preservation, current-format reopen, Qt processing preview and unavailable-removal/disable
recovery. One selected-model consent Qt test passed, including declining both downloads.
Locked setup passed; benign cache rename/hardlink warnings fell back to copying. Ordinary tests
never download models or run heavy inference: opt-in real tests require already prepared
files. Missing dependencies/models, malformed masks, explicit downloads, model-aware caches,
session switching/replacement, cancellation/staleness, inheritance/persistence and preview/
export routing are tested separately from the real evaluation above.

## Remaining limits

No upstream PyTorch fidelity comparison or dynamic-resolution equivalence; no quality
ranking/target-game compatibility claim. Model downloads need explicit consent. Running
ONNX work is cooperatively cancelled after it returns, not forcibly interrupted. Large model
and process memory can be unsuitable for constrained computers; choose U²-NetP explicitly
or disable removal. Files changed during inference fail; there is no adversarial filesystem
transaction guarantee. No bundled model, photos, masks, mask editor, cloud service or added
future-model abstractions. Owner GUI/quality acceptance remains outstanding.
