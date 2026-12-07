# Public FP32 ONNX substitution — 2026-12-07

DEC-052, focused artifact substitution / pending owner review. Based on clean main `d71ce6b`.
No new dependency, model option, inference architecture, project schema or stage change.
Exact URLs, terms, backup and restoration: [model guide](../super-resolution.md).

## Artifact and preparation evidence

Hugging Face API/model card/export.py/LICENSE at immutable revision
`b20f3321199c8f4fd0a681642adcd3af86609c05` inspected on 2026-12-07. FP32 file
`realesrgan_x4plus.onnx`: **67,051,650 bytes**, SHA-256
`ec90f9f71386729be0d7ffb324ac4c61a55f3539c8e7ff42ab57984952005ce9`.
README and LFS metadata supply that digest; ISC independently verified downloaded bytes.
BSD-3-Clause publisher declaration/full licence matches ISC's retained Real-ESRGAN notice.

Actual `prepare_model()` downloaded from the immutable URL in **26.73 s**, streamed/verified
and atomically installed the new filename in `%LOCALAPPDATA%/ISC/models/`. This was explicitly
authorized evaluation/preparation, not triggered by preview/export/opening. A second real
preparation with network access replaced by a failing sentinel reused the exact installed file
and fingerprint without any download. Existing local exported and installed backup hashes
remained `43c406760a1e6ddb5521a99b2eee6b069a502b9543a2a859857a6ff4ffa76481`;
no new backup binary copies created or committed. No local conversion step or PyTorch required.

Actual ONNX checker (already-existing development environment, no install/conversion) and
ORT inspection confirmed opset17, FP32 `input` `[batch,3,height,width]` / `output`
`[batch,3,height_x4,width_x4]`, 1187 nodes, 702 initializers, no external tensor data.
All named parameter arrays and node operations/inputs/outputs/attributes compare exactly with
ISC's local graph. Producer metadata and dynamic batch annotation differ (PyTorch2.15.0 vs
2.9.1); ISC accepts symbolic batch but still supplies batch one. RGB /255 NCHW and output
clipping/rounding fit the existing adapter. No channel/order/range/tile conversion was added.
Direct real tensors 1×1, 11×7 and 65×63 produced finite exact 4× outputs with **0 maximum/mean
absolute difference**. Small/odd/rectangular sizes work; no blanket dimensions guarantee or
relaxation of resource/40-MP limits follows. Vulkan artifact/routing code is untouched; the
same parameter equality preserves the previous checkpoint relationship, without claiming a
new Vulkan hardware benchmark.

## Real-model comparison (separate from mocked tests)

Windows11 x64, CPython3.13.18, ORT1.32.0 CPUExecutionProvider (2 intra-op/1 inter-op threads),
NumPy2.5.5, Pillow12.3.0. Reused the prior two generated illustration inputs and previously
owner-authorized portrait photograph. No artwork download. EXIF-orient then RGBA, thumbnail
within145×145 with LANCZOS; same pixels/settings for each artifact. Production cores128,
context32, reflect prepad10; 4× LANCZOS alpha. No final resize/crop in this direct comparison.
Existing inference/tiling/removal code reused from the ordinary environment. No persistent
test environment or conversion environment was created.

| Sample | Input → output | Local CPU seconds | Public CPU seconds | Local → InSPyReNet seconds | Public → InSPyReNet seconds |
| --- | --- | ---: | ---: | ---: | ---: |
| Generated portrait / fine hair / clothing | 109×145 → 436×580 | 6.654 | 6.899 | 14.294 | 11.755 |
| Generated intricate silhouette | 145×109 → 580×436 | 6.915 | 6.955 | 11.478 | 11.364 |
| Owner-authorized portrait | 108×145 → 432×580 | 7.382 | 7.269 | 11.809 | 11.990 |

CPU session loading: local0.308 s / public0.259 s. Each upscale used an already-loaded session
but no completed pixel cache. Both outputs were exactly equal in every RGBA pixel across all
three samples: **max/mean difference0**, including eight-pixel bands around the production
tile boundary. Source bytes were unchanged. InSPyReNet Base used the same prepared pinned
model, restored working dimensions and cleared its completed cache before each call (session
reused). Removed RGBA images also had max/mean difference0; alpha range0–255 on each sample.
The first local removal includes session loading; subsequent times are warm, so the table is
not evidence of a public-artifact speedup. Single small-image passes, local-first ordering and
host load are not a controlled large-image benchmark. Timings are comparable on these cases.

