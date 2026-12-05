# Export reliability and review usability — 2026-12-06

DEC-051 focused delivery, based on main `0a831968`. Implemented / pending owner review.
No stage renumbering, new processing feature, persistence schema or dependency changes.
Current behavior: [export contract](../export.md).

## Automated evidence

Windows 11 x64, repository CPython 3.13.18, PySide6/Pillow from the existing locked environment.
Generated images only; no artwork/model downloads. Run the full collection in two fresh process
groups, retaining the previously documented Qt host test-order isolation:

```powershell
$env:PYTHONUTF8='1'
$env:QT_QPA_PLATFORM='offscreen'
.venv/Scripts/python.exe -m pytest tests/test_desktop.py tests/test_incremental_inspection.py -q --basetemp=.tools/export-fixes-full-desktop --junitxml=.tools/export-fixes-full-desktop.xml
.venv/Scripts/python.exe -m pytest tests --ignore=tests/test_desktop.py --ignore=tests/test_incremental_inspection.py -q --basetemp=.tools/export-fixes-final-core --junitxml=.tools/export-fixes-final-core.xml
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check .
git diff --check
```

Desktop/inspection group: **70 passed**, 4 existing Qt drag-constructor warnings, **86.89 s**.
Final remainder: **572 passed, 4 skipped, 51.74 s**. Total **642 passed, 4 expected skips**,
all 646 collected cases accounted for. Skips: unavailable directory-symlink privilege, two
opt-in real-removal cases and one opt-in real CPU super-resolution case. Reparse rejection and
real hardlink protection run separately. New AI/removal reporting cases use mocked inference;
existing real-model evidence is historical and was not repeated for this reporting-only change.

New regressions cover active originals shared by slots/sets; missing active source paths;
orphan external metadata that remains retained without reserving output; exact reviewed
derivative replacement through execution; retained original/other-set protection; project,
managed storage and hardlink aliases; project/source/destination changes after review and
source changes during copying. Existing partial/cancel/atomic-publication/retention tests pass.

Qt regressions exercise successive horizontally scrolled row edits, repeated explicit
Skip/Replace/Copy, mixed eligibility/duplicate claims, actual controls and changed/already/excluded
feedback, synchronized copyable conflict guidance and paths. Results assert clean counts/green
status after oversized sources are corrected. Real Pillow crop/Fit/Crop/Pad tests plus mocked
AI/removal cover both manual crop orders, actual residual mismatch, predicted versus decoded
alpha, and persistent effective-resolution advisories. Review remains inference-free.

Initial new assertions assumed alpha remained known through resize; they were corrected to
retain the intended conservative review prediction until actual pixels are verified. No
operational checks were weakened. A native Qt test run printed host COM 0x8001010d but completed;
the complete offscreen run above passed. Ruff formatting caught and corrected a split diagnostic
string after the final conflict-category wording change.

All **11** current application/template/project examples pass structural/domain validation,
current-format project round trips and authored/embedded template parity. `uv lock --offline
--check` passes with unchanged dependencies. `uv build --offline` builds source and wheel.
Installed-wheel `[desktop,imaging]` smoke checks exercise schema/template parsing, Qt review and
results, unchanged byte copying, real crop/alpha encoding, corrected actual findings, source
protection, persistence and CLI help without NumPy, ONNX Runtime, rembg or torch. An initial
wheel smoke helper passed review/result constructor arguments in reverse; correcting the helper
resolved it without product changes. Source/wheel contents are inspected for current modules,
schemas/licensing, with no models, executable downloads, environments or private inputs.
The build warned about the in-checkout uv cache/hardlink fallback; installation retried transient
Windows cache renames and succeeded. Ignored build/cache files are not distribution contents.

## Actual native interface evidence

Used an isolated generated-image project and temporary preferences; the owner's existing
ISC project/window/settings were untouched. Startup via console python did not expose a usable
inspection window and logged host COM/access-violation diagnostics. Retrying the normal main
window via console-free pythonw succeeded; review and real export were then exercised normally.
No security prompt was operated. No screenshot or walkthrough deliverables produced.

The actual review showed the persistent Bulk action control. Horizontally scrolled to Action,
Skip changed 3 eligible rows and excluded 1 protected row; repeating reported 0 changed / 3
already / 1 excluded. Replace then changed only the differing existing output; Copy changed
the two compatible rows and preserved Replace. Scroll position remained at the Action column.
Selecting the blocked row showed full proposed/conflicting paths, assigned-source category,
asset identity and another set's stable slot. Automated tests verify actual clipboard copying.
The final diagnostic puts category first so bulk exclusion feedback also names the problem.

Confirmed export wrote **3 of 4 images**: 2 clean 64×64 crop outputs, 1 Fit output 64×32 with
2 genuine height/aspect advisories, and 1 protected-source omission. Results correctly showed
partial/incomplete, 3 new writes, 2 clean successes, 1 warning success, 2 warnings, 1 omitted.
Original 200×100 facts stayed neutral; verified output dimensions/PNG/alpha appeared separately.
Green clean status, amber remaining advisories and neutral omitted/source information were
visually inspected, including scrolling to the separate no-retention-errors section. The
isolated saved window was closed afterward. Actual clipboard assertions and failure/cancellation
matrices are automated evidence, not claimed native interactions.

## Material limits

No new real CPU/Vulkan/removal inference benchmark or target-game verification was performed.
No claim of universal format/application compatibility. Symlink privilege remains unavailable
in one ordinary test; existing reparse tests cover supported simulation. Ordinary local-file
state changes are guarded, but there is no filesystem-wide transaction against adversarial
namespace races, power failure or untested network/cloud filesystem semantics. Results describe
verified encoded image properties, not visual/AI quality. Owner acceptance remains pending.
