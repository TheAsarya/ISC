# Image cards, optional slots and export results — 2026-12-05

DEC-044 is a focused processing/export supplement, pending owner review. Existing processing,
export safety, count-reduction and storage semantics are preserved. No schema/version changes,
new dependencies, compatibility machinery, new framework or Stage 4 completion. The tree was
clean before work; personal editor configuration/data and the owner's running project were
preserved. No artwork or models were downloaded or bundled.

## Implementation evidence

- Both workspace layouts display a small crop icon when saved slot_processing.crop is present.
  Automatic resize Crop alone does not set it. Tests edit/remove crops, rebuild from a saved/
  reopened model with no inspection/preview, and check visibility/accessibility immediately.
- Pure processing_geometry computes the existing rounded/clamped crop bounds, intermediate
  image dimensions and final canvas. Rendering and card predictions use these same values.
  Known odd-size/fractional/boundary cases are checked against actual encoded Pillow outputs,
  alongside existing fit/crop/pad/upscale, orientation, container and metadata regressions.
- Card information is neutral; remaining or unknown predicted recommendation mismatches are
  advisory. Full source/output details remain selectable/copyable. Source dimension complaints
  move to source details where planned crop/padding addresses them. Fit/aspect/insufficient-size/
  no-upscale cases retain warnings. Pad does not imply filled content. Unchanged pixels retain
  known alpha; crop/resampling/removal can make transparency unknown; opaque output stays
  opaque. Transparent unused canvas can establish alpha without inference. Prediction never
  claims model/encoder availability or performs rendering/inference/encoding.
- Card actions are recomputed from assignment/count/minimum/index origin, with action-time
  rechecks. Occupied clears and keeps the slot; only empty trailing slots above minimum can
  remove. Tests use origin 5/minimum 2, generated Badge defaults, edited identifiers and crops,
  declined/accepted confirmation, both layouts, retained records and unchanged source bytes.
  Existing atomic reviewed count reduction remains the only removal operation.
- Results match structured outcomes to reviewed entries for the denominator and count images
  once. Written/verified-identical, clean/warning successes and non-successes are distinct.
  Successful warnings count only for successful images, deduplicated within each image.
  Nonprimary archive outcomes and retention failures remain separate and explicit.
- Literal QTextEdit text plus QTextCursor formatting keeps filenames/messages safe without
  HTML interpretation. Tests verify actual green/amber/red/neutral character formats, routine
  information remaining neutral, full error/retention paths, long-report scrolling and exact
  Ctrl+A/Ctrl+C clipboard content including angle brackets/ampersands.
- Native inspection exposed metadata/status overlapping the preview. Coalesced card height-for-
  width updates and grid minimum-size propagation now reserve real space for wrapped metadata/
  expanded details. Qt tests check nonoverlapping geometries in both modes, without image work.
  This is a layout correction, not a processing refresh or new display framework.

## Commands and outcomes

Windows 11 build 26200, Python 3.13.18, PySide6 6.12.1, repository .venv and .tools/uv.exe.
Activated-environment equivalents of the final checks:

```powershell
$env:PYTHONUTF8='1'
$env:QT_QPA_PLATFORM='offscreen'
$env:ISC_REQUIRE_RUNTIME_TESTS='1'
python -m pytest tests/test_card_results.py tests/test_gui_layout.py -q --basetemp=.tools/card-layout-final
python -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/card-full-delivery --junitxml=.tools/card-full-delivery.xml
python -m ruff check .
python -m ruff format --check .
uv build --offline
```

Final targeted Qt run: **19 passed in 22.07 s**. An earlier processing/refinement/layout run
passed 52 cases after the shared geometry extraction. Subsequent new tests and updated source-
only assertions exposed normal-open versus display-only inspection distinctions, asynchronous
layout visibility, the real card-height issue and unchanged-alpha/transparent-padding cases;
corrected before delivery. The passing full suite before the last grid-size/report-wording
safeguards was **531 passed, 3 skipped, 4 warnings in 68.30 s**. The final delivery suite
also passed **531 tests, 3 skips, 4 warnings in 68.66 s**. Expected skips concern one unavailable directory-symlink privilege and
two deliberate real-model opt-ins. Existing warnings are Qt drag-event constructor deprecations.

