# Stage 3 architecture refinements: current verification and walkthrough

Verified **2026-12-02**, Windows x64, CPython 3.13.18, PySide6-Essentials/Qt 6.12.1,
Pillow 12.3.0, using the existing local `.venv`. Stage 3 is **implemented / pending
owner inspection**. Stage 4 is **not started**; the limited early example delivery
does not complete Stage 7.

## Current contracts

- Project JSON uses **schema_version 2 only**. All five committed projects/fixtures
  are updated; settings/templates (including snapshots) retain schema version 1.
- Required `display_name` is independent of stable set ID and template fields.
  New sets use the first unused `Set N`; user labels may duplicate. Rename changes
  neither filenames/folders, assignments nor IDs.
- Entries contain `snapshot` plus optional `provenance`, whose optional `source` and
  `originating_version` strings are informational. Only snapshot ID/version control
  references. Provenance can be absent, empty, nonnumeric or version-mismatched;
  game-convention verification metadata stays separate.
- Removed outer ID/version/source fields, redundant model/checks and generic template
  filenames have no compatibility aliases. Old project formats are rejected; there
  are no migrations. The EE template uses `portrait_stem` and template version 2.0.0.
- Project/set settings start collapsed; compact navigation shows display names, IDs
  appear under **View → Set details**, and slot Browse/Clear use accessible icon buttons.
  Image inspection/metadata and the established operational safeguards are unchanged.

## Actual native GUI captures

These are screenshots of actual running ISC windows, not mockups or offscreen test
renders. The real BGII EE and SillyTavern example snapshots were opened as personal
trial copies under ignored `.tools/`. Plain geometric placeholder BMP/PNG images
were generated locally and assigned using existing services before launch. The
committed examples remain empty of assets/assignments; no third-party art is bundled.

Collapsed BGII EE previews, with size/format/byte/representative/transparency metadata:

![Actual BGII EE preview layout](stage3-refined-bg2ee.jpg)

Native **Rename** changed `Lyra EE portraits` to `Lyra portrait review`. The displayed
destinations remained `Lyra/LYRAL.bmp`, `Lyra/LYRAM.bmp`, `Lyra/LYRAS.bmp`. Ctrl+S saved
the trial; a before/after JSON comparison verified **only `display_name` changed**:
IDs, template fields, assignments, references and metadata stayed byte-equivalent
as parsed data. Expanded settings still show the independent LYRA portrait stem:

![Actual settings after independent rename](stage3-refined-settings.jpg)

The on-demand Details action shows the snapshot version 2.0.0 alongside informational
originating version 1.0.0. It neither rejects the mismatch nor reapplies an external file:

![Actual on-demand diagnostic details](stage3-refined-details.jpg)

The SillyTavern trial shows repeated joy slots and unchanged alpha/representative
metadata. Unassigned optional expressions remain empty and keep unresolved extensions:

![Actual SillyTavern expression previews](stage3-refined-sillytavern.jpg)

Native evidence here covers real startup, layout, Rename, Save and Details. Generated
assignment/Browse/drop, invalid folder drafts across navigation, failed Close/New/Open
saves, missing-source behaviour and stale-worker delivery are covered by real Qt tests.
There was no target-game/SillyTavern import or export, no classifier/browser compatibility
test, and no new codec/packaging compatibility claim.

## Short owner walkthrough

1. From the repository root, run:

   ```powershell
   .\.venv\Scripts\isc.exe examples/bg2-enhanced/lyra_portraits.json
   ```

   Use **File → Save As** to an ignored `projects/` folder or outside the checkout.
   This keeps the committed empty example unchanged. The grid appears first, with
   project/set settings collapsed and the display name in the navigator.
2. Select the set and choose **Rename** (or double-click it). Enter `Portrait review`.
   The navigator changes; `LYRA` destination stems and assignments do not. Open
   **Set settings** to edit the separate **Portrait stem** (`portrait_stem`) field;
   changing that field updates output stems without changing the display name.
3. Use a slot's folder icon (**Browse**) to assign your own prepared image. Check
   actual dimensions, bytes, format, representative and transparency as before. The
   Clear icon confirms removal of the assignment and retains the original file.
   Source suffixes are preserved; an assigned PNG is not converted into a BMP.
4. Choose **View → Set details** when you need stable IDs, snapshot version and
   informational provenance. Save/reopen to verify the independent display name.
5. Open `examples/sillytavern-1.19/elara_expressions.json` as another personal copy.
   Expand **Set settings**, increase Joy from 2 to 3, and assign an image to a new slot.
   Existing assignments stay in place. Rename changes the display label; the template
   Character name field controls the inherited expression folder. An invalid custom
   folder remains a pending draft across navigation and blocks saving until corrected.

The [example guides](../../examples/README.md) list all descriptive template filenames,
documentary sources and target-workflow limits. New sets get independent `Set N`
names; identical user labels are accepted without silently changing filenames.

## Automated verification

Commands run with `ISC_REQUIRE_RUNTIME_TESTS=1` and `QT_QPA_PLATFORM=offscreen` for tests:

| Check | Command / evidence | Result |
| --- | --- | --- |
| Focused core/contracts/examples/GUI | `.venv/Scripts/python.exe -m pytest -q tests/test_core.py tests/test_contracts.py tests/test_examples.py tests/test_desktop.py --basetemp=.tools/test-refine-focused` | **144 passed** |
| Full suite | `.venv/Scripts/python.exe -m pytest -q --basetemp=.tools/test-refine-full --junitxml=.tools/refine-full.xml` | **266 passed, 1 skipped**, three existing Qt drag-event constructor deprecation warnings |
| Ruff lint | `.venv/Scripts/ruff.exe check .` | Passed |
| Ruff formatting | `.venv/Scripts/ruff.exe format --check .` | Passed |
| Fixture checks | All application/template TOML and project JSON under `examples/`; packaged schema validation, semantic checks, and authored-template/snapshot equality | All 11 documents passed; empty artwork remains readiness only |
| Build/resources | `.tools/uv.exe build --offline --cache-dir .tools/uv-cache`; inspect wheel/source archives | Passed; wheel contains the project-v2 schema, and environments/cache/personal editor settings are excluded |
| Diff whitespace | `git diff --check` | Passed |

The skip is actual symlink creation without the Windows privilege; independent
reparse/no-outside-write coverage remains. No GUI/required codec tests skipped.
New cases cover first-unused names, duplicate labels, independent rename/destination
stability, required display names, current-only round trips, rejected outer fields,
optional/nonmatching provenance, snapshot identity, collapsed controls and accessible
icon actions. Existing folder/save, identity, missing-source and stale-worker tests pass.

Drafts remain memory-only; there is no Undo, recovery/search, virtualised grid, download,
export, conversion or target-application integration. Current projects deliberately
require schema 2. Existing personal files/editor settings are preserved and are not
silently rewritten or upgraded by the application.
