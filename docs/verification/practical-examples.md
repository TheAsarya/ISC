# Early practical examples: verification

For current serialized field names, use [configuration](../configuration.md#final-naming-map);
the scoped naming refinement replaces prior contract declarations in historical evidence.

Historical checkpoint. Current project schema/layout and screenshots are documented in
[Stage 3 refinements](stage3-refinements.md); use current example guides for instructions.

## Scope and evidence levels

Local checks on **2026-12-02**, Windows x64, CPython 3.13.18, PySide6-Essentials/Qt
6.12.1 and Pillow 12.3.0, using the existing repository `.venv`. No dependencies,
schemas or runtime implementation changed. Both BGII editions were added as separate
examples following the scope clarification. The renamed synthetic JSON and personal
editor configuration are preserved.

This is the limited early delivery of template authoring from Stage 7. Stage 3 remains
**implemented / pending owner GUI review**. Stage 4 is **not started**. Stage 7 is
**not complete**: Dwarf Fortress scale work, larger collections, broader workflows and
end-to-end application compatibility remain there. No game artwork was downloaded or
bundled. All sample projects have empty asset/assignment lists and complete snapshots.

Primary-source guides record URLs, access date, targeted edition/version, exactly
what each source establishes, author-selected completion/defaults and unenforced
rules. The templates retain `illustrative-unverified` with documentary notes. This
intentionally distinguishes researched preparation recipes from game-tested packs.

## Data and automated Qt checks

Commands were run from the repository root in PowerShell:

```powershell
$env:ISC_REQUIRE_RUNTIME_TESTS = '1'
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m pytest -q tests/test_examples.py tests/test_desktop.py --basetemp=.tools/test-practical-release-qt
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.tools/test-practical-release --junitxml=.tools/practical-examples-release.xml
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
git diff --check
```

| Check | Actual result |
| --- | --- |
| New practical data + existing Qt tests | **41 passed**, three existing Qt test-event deprecation warnings |
| Full suite | **253 passed, 1 skipped**, same three warnings |
| Ruff lint / formatting | Passed; 50 files already formatted |
| Diff whitespace | Passed |
| Four template/project pairs | Schema and semantic checks passed; each parsed TOML equals its embedded JSON snapshot |

The single skip remains actual directory-symlink creation without the Windows
privilege; no GUI or required codec tests were skipped. Empty required artwork yields
readiness issues (original BGII: 2; EE: 1; Wesnoth: 2; ST: 0), not integrity errors.

New data tests verify edition-specific dimensions/suffixes, valid/overlong portrait
stems, the three unpadded ranged filenames, rejection of a fourth source-sequence
frame, optional portrait counts, optional ST emotions and stable joy variant IDs.
They also demonstrate that inspected PNG input remains a PNG destination in every
pack, including BMP/WebP workflows; a format requirement is not secretly enforced.

Real offscreen Qt tests open each sample, Save As/reopen a personal copy, retain the
sample unchanged, and create a fresh project by loading its authored template. Further
tests generate plain local BMP/PNG images, assign/inspect them through the current
desktop workflow, check nonempty pixmaps and actual suffixes, and check wrong-size
feedback in both BGII editions. Wesnoth also rejects opaque sprite art through the
existing representative-transparency feedback. ST allows differing sizes/opacity.
These generated test files are temporary and are not sample assignments or bundled artwork.

The new data tests run without Qt/Pillow. No target game, classifier model, WML engine,
browser decoder, ZIP import, export, conversion or resizing was invoked by these tests.

## Actual native desktop opening

All four projects were launched through `.venv/Scripts/isc.exe <project-path>` and
observed in actual native Qt windows using window capture/accessibility. The existing
Synthetic ongoing collection window was left untouched. A 360 Total Security prompt
temporarily covered native verification; the user cleared it. The agent did not
operate the security dialog or change protection settings. The final EE window was
rechecked unobstructed afterward.

| Project | Native observation |
| --- | --- |
| `examples/bg2-original/lyra_portraits.json` | LYRA stem; fixed S/L counts; two empty slots with original dimensions, suffix previews and required completion feedback |
| `examples/bg2-enhanced/lyra_portraits.json` | LYRA stem; L/M/S controls and three empty slots; required L/optional M/S status; `Lyra/LYRAL.{ext}`, M and S previews |
| `examples/wesnoth-1.18/spearman_artwork.json` | Spearman staging folder; base/portrait/three-frame controls; empty sprite/portrait grid and source-shaped paths; further slots below scroll |
| `examples/sillytavern-1.19/elara_expressions.json` | Elara inherited folder; seven optional emotion controls, Joy count 2; `Elara/anger-1.{ext}` and joy previews, further slots below scroll |

Long slot labels initially made the count row unnecessarily wide; the templates now
use compact labels. No UI layout/runtime change was made. The current grid still
uses scrolling and stable-ID ordering rather than full group/large-set presentation;
those refinements remain later work. Native checks here establish opening/layout of
empty examples. Generated-image assignment/validation and save/reopen are automated
Qt evidence, not a claim that those actions were manually repeated in each native window.

## Remaining target-application checks

- **BGII original:** actual import of the two BMPs, including palette/depth and filename
  acceptance. ISC cannot enforce 8/24-bit BMP encoding.
- **BGII EE:** patch-specific import/selection/scaling, accepted bit depths, actual user-data
  directory and whether smaller variants are needed for a chosen use. Manual sizes/DPI
  are a documented profile; completion defaults are author choices.
- **Wesnoth:** WML/add-on integration, playback timing, sprite alignment/team colour and
  retention of other unit art. No complete unit definition is generated.
- **SillyTavern:** character-folder/override mapping, sprite/ZIP imports, multiple-sprite
  settings, selected classifier labels, browser formats and VN layout in ST itself.

No template enforces output encoding or converts bytes. Format remains preserve,
processing inactive, and no exports/game folders are written. Follow the individual
[example guides](../../examples/README.md) for immediate launch and owner-image assignment.
