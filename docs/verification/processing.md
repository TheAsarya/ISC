# Processing increment verification

2026-12-03, Windows 11 x64 (10.0.26200), CPython 3.13.18, uv 0.13.12,
PySide6-Essentials 6.12.1, Pillow 12.3.0. Optional real inference used rembg 2.0.88
and ONNX Runtime 1.32.0 with CPUExecutionProvider only. This records the actual local
environment, not future packaged releases or all Windows configurations.

The owner accepted the browser/import/export baseline for this extension. Conversion,
resize/crop and optional automatic removal remain **implemented / pending owner inspection**.
Stage 4 is whole/pending. The [refinement register](../refinements.md) distinguishes
implementation and owner acceptance. No screenshots or inspection walkthroughs were
produced; the owner will inspect the GUI directly.

## Automated evidence

```powershell
$env:PYTHONUTF8 = '1'
$env:QT_QPA_PLATFORM = 'offscreen'
$env:ISC_REQUIRE_RUNTIME_TESTS = '1'
.\.venv\Scripts\python.exe -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/processing-delivery --junitxml=.tools/processing-delivery.xml --maxfail=3
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

The targeted processing/review/service/Qt/backend run completed **52 passed, 1 skipped
in 8.85 seconds** before the final BMP-header assertion. The skip deliberately requires
an opt-in real model test, not a missing mandatory runtime dependency. A completed full
run before the final modal-lifetime tests passed **445 tests, 2 skipped, 4 warnings in
62.64 seconds**. Final delivery results are appended below. Earlier implementation runs
found stale expected preserve-only filenames, implicit ICC copying and oversized EXIF
encoding; current regressions assert the corrected behaviour rather than preserving old
contract expectations. One earlier attempt encountered the already recorded intermittent
Qt worker stall and was stopped; completed runs, not partial output, are counted here.

Coverage uses generated images and controlled HTTP fixtures, never downloaded artwork:

- Actual PNG, JPEG, WebP and BMP encoding and decoded format/dimensions; JPEG/WebP quality
  affects output, WebP lossless round-trips pixels, and generated RGB BMP is 24-bit.
- Fit/crop/pad for portrait/landscape/aspect/upscaling combinations, exact crop-to-fill
  output sizes, normalized boundaries, crop moving/edge resizing/reset and unchanged
  coordinates after canvas resizing. No-op fitting retains byte copying.
- Project/set/image-type format precedence, inactive inheritance, stored per-slot crop/
  removal, independent shared assignments and reset on changed/cleared source.
- Actual Qt controls and save/reopen, stale preview and source-signature rejection,
  missing-source configuration, parent project/assignment generation guards, and target
  folder opening without creating directories. These are offscreen widget tests, not a
  claim of owner inspection or newly verified third-party application compatibility.
- EXIF orientation once, Artist preservation, stale technical tags removed, PNG prompt
  text retained, compatible RGB ICC retained and incompatible non-RGB profile omitted.
  Oversized metadata rejected by an encoder is dropped with an advisory warning; output
  still encodes and original bytes remain untouched.
- Complete unchanged animation/container copy, explicit representative consent, APNG
  default poster skipped consistently in preview/export, and identified static result.
- Actual generated-output digests and suffix-driven collisions, identical re-export,
  different existing outputs, processing/publication failure, original/project/link/
  containment safeguards, partial results and cancellation.
- Local and managed originals, all retention policies, distinct derivatives, shared keep
  references, archive byte identity, failed reference saves, original-discarded reprocessing
  refusal and unchanged derivative copying when no pixel work is requested.
- Fake optional dependencies/masks test missing packages/models, corrupt models, session
  reuse, bounded caches, inference cancellation and explicit checked atomic download.
  Normal tests perform no model download; background-removal GUI integration is mocked.

All 11 current example documents passed structural validation, semantic integrity,
project round trips and authored/embedded template parity. Synthetic examples/regression
fixtures remain alongside revised BMP portrait and transparent PNG sprite examples.

## Encoder and installed-package evidence

Offline source archive and wheel builds passed using `.tools/uv.exe build --offline
--cache-dir .tools/uv-cache`. Inspection found all three schemas and new processing services,
with no `.tools`, `.venv`, `.git`, personal editor settings or ONNX model artifacts in the
source archive. The cache-location warning was checked against actual archive contents.

A clean `.tools/processing-wheel` environment installed the wheel with desktop/imaging
extras only. `rembg` was absent. Isolated Python (`-I`, working outside the checkout root)
imported ISC from that environment's site-packages and exercised packaged contracts,
generated-image encoders, project save/reopen, original preservation and export.

| Actual output encoder | Input / operation | Decoded result |
| --- | --- | --- |
| PNG | Generated RGBA PNG 320×600, fit to 100×100 | PNG 53×100 |
| JPEG | Same input, fit and opaque flatten | JPEG 53×100 |
| WebP | Same input, fit | WebP 53×100 |
| BMP | Same input, fit and opaque flatten | BMP 53×100 |
| BMP practical portrait | Generated input, BGII EE large template, crop-to-fill | BMP 210×330, original local PNG retained through distinct reference |

The installed Qt editor produced original/output previews without rembg. Enabling removal
reported the missing dependency; disabling it recovered the preview. No untreated removal
substitute was exported. Installed GUI checks used Qt offscreen; no screenshot was captured.

## Separate real inference evidence

Model preparation was disclosed before downloading: approximately 4.7 MB, upstream release
URL, application-level `%LOCALAPPDATA%\ISC\models\u2netp.onnx`, separate from projects.
The explicitly authorized preparation downloaded 4,574,861 bytes and verified the upstream
MD5. Observed SHA-256:
`309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8`.
Terms and source links are recorded in [background-removal.md](../background-removal.md).

Opt-in command (uses an already prepared local model; never downloads in pytest):

```powershell
$env:ISC_TEST_REAL_MODEL = '1'
.\.venv\Scripts\python.exe -m pytest -q tests/test_background.py::test_real_local_inference_already_prepared_model
```

**1 passed in 39.00 seconds**, including initial imports/session work. The input was a
generated blue ellipse on a white 192×192 RGBA canvas. A separate local service smoke
processed that same kind of generated input through real removal, resize/pad and encoding:

- PNG output 128×128, observed alpha range 0–255.
- JPEG output 128×128 RGB, transparent background flattened to the configured white.
- Original input bytes unchanged; one CPU session reused and one removal result cached.
- Observed first processing call 3.370 seconds, cached second 0.013 seconds. These small-
  fixture timings are not performance promises or an accuracy benchmark.
- No image upload, cloud API, game artwork or foreground-quality claim. Normal test passes
  are not presented as real inference evidence.

## Material limits

Original-edition BGII small portraits require researched 8-bit BMP; generated BMP is 24-bit.
Externally prepared indexed BMP can be copied unchanged with pixel work disabled. DPI is
source-derived, not enforced. No in-game testing, complete game exporter, packaged codec
support, broad drag-source compatibility, colour-managed CMYK workflow or exhaustive private
metadata preservation is claimed. Processing containers yields only the explicitly selected
representative, not complete animation/document output. Missing originals after explicit
discard cannot be reconstructed from a derivative; reassign an original to process again.
Already exported archives are not general cleanup targets. Large images can be expensive;
running decode/encode/copy/ONNX kernels cannot be interrupted mid-call. Safe publication is
not a malicious cross-process namespace transaction; existing filesystem limitations remain.

## Delivery result

Final full command above: **447 passed, 2 skipped, 4 warnings in 58.20 seconds**. Skips:
directory-symlink privilege unavailable and deliberately opt-in real inference. Warnings:
existing Qt drag-event constructor deprecations. Final source original-inspection suffix
wording was clarified to distinguish preserve-source hints from processed destinations;
imaging regressions were rerun separately. Ruff and all 11 current fixtures passed. Source
and wheel rebuilt; the final isolated installed-package check without rembg passed all
four encoders, BMP export, original preservation, GUI preview and unavailable-removal recovery.
The increment is implemented / pending owner inspection; no stage acceptance is inferred
from automated results.