Side-by-side local/public outputs and removal comparisons were visually inspected, including
hair/clothing, fine silhouette edges and the tile-boundary region. No replacement-specific
visible change/corruption/seam was observed, consistent with exact pixel equality. Existing
model smoothing and removal edge limitations remain; equal samples do not establish universal
quality or absence of baseline tiled-vs-whole seams. One-off ignored comparison results remain
in `.tools/public-onnx-comparison/`, clearly separated by artifact; no artwork is committed.

Existing opt-in real CPU/4× alpha regression separately passed (**1 test, 0.91 s**) using the
public artifact on a17×19 RGBA image with constant alpha77. Mocked tests retain both crop orders,
removal integration, explicit preview, inference-free review, CPU/Vulkan routing/fallback,
cancellation/resource limits and publication/source safety; no fresh real Vulkan run claimed.

## Automated and native checks

Focused CPU/Qt/Vulkan tests: **57 passed / 1 expected opt-in skip, 88.12 s**. New focused checks
cover actual immutable descriptor URL use by streamed preparation, idempotent no-network reuse,
fixed-one/symbolic batch acceptance and fixed-two rejection, explicit GUI consent with queued
I/O/no file picker, and artifact-revision changes invalidating existing processed preview keys.
Existing bad-size/hash/failure/cancellation checks preserve installed bytes and remove temporary
files. No ordinary test downloads. An unused QFileDialog product import was removed after lint;
the test's no-picker sentinel now patches Qt directly. Final control rerun: **23 passed, 42.61 s**.

Full suite, split into the established fresh process groups:

```powershell
$env:PYTHONUTF8='1'
$env:QT_QPA_PLATFORM='offscreen'
.venv/Scripts/python.exe -m pytest tests --ignore=tests/test_desktop.py --ignore=tests/test_incremental_inspection.py -q --basetemp=.tools/public-onnx-full-core --junitxml=.tools/public-onnx-full-core.xml
.venv/Scripts/python.exe -m pytest tests/test_desktop.py tests/test_incremental_inspection.py -q --basetemp=.tools/public-onnx-full-desktop --junitxml=.tools/public-onnx-full-desktop.xml
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check .
```

Remainder **576 passed / 4 skipped, 30.88 s**; desktop/inspection **70 passed / 4 existing Qt
drag-constructor deprecations, 83.58 s**. Total **646 passed / 4 expected skips**, all650 cases.
Skips: unavailable directory-symlink privilege, two opt-in removal tests and opt-in real SR
(run separately above). Ruff lint/format, diff checks, all11 authored example structural/domain/
round-trip/parity checks and offline lock/build checks pass. Dependencies/lock unchanged.
Existing installed-wheel environment is reused for installation/import/CLI/CPU model preparation
smoke checks; ordinary imaging/Qt remains usable without optional AI packages. Source/wheel
contents contain current code/schema/notices, no model binaries, private inputs or environments.

Native Windows main window/defaults dialog inspected using isolated empty project/preferences
and a simulated absent installation target, leaving real model files/owner window untouched.
Prepare CPU model showed a readable wrapped consent question with immutable URL, size67.05 MB,
checksum, BSD terms and destination. Declining did not queue a download or alter settings;
Cancel closed the isolated editor/window. Real acquisition/reuse were verified at service level,
not claimed as native clicking Yes. Only a harmless inherited-stdin launch warning occurred.
No screenshot or walkthrough deliverables. Artifact comparison images were inspected locally.

## Limits and deferred work

Sample evidence supports adopting this public FP32 artifact, not general quality/performance
equivalence across all machines/sizes/providers. Network availability/terms at source may change;
immutable bytes and exact pin are mandatory. Previously generated CPU caches are distinguished
by new revision/hash/filename using existing infrastructure; Vulkan keys are unchanged. ICC
colour management and the agreed cross-workflow reuse refactor remain deferred (model guide).
No ICC normalization, extra backend, dependency, compatibility reader or unrelated GUI changes.
