# Revised Stage 3 — verification and manual walkthrough

For current serialized field names, use [configuration](../configuration.md#final-naming-map);
the scoped naming refinement replaces prior contract declarations in historical evidence.

Historical checkpoint. Current project schema/layout and screenshots are documented in
[Stage 3 refinements](stage3-refinements.md); use current example guides for instructions.

## Runtime and scope

Local verification: 2026-12-02, Windows x64, CPython 3.13.18, uv 0.13.12,
PySide6-Essentials/Qt 6.12.1, Pillow 12.3.0. All images were generated locally with
Pillow from plain colours/geometric shapes. No game artwork or image downloads were used.

The first desktop workflow and applicable checks pass; Stage 3 is implemented/pending
architecture review. A transient 360 Total Security Process Protection prompt initially
blocked native input. The user cleared it, and verification resumed. The agent did not
operate that security dialog, disable protection or accept a security exception.

## Launch

```text
uv sync --locked --extra desktop --extra imaging
uv run isc
```

On this Windows checkout, the equivalent activated-environment command is `isc`;
without terminal activation, use `.\.venv\Scripts\isc.exe` from PowerShell. VS Code's
**ISC desktop** launch configuration runs the `isc` module with the selected interpreter
when pressing F5. Existing personal `.vscode/settings.json` is preserved, uncommitted,
and excluded from source archives. Only the portable launch configuration is shared.

An optional project filename can be supplied: `uv run isc projects/my-project.json`.
Core-only tools remain `isc-validate` and `isc-preview`; the latter intentionally does
not inspect images and still leaves fixture extensions unresolved.

## Actual running desktop

The historical checkpoint used the initial layout with generated PNG/JPEG/WebP
previews and a `{name}` output pattern. Its superseded layout capture has been removed;
[current native GUI screenshots](stage3-refinements.md) show the refined layout and
independent display names. The remaining account below records the earlier checks.

The native window was launched through both the development harness and the real
`isc` entry point. Empty-state launch was also exercised. The first visual check found
an inherited dark-palette contrast problem, corrected with an explicit light palette.
An accessible field edit exposed missing model notification, corrected and covered
by real-Qt workflow tests. Native repeat-count interaction exposed fragile synchronous
form rebuilding; count changes now retain the active form controls and rebuild only
the slot grid. Warnings are modal without blocking the setter callback. Both fixes
were rechecked in the actual native app and automated tests.

Native checks after the prompt was cleared: edited `alpha` to `native-alpha` and
observed every destination update; increased expressions from 2 to 3 with assignments
retained; attempted 1 and observed the `expression/2` warning with count restored to 3.
Saved using Ctrl+S and read the actual JSON to verify persisted fields/assignments.
Moved only the generated PNG outside ISC, observed its retained Missing source state,
switched to the second set and saved its `native-beta` name, then closed the native
window (exit 0) and reopened using `isc <project>`. Both names, the missing assignment
and retained 128×128 metadata survived. The Windows-native image chooser was opened
and cancelled; controlled Qt tests supply actual selection paths to exercise assignment.

## Manual acceptance walkthrough

Use a new empty directory and generated samples; move only these disposable test
images during the missing-source check. No instruction here authorises deleting
original user artwork.

1. Generate sample images: `uv run isc-sample-images imports/demo-images`. Use an
   empty folder; the generator refuses existing sample filenames.
2. Launch ISC. The empty state offers Create/Open; the banner states export is unavailable.
3. Choose **Create project**, pick `project.json` in your chosen project directory.
   The initial empty project is saved and its directory becomes the relative-path base.
4. Choose **Load template** and select `examples/synthetic_pack.toml`. This is a synthetic,
   unverified pack with required portrait, optional badge and repeated expressions.
5. Add two sets using that template. Switch between them in the left navigator.
6. Enter names such as `alpha` and `beta`; choose mood/rank. Under Project settings,
   optionally change the default subfolder pattern to `{name}` and choose an output root.
   Try inherit/shared-root/custom policies on individual sets.
7. Browse the first portrait slot to `sample.png`. Drop a single local JPEG onto
   expression 1 and assign the WebP to expression 2. Wait for previews, actual format,
   dimensions and suffixes. No export file is created.
8. Replace an occupied assignment and confirm. Clear an occupied assignment and
   confirm, then assign it again. Original files remain untouched. Cancelling either
   prompt keeps the assignment. Drop several files together and confirm they are
   rejected with an explanation and no ambiguous assignment.
9. Change the name and observe destination previews update. Increase the expression
   count to 3; existing slot identities/images remain. Try reducing it to 1 while
   expression 2 is occupied. Read the affected-slot explanation and unchanged count.
10. Save, close, reopen the JSON. Verify sets, snapshots, names and assignments persist.
    Missing/empty required artwork is readiness feedback and does not block saving.
11. Outside ISC, move a referenced generated test image to another filename. Reopen
    or use Refresh sources. Its assignment shows **Missing source**, retaining original
    name, path and known metadata; no provenance URL is downloaded.
12. Switch to the other set, edit its name/assign a remaining sample, then save/reopen.
    Missing sources in the first set do not prevent continued work.

The focused Qt tests execute this workflow through real widget events and service
callbacks, using supplied file-dialog paths rather than interacting with Windows-native
file pickers. They include create/open, two sets, dynamic forms/counts, Browse clicks,
synthetic Qt local drops, confirmation/cancellation, save/reopen, moved-source state,
continued editing and stale worker delivery. This is not a claim about actual Explorer,
browser, Q-Dir or FastStone drag payloads; Stage 5 verifies those applications.

## Checks and results

| Check | Evidence | Result |
| --- | --- | --- |
| Full tests | `.venv/Scripts/python.exe -m pytest -q`, `ISC_REQUIRE_RUNTIME_TESTS=1`, offscreen Qt, local XML report | 222 passed, 1 skipped; three Qt test-event constructor deprecation warnings |
| Windows exclusive publication follow-up | `pytest -q tests/test_assets.py` after switching to no-overwrite Windows rename | 9 passed, 1 skipped; no special hard-link privilege required |
| Codec/representative matrix | `pytest -q tests/test_imaging.py` | 24 passed, no codec skips |
| Qt workflow tests | `pytest -q tests/test_desktop.py` | 10 cases included in full suite; no Qt dependency skips |
| Core-only installed wheel | Fresh `.tools/stage3-core-check` with pytest and built wheel; asserted no Pillow/PySide6 installed, then ran core/storage tests | 188 passed, 1 skipped; package import/load succeeded |
| Runtime installed wheel | Fresh `.tools/stage3-runtime-check`, wheel with desktop/imaging extras | Qt/Pillow import and `isc --help` passed; installed GUI create/template/set/local-preview/save smoke passed |
| Build and archive contents | `uv build --offline`; inspect source/wheel member lists | Passed; runtime modules/schemas included, environments/cache/personal editor settings excluded |
| Ruff, fixtures and lexical demonstration | See README commands | Final checks recorded in stage register |

The one skipped test attempts actual directory-symlink creation, unavailable under
this Windows account. The separate reparse-attribute rejection and no-outside-write
tests pass; real symlink rejection remains in the Linux CI suite. No Windows junction
compatibility claim is made from the simulated attribute test alone.

Dependency setup initially required approved network access. Removing unused full
PySide6 add-ons left shared installation files needing a reinstall of Essentials;
the subsequent clean wheel environment verifies the intended dependency set independently.
The first offline runtime-wheel resolution lacked cached metadata and was rerun online
successfully. No packaged standalone release has been built or verified.

## Architecture-review correction: pending custom folders

Verified on 2026-12-02 in the Windows/Qt/Python environment listed above, using
offscreen real Qt widgets and temporary project files. This is a focused Stage 3
correction; Stage 3 remains **implemented / pending architecture review**, and
Stages 4–8 remain **not started**. The owner is reviewing the native GUI separately;
no new manual/native GUI verification is claimed for this correction.

Previously, `../outside` could be rejected by the edit operation but Save continued
with the older model value and cleared the dirty flag. Selecting Custom with an empty
path and navigating to another set also discarded the pending selection. The desktop
now retains raw mode/path drafts by stable set ID, restores them on navigation and
shows set-specific inline path feedback. Save and Save As validate all drafts before
writing, retain input/dirty state on failure, and report each affected set and problem.
Choosing Save during Close, New or Open propagates this failure and retains the current
project. Corrected drafts save/reopen with their intended policies. Existing incomplete
naming/slots and missing sources remain saveable. No persisted schema changes or
general editing framework were introduced.

| Check | Command / evidence | Result |
| --- | --- | --- |
| Focused Qt workflows | `python -m pytest -q tests/test_desktop.py --basetemp=.tools/test-folder-drafts-qt2` | 21 passed; includes 11 new regression cases |
| Full suite | `python -m pytest -q --basetemp=.tools/test-folder-drafts-full --junitxml=.tools/folder-drafts-results.xml` | 233 passed, 1 skipped; three existing Qt test-event deprecation warnings |
| Ruff lint | `.venv/Scripts/ruff.exe check .` | Passed |
| Ruff formatting | `.venv/Scripts/ruff.exe format --check .` | Passed; 45 files already formatted |
| Diff whitespace | `git diff --check` | Passed |

Test commands used `.venv/Scripts/python.exe` with `ISC_REQUIRE_RUNTIME_TESTS=1`
and `QT_QPA_PLATFORM=offscreen`. The skip remains the Windows directory-symlink
privilege test described above; no Qt tests were skipped. New regression coverage
checks byte-for-byte preservation of the saved project and existing Save As target,
absence of a new target after rejection, pending empty/invalid input across set
navigation, successful correction/Save/Save As/reopen, failed Save during all three
Close/New/Open flows, and explicit Discard resetting drafts for a new document.

The owner's earlier rename to `examples/example_project_01.json` is preserved.
Tests, current development commands, CI and example links now use that name rather
than its former filename. Historical results retain their checkpoint meaning; paths
in current instructions have been corrected. No artwork or later-stage runtime features were added.

Drafts remain in memory until a document is replaced or explicitly discarded; they
are not crash recovery or Undo. Destination previews continue to use accepted model
values while a folder draft is invalid, with the separate folder feedback identifying
the pending problem. Deferred features and codec/application support claims are unchanged.

## Actual decoder evidence

| Format | Inputs/operations verified in this environment |
| --- | --- |
| PNG | Static RGB/RGBA, nonopaque/opaque alpha, palette transparency, misleading/missing suffix; APNG separate default image skipped for first displayed frame |
| JPEG | Static image, `.jfif` alias, EXIF orientation applied to dimensions and preview |
| WebP | Static and two-frame generated animation, first representative only |
| GIF | Static and two-frame generated animation, first displayed frame only |
| BMP | Generated static RGB image |
| TIFF | Static and two-page generated file, first page only |
| TGA | Generated static RGB image |
| ICO | Generated static icon and 16/32/64 resolution icon, largest resolution previewed |
| AVIF | Generated static RGB image |

Tests read original bytes before/after inspection to verify no rewriting, and release
handles promptly. Frame/page counts and other available headers do not establish that
every frame/page/resolution was decoded or validated. Codec availability in a future
packaged build is not inferred from these development results. SVG, HEIC/HEIF and DDS
remain deferred/unsupported even if Pillow can identify some of them.

## Remaining limits

Undo, bulk assignment, richer filters, missing-file locate/search, persistent thumbnail
cache and large-set virtualisation remain Stage 4 refinements. This grid was tested
with small synthetic collections, not game-scale assets. There are no downloads,
browser payload handling, verified external-app compatibility, export writes, original
conversion, source cleanup, finalisation, sheet assembly or game integration. Inactive
format preferences stay inactive.

Save As cannot move a project with managed asset records to another directory; it
fails before writing. Storage checks reject configured links/reparse points but are
not a hostile concurrent-filesystem sandbox. Source refresh uses stat fingerprints;
same-stat content changes and network-share responsiveness need later verification.
Closing waits for active decodes. There is no crash/power-loss durability or portable
standalone-package claim.
