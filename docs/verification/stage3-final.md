# Final Stage 3 refinements and inspection

Historical checkpoint: the [current independent-placeholder contract and verification](independent-identifiers.md)
supersede any exclusive-placeholder, numeric project-format or constraint-preview instructions below.
The recorded checks still describe their original checkpoint.


Historical checkpoint: its strict template-version gate is superseded by the
[content-based template correction](template-annotations.md). Other results below describe
this checkpoint without claiming support for superseded property representations.

Verified 2026-12-03 on Windows x64, CPython 3.13.18, PySide6-Essentials/Qt 6.12.1
and Pillow 12.3.0 in the repository `.venv`. Stage 3 remains **implemented / pending
owner inspection**; Stage 4 is **not started**. This is not owner acceptance.

## Current contracts and behaviour

- Project schema **4**, template schema **3**, application TOML schema **2**. All
  current examples/contracts are replaced in place; no aliases, migrations or old readers.
- Optional metadata/container, including arbitrary optional verification text, preserves
  omission. Descriptive content does not determine validity/readiness; types still validate.
- Manual image types define a labelled constrained text/integer `type_variable`. Values
  live in per-set `manual_values` records addressed by type/index, independently of images.
  Text preserves leading zeros; integers represent numbers. Missing/invalid values save,
  unresolve destinations and show actionable slot feedback. No generated manual defaults.
- Count reduction protects assigned images and entered identifiers. Increasing counts
  preserves identities/data. Declaration order, then internal index, determines previews.
- New projects default to `{set_name}` folders; names are validated as one Windows-safe
  component. Explicit custom/root/set_id policies retain their behaviour. Filename meaning
  and assignments remain independent of display names.
- Descriptions start hidden, with each image card's information button alongside Browse
  and Clear. Panels contain labelled naming-field help and applicable manual-variable help,
  wrapped/selectable/copyable. There are no description buttons or panels in Set settings.
  Validation feedback remains adjacent to its input and in the overall summary.
- QSettings remembers independent project/template directories on accepted selections,
  with graceful fallback and current-file Save As suggestion. Tests use temporary INI stores.
- New/Save As offer Overwrite/Rename/Cancel once; Rename retains the attempted filename.
  Ordinary Save has no repeated prompt. Failed publication/cancellation preserves files,
  active document and edits; folder drafts/failed-save and managed-relocation safeguards remain.

See [configuration](../configuration.md#final-stage-3-identifier-and-description-contract)
for exact required/optional properties and placeholder scope. The Wesnoth template/sample
now explicitly supplies frame values 1/2/3 and demonstrates descriptions/set-name folders.
Other names require WML changes; this adds no game integration claim. The owner's
experimental three-character limit was restored to the researched default as instructed.

## Checks actually run

Commands below use the existing local executables because uv is not assumed on PATH.
Tests set `ISC_REQUIRE_RUNTIME_TESTS=1` and `QT_QPA_PLATFORM=offscreen`.

| Check | Command / evidence | Result |
| --- | --- | --- |
| Description controls | `.venv/Scripts/python.exe -m pytest -q tests/test_desktop.py -k "description or manual_controls" --basetemp=.tools/description-placement2` | **2 passed**, 45 deselected |
| Full suite | `.venv/Scripts/python.exe -m pytest -q --basetemp=.tools/description-full --junitxml=.tools/description-full.xml` | **304 passed, 1 skipped**, 3 existing Qt drag-event constructor deprecation warnings |
| Ruff | `.venv/Scripts/ruff.exe check .`; `.venv/Scripts/ruff.exe format --check .` | Passed |
| All current examples | Six TOMLs/five JSONs: packaged structural schemas, template/project semantics, project round trips, authored/embedded equality | **11 passed** |
| Build | `.tools/uv.exe build --offline --cache-dir .tools/uv-cache` | Wheel and source distribution built |
| Whitespace | `git diff --check` | Passed |

The skip is the existing Windows directory-symlink privilege case; separate reparse and
no-outside-write coverage remains. No required codec or Qt test was skipped. No dependency
changes were needed; uv.lock is unchanged. Builds use the existing cache and may report
hardlink fallback warnings. No new clean-machine/package-runtime verification is claimed.

Coverage includes optional metadata/arbitrary verification text, automatic regression,
manual text/integer values, significant zeros, wrong/missing values, separate assignments,
protected counts, round trips, destination collisions, declaration order, scoped references,
field constraints, copyable descriptions/toggles, independent persistent directories and
cancellation, real confirmation choices, failed publication, current work retention, ordinary
Save, folder drafts, missing sources and stale workers. Later-stage runtime work is unchanged.

## Actual Qt screenshots and owner walkthrough

These current screenshots are captured from the real Qt widgets rendered **offscreen**,
with Segoe UI explicitly loaded for legible screenshots. They are not native desktop
captures. Earlier native inspection successfully opened the Wesnoth project and verified
manual `007` preview naming. The owner stopped computer use before the native walkthrough
completed; native control was not resumed for this update. No target-game, external drop,
codec or new native-recovery compatibility result is implied by these captures/tests.

Start with:

```powershell
.\.venv\Scripts\isc.exe examples/wesnoth-1.18/spearman_artwork.json
```

1. Save a personal copy outside `examples/`. Slots appear Base, Ranged 1–3, Portrait.
   Each has its Browse/Clear actions and an information button when help exists. Help
   starts hidden; there are no help controls in Set settings.

   ![Current image cards, with descriptions collapsed](stage3-final-manual.png)

2. Click the information button beside Browse/Clear. Read/select/copy the labelled
   filename-stem help and frame-identifier help; click again to hide. This never edits
   project data or dirty state. Edit a frame identifier to `007` to see preserved zeros;
   that different filename needs matching WML edits. Try invalid text, observe unresolved
   naming and slot-specific feedback, then correct it to the sample's 1/2/3 sequence.
   Invalid/empty identifiers can save, while entered values protect count reductions.

   ![Expanded description from the image-header information button](stage3-final-description.png)

3. Expand Set settings to edit fields/counts, with adjacent validation. Rename the set
   to see its inherited `{set_name}` staging folder change; explicit custom folders and
   `{set_id}` patterns retain their explicit meaning. Names containing separators produce
   an unresolved folder, not silent nesting/sanitization. Assign your own images to inspect
   dimensions/transparency; export/conversion remain unavailable.

4. New or Save As to an existing disposable test filename offers the three choices below.
   Rename returns to filename selection with the attempted name; Cancel keeps current work.
   Ordinary Save updates the current file directly. Open/create/template accepted selections
   remember their independent directories across restarts. Fault-injection Qt tests, rather
   than native desktop automation, establish publication-failure preservation for this change.

   ![Actual Qt existing-file confirmation choices](stage3-final-overwrite.png)

BGII original/Enhanced and SillyTavern examples also pass structural/semantic/snapshot
checks and the existing GUI exercise tests. The broader native walkthrough remains for
owner inspection; this record does not claim a completed native acceptance session.
