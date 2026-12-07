# Real-ESRGAN / licensing extension — 2026-12-05

Default CPU artifact/hosting statements below are historical: DEC-052 selects the public
FP32 ONNX. Current pins, backup and comparison: [public ONNX verification](public-onnx.md).


Historical CPU-only checkpoint: optional Vulkan and current lifecycle policy are now covered
in [the subsequent verification record](vulkan-inspection.md). Earlier “no GPU” limits below
describe this checkpoint, superseded by DEC-048–049.

Status: implemented / pending owner inspection. This is the explicitly authorized processing
extension, with fixed stage numbering. Stage 4 and Stage 8 acceptance remain outstanding.

## Provenance and numerical verification

See [the model guide](../super-resolution.md) for primary URLs, access date, pinned source
commits, checkpoint/ONNX SHA-256, full tensor contract, export instructions and terms.
The official EMA checkpoint was exported locally using upstream RRDBNet23 definitions,
torch 2.9.1+cpu and onnx 1.20.0 in a separate CPython 3.13.18 environment. ONNX checker passed.
Neither checksum was supplied by the publisher; both were calculated locally. No model was
published or added to Git/distributions. Runtime uses CPU ONNX only; hosting is unresolved.

Separate real reference run: ONNX Runtime 1.23.2, NumPy 2.3.5, Pillow 12.0.0, Windows x64.
Deterministic seed 42, RGB float input [1,3,17,19], same EMA weights:

| Measurement | Actual result |
| --- | ---: |
| ONNX vs PyTorch raw tensor maximum / mean absolute difference | 4.47035e-6 / 3.48022e-7 |
| 65×57 random RGBA, whole ONNX vs PyTorch, maximum / mean 8-bit difference | 1 / 0.00003796 |
| Alpha against identical declared LANCZOS policy | Equal |
| Output size | 260×228 |
| 32-pixel test cores, 32 context, vs whole image: maximum / mean 8-bit difference | 11 / 0.09017 |
| Tiled / whole ONNX elapsed on that small sample | 6.660 / 1.406 seconds |

The small-core test deliberately crosses seams; runtime uses 128-pixel cores with the same
32-pixel context. Finite context is approximate, not whole-image equality. Deterministic
mock graphs additionally check actual 128-bounded tiling implementation, odd/small/one-pixel
edges, RGB order/normalization, correct borders and alpha. No universal quality guarantee.
Reference verification is opt-in development tooling, never an ordinary test dependency.

## Real preprocessing → InSPyReNet comparison

Windows 11 build 26300, CPython 3.13.18; ORT CPU 1.32.0, NumPy 2.5.5, Pillow 12.3.0;
CPU intra-op 2/inter-op 1. Same local portrait and generated illustrations used in the earlier
removal evaluation, with explicit thumbnail derivatives (long edge **96**, not full-size tests).
No artwork downloads. SHA-256 before/after confirmed originals unchanged; inputs/results
stay in ignored private .tools directories. Each baseline and AI path used identical pixels.

| Source | Full oriented size → tested size | Baseline removal (s) | AI preprocessing / subsequent removal (s) | AI/removal output |
| --- | --- | ---: | ---: | --- |
| Owner photo A | 570×763 → 72×96 | 30.806 | 3.020 / 11.580 | 288×384 RGBA |
| Generated hair/clothing portrait | 600×800 → 72×96 | 14.763 | 3.564 / 12.999 | 288×384 RGBA |
| Generated intricate silhouette | 800×600 → 96×72 | 14.632 | 3.168 / 12.078 | 384×288 RGBA |

These are first uncached end-to-end times, including lazy imports/session setup where needed,
not isolated kernel timings or speed comparisons. Maximum process lifetime peak working set
3,683,975,168 bytes (~3.43 GiB), peak private commit 5,446,696,960 bytes (~5.07 GiB), measured
with Windows GetProcessMemoryInfo. Both sessions/caches were resident; no GPU provider.
All completed results had alpha spanning background/foreground and retained the supplied
working dimensions: InSPyReNet's 1024 inference input did not replace output dimensions.

Visual comparison: this tiny photographic baseline lost the head while the AI path retained
more of it; the generated portrait's AI path incorrectly removed most clothing and retained
background streaks. The silhouette path preserved the enlarged outline/hole, with smoother
edges and some remaining unwanted fragments. These mixed results are not a quality win.
The 96-pixel derivatives are diagnostic, not representative full-resolution export assurance.

Additional supplied BMP portrait comparisons were attempted but the subsequent AI preflight
refused insufficient available memory (approximately 673 MiB estimated SR headroom). A
landscape illustration completed on a later fresh process. Limits were retained; no silent
resolution reduction. Full-size portraits and complete five-sample comparison remain unverified
on this busy host. Completed-data cache reuse, pipeline order and restored-mask dimensions
are also independently covered using controlled inference substitutes.

## GUI inspection