Ruff/formatting and all 11 current example structures/semantics/template parity/project round
trips passed. No lock update was required. Offline source/wheel builds passed; uv warned about
the in-tree cache and fell back from hardlinks to copies. Distribution inspection excludes
local tools, environments, personal projects, imports and exports. Ordinary tests are independent
of network/model downloads; controlled local transport/filesystem safety regressions remain.

## Actual running-interface inspection

Used a separate ISC process, disposable project, isolated INI preferences and a locally generated
400 × 200 geometric PNG. The owner's existing app/project was not operated. Checked the manual
crop badge and source/output text in Grouped and Compact, including the neutral planned crop/
Fit information and amber remaining height/aspect/no-upscale advice. Switched layouts through
the real combo, removed the untouched empty optional Badge card and observed immediate reflow.
Cleared the occupied Portrait through its existing Yes/No confirmation: the card remained at
minimum, its empty action disabled and its crop badge disappeared. No source was deleted.
Edited-data cancellation/confirmation and non-1 origins were additionally exercised by Qt tests.

Opened the real ExportResultsDialog with a controlled mixed-outcome fixture (not a new live
filesystem export): 3 of 7 images successful, two writes, one identical, one warning success,
plus skipped/omitted/failed/cancelled and auxiliary archive/retention failures. Visually checked
green clean status, amber advisory/status, red image/archive/retention failures, neutral routine
processing and retained full paths. Selected all 2,807 report characters and issued Ctrl+C;
exact clipboard equality is independently tested in Qt. Scrolled to the bottom to inspect
failures/retention while Close/folder controls stayed accessible. A Ctrl+End attempt did not
move the view; native wheel scrolling did. No screenshot or walkthrough deliverables created.

360 Total Security interrupted native inspection during one restart. The assistant paused UI
interaction; the owner cleared it, then fresh state was captured and inspection resumed.
Only verified disposable inspection processes were closed; no security dialog was automated.

## Remaining limits

Owner acceptance remains pending. Transparency predictions intentionally remain conservative
when content-changing operations can remove alpha; geometry prediction is not codec/model/
full-image output validation. No new real inference quality or game-compatibility claim is made.
Native viewing used the current Windows desktop configuration; unusual themes/fonts and mixed-
DPI transitions remain owner/release inspection items. Exact-pixel behavior and export/source/
retention safeguards are supported by the existing and new tests, not by the synthetic viewer
fixture alone. Broader scale/compatibility/stage work remains unchanged.


## DEC-045 crop-outline clarification — 2026-12-05

Owner requested the actual saved crop box on the main preview, optionally toggled by the crop
icon, and shown by default when set. CardPreview now paints a passive high-contrast outline on
its centered thumbnail using device-independent pixmap dimensions. The crop badge is a checkable
button with Show/Hide tooltip/accessibility text. New/reopened/changed crops default on;
same-crop refresh and Grouped/Compact reflow preserve an explicit hide. No handles/drag editing,
model mutation, dirty state, schema/preference addition or expensive image work.

New Qt cases exercise default visibility, hide/show, crop removal/re-addition, unchanged model/
dirty flag/thumbnail pixels, layout/width changes, missing previews and portrait/landscape/square
high-DPI mapping. Expensive entry points are trapped. Native inspection in the disposable
synthetic project confirmed the default outline aligned to its actual thumbnail and disappeared
when the icon was clicked. No screenshots/walkthrough deliverables were created. One initial
test incorrectly required identical pixmap allocation IDs across an existing feedback refresh;
corrected to check unchanged pixels plus unchanged allocation on the toggle itself.

The first full run stalled constructing an existing export-review dialog. Its stack was
captured; only that test run and the disposable inspection process were stopped, then tests
were rerun in isolation. No unrelated export code was changed. The isolated delivery run passed **535 tests, 3 expected
skips and 4 existing Qt warnings in 106.63 s**:

```powershell
$env:QT_QPA_PLATFORM='offscreen'
$env:ISC_REQUIRE_RUNTIME_TESTS='1'
python -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/crop-overlay-delivery --junitxml=.tools/crop-overlay-delivery.xml
```

Ruff/formatting, all 11 example validations and offline source/wheel builds passed. No dependency
or schema changes. The main preview is a noninteractive normalized visual guide; exact output
pixels still use the established processing pipeline. Pending owner review.