Actual native ISC window, isolated generated 41×57 PNG/project and isolated application
preferences: inspected adjacent AI labels, inherited/off defaults, model preparation returning
Already installed and ready, explicit project enablement, and 164×228 card prediction with
no pixel processing. Individual-image dialog loaded the original comparison first; explicit
Refresh then produced a real **PNG 164×228** with removal off. Both original/output remained
available; previews and settings were responsive. Automated narrow-layout/wheel/scope tests
supplemented inspection. Early automation timeouts recovered after reconnecting; a subsequent
360 Total Security hardlink prompt was handled by the owner, never by the agent. Native local
file-selection disclosure and all Windows scaling combinations were not manually exercised;
consent/decline/late-result behavior is covered in Qt tests. No screenshot deliverable requested.

## Delivery checks

Commands from repository root (local uv executable .tools/uv.exe; local Python .venv/Scripts/python.exe):

```powershell
uv lock --offline
python -m ruff check .
python -m ruff format --check .
python -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/sr-full-final --junitxml=.tools/sr-full-final.xml
# Final complete collection in fresh Qt test groups:
python -m pytest tests --ignore=tests/test_desktop.py -q --basetemp=.tools/sr-isolated-suite
python -m pytest tests/test_desktop.py -q --basetemp=.tools/sr-isolated-desktop
python -m pytest tests/test_processing_desktop.py::test_ai_preview_close_does_not_join_kernel_or_accept_late_result tests/test_super_resolution.py::test_shared_calls_reuse_session_and_completed_work_independent_cancellation -q
uv build --offline
# Explicit opt-in; previously prepared model only, no download:
$env:ISC_TEST_REAL_SR='1'
python -m pytest tests/test_super_resolution.py::test_real_prepared_model -q
Remove-Item Env:ISC_TEST_REAL_SR
```

Earlier single-process full suite: **554 passed, 4 skipped, 4 warnings in 85.33 s**. Two
additional focused cancellation/shared-consumer tests then passed (80.88 s). After final stale
model-preparation callback guards, the entire final collection passed in fresh process groups:
**491 passed / 4 skipped in 34.05 s**, plus **65 desktop tests passed / 4 existing warnings in
55.05 s**: **556 passed, 4 skipped overall**. A single-process repeat stalled in the existing
MainWindow._render_set Qt card construction (55-second diagnostic stack); only that identified
verification process was stopped, with no production workaround. The complete desktop module
passed in isolation. This intermittent host/Qt test-order limitation remains explicit.
Skipped: directory-symlink privilege, two opt-in removal tests, one opt-in SR test. Existing
warnings: Qt drag-event constructor deprecations. First restricted full run was 551 passed /
3 OS-permission failures; the three localhost/hardlink checks passed with required OS access,
then the complete full run passed. An intermediate permission-enabled run ended without a
complete report and is not counted as evidence. Final results above are the completed runs.

Ruff lint/format passed. All **11** current authored examples passed structural/semantic
validation; existing example tests verify embedded template parity and round trips. Scoped
AI inheritance/slot false/omission, unavailable dependencies/model, preparation integrity,
atomic failure/cancellation cleanup, caches/session/revision changes, tiled edges, orientation,
alpha, working resolution, output geometry and review-with-zero-inference are covered.
Confirmed export uses one upstream operation, retaining originals and existing safety checks.
Additional fake-kernel close test verifies responsive rejection and ignored late results;
concurrent consumers reuse completed work without one cancelled waiter cancelling another.

Source and wheel builds passed. Archive inspection confirms SPDX MIT metadata, LICENSE,
THIRD_PARTY_NOTICES.md, all five new full upstream licences and existing InSPyReNet notices;
no weights, private images, .tools caches/environments. Fresh installed wheel [desktop,imaging,
super-resolution] imports Qt/Pillow/ORT, performs real 17×19→68×76 inference with alpha and
source immutability, saves/reopens projects; neither torch nor rembg installed. Initial offline
installation lacked cached transitive packages; normal dependency retrieval completed it.
A parallel evaluation initially caused a memory refusal; isolated real-wheel retry passed.
An imaging-only installed wheel (no NumPy/ORT/Qt/torch/rembg) also passed normal fit resizing,
AI-unavailable/no-fallback behavior and AI-enabled settings save/reopen with originals unchanged.
The separately opted-in prepared real SR pytest passed in 0.98 s. Its initial restricted-profile
attempt correctly reported that no model existed in the temporary application profile; the
real-storage run is the reported inference evidence.

## Remaining limits

Verified local installation only; hosted artifact delivery unresolved. CPU inference can be
slow/heavy; finite tile context is approximate and tiny-input reflection/alpha differ from
upstream's optional alpha-inference path. Cancellation cannot interrupt an ONNX kernel.
Memory estimates are conservative preflight rather than guarantees, including for cached
requests. No GPU backend, runtime converter, fallback enhancement or model redistribution.
ISC-owned code is MIT; third-party/model/user-image terms remain independent. Future packaged
release redistribution is not declared complete by this licence addition.
