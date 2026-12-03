# Browser import and named export: inspection record

Verified 2026-12-03 on Windows x64, CPython 3.13.18, uv 0.13.12,
PySide6-Essentials 6.12.1 and Pillow 12.3.0. Stage 3 baseline `0f8b49c` is
accepted by the owner. The single-image browser subset of Stage 5 was brought
forward alongside Stage 6; delivered scope is pending owner review. Stage 4
remains whole and pending. Broader Stage 5 and Stage 7/8 acceptance is not claimed.

## Native Windows evidence

Browser: installed **Ablaze Floorp (x64 en-US)**, registry DisplayVersion
`12.21.4@161.0`. A controlled localhost page displayed a locally generated PNG
inside a link to a different HTML page. No game artwork or public image download
was used. The practical project was the BGII Enhanced Edition Lyra example with
optional M/S counts set to zero; its edition is a template target, not a statement
about the owner's installed game.

The actual drag advertised `text/x-moz-url`, `text/x-moz-url-data`,
`text/x-moz-url-desc`, `text/uri-list`, `text/html`, `text/plain`,
`application/x-moz-file-promise-url`, `application/x-moz-file-promise-dest-filename`,
`application/x-moz-nativeimage`, `application/x-qt-image`, and Windows Qt MIME
wrappers for `FileGroupDescriptor`, `FileGroupDescriptorW`, `FileContents`,
`UniformResourceLocatorW`, `PNG`, `Preferred DropEffect`, `DragImageBits` and
`DragContext` (plus Mozilla HTML-context/custom-clipboard data).

An initial attempt incorrectly selected the browser's nonmaterialised temporary
file URL and displayed missing/inaccessible source. The corrected interpreter
recognises browser file promises before ordinary local URLs, selects supplied
encoded content or the image source URL, and never saves that promised temporary
path as a local reference. A regression test reproduces this observed transport.

The owner retried the real cross-application drag; the native ISC window displayed
the managed PNG preview, original name, detected format, actual dimensions and
`Lyra/LYRAL.png`. The generated 128×128 image deliberately violates the template's
210×330 recommendation: the warning remained advisory. The owner then used File →
Export project and confirmed both initial export and repeat export worked.
Agent-side UI automation was interrupted by the input/movement guard; these native
export operations were completed by the owner, not represented as automated clicks.

![Actual native browser-import preview](browser-import-native.png)

Filesystem inspection independently confirmed normal output and archive both exist,
share SHA-256 `5cfc47c67d60b162809ce1bf1c54087cb7c179142c648ad5e20dfc65da752de0`,
and the saved assignment points to the exported archive while retaining PNG metadata
and localhost provenance. The superseded managed hash file was absent after the
successful save. The recorded first-export result contains normal/archive `written`
outcomes and no retention error. Native repeat-export success is owner-confirmed;
automated tests separately assert `identical` outcomes and unchanged modification times.

Different-content conflict replacement was exercised through the real Qt window's
export path in offscreen tests, with scripted review-dialog choices. Native manual
conflict review has not been independently observed. No compatibility claim is made
for other browsers, Q-Dir, FastStone, bulk drops, private/authenticated URLs or game use.

## Automated and installed verification

Commands below use the repository-local environment. The full runtime suite sets
`ISC_REQUIRE_RUNTIME_TESTS=1` so missing Qt/imaging dependencies fail rather than
silently skip those checks. Local HTTP tests ran with host execution because the
restricted runner denies localhost listener creation with WinError 10013.

```powershell
$env:PYTHONUTF8 = '1'
$env:ISC_REQUIRE_RUNTIME_TESTS = '1'
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
uv build --offline
```

Final full run: **381 passed, 1 skipped, 3 warnings in 56.94 seconds**. The skip
is the directory-symlink test requiring unavailable Windows privilege; reparse rejection
is separately tested. Warnings are the existing Qt drag-event constructor deprecations.
The recorded invocation additionally used `-o faulthandler_timeout=55
--basetemp=.tools/workflow-host-verified --junitxml=.tools/workflow-host-verified.xml
--maxfail=4`. A previous repeat stalled at the synchronous collision-preference flush;
removing that unnecessary explicit flush lets QSettings perform its normal deferred
persistence. The isolated Qt export regression and final full suite then passed.

All 11 current example documents passed structural validation, template/project
semantic integrity, current-format project round trips and authored/embedded template
parity. Ruff lint/format and `git diff --check` passed. A source archive and wheel
built offline; archive inspection found all three packaged schemas/new services and
no `.tools`, `.venv`, `.git` or personal editor-settings artifacts.

A fresh `.tools/workflow-wheel` environment installed the wheel with desktop/imaging
extras from cached dependencies. Isolated Python (`-I`, working outside the checkout
root) confirmed import from its `site-packages`, packaged schema validation, generated
PNG managed import, reviewed named export and actual Qt create/save/reopen. This is
an installed Python-package check, not a packaged desktop release/clean-machine claim.

Tests cover controlled HTTP download/page failure/chunk cancellation, actual-payload
interpretation, local reference imports, managed deduplication/publication failure,
stale requests, partial/selected/project exports, advisory naming/image warnings,
duplicate claims, differing/identical targets, concurrent changes and interrupted
copies, source/project/hardlink/reparse/containment protections, cancellation, all
retention policies, shared and retained references, save failure and missing outputs.
Repeat export after each retention policy is checked, including the skip-only case
where an assignment already references its own exact exported destination. A source
changed after review cannot be hidden by a newly appearing identical destination.
Existing folder-draft, failed-save and assignment regression tests remain in the suite.

## Owner walkthrough

```powershell
uv sync --locked --extra desktop --extra imaging
uv run isc examples/bg2-enhanced/lyra_portraits.json
```

1. Save a personal copy in a dedicated folder before browser import. Keep its output
   root in that folder; cross-folder Save As of managed originals is not supported.
2. Open Set settings and set optional Medium/Small Active slot counts to zero for a
   one-image trial, or fill those slots too. Naming uses `portrait_stem`, independent
   of the set's display name. Drop one image from the browser onto Large; Browse a
   local file to compare path references with durable browser storage.
3. Check preview format/dimensions, advisory feedback and actual destination suffix.
   A PNG stays PNG. BGII's documented BMP requirements are not enforced or converted;
   this trial does not produce a verified game-ready portrait pack.
4. Choose Project settings → web-original retention (new projects default to archive).
   Try archive for `<set folder>/_originals`, or discard to reuse the verified named
   copy. Sets can override or inherit. Save before exporting.
5. Use File → Export selected set / Export project. Read sources, destinations,
   warnings, omissions and archive paths. Export available entries starts enabled;
   disable it if the full scope must be available. Resolve differing outputs with skip or explicit replace;
   duplicate claims require one writer. The application preference controls future
   reviews; current row actions remain explicit.
6. Inspect the result, then export again to verify identical skipping. Using a
   disposable output, replace its bytes externally and repeat to try conflict review.
   Reopen the project after removing a disposable exported/archive source: its
   assignment and metadata survive and the preview reports missing source.

## Guarantees and remaining limits

- Export preserves complete encoded bytes, including multipage/animation containers;
  it does not export the representative preview frame or perform conversion. This task
  verified generated PNGs. Other codecs retain only their separately recorded Stage 3
  evidence; no new packaged-codec or target-game support claim is made.
- Local-file export tests verify identical bytes and preserved modification timestamps;
  `shutil.copy2` also attempts platform-supported mode/metadata copying. ACLs, ownership,
  alternate data streams, resource forks and network/cloud filesystem semantics are
  not guaranteed or tested here.
- Sibling temporaries, exclusive new-file publication, explicit replacement and immediate
  state/containment/link/alias rechecks protect against the tested copy failures and
  concurrent changes. They are not a filesystem-global transaction against malicious
  namespace replacement after the last check. No local original is deleted or renamed.
- Retention applies per successful assignment, including identical output. Rebinding is
  saved before managed removal; shared/retained references protect originals and failed
  saves keep them. Archive failure reports its own outcome and preserves the working
  original. There is no general orphan purge or project-close cleanup dependency.
- Imports cap encoded payloads at 64 MiB with five-second network connect/read timeouts.
  Cancellation is checked between chunks/files and before publication; an in-progress OS
  copy/decoder/read may finish first. URLs are provenance, not guaranteed recovery. No
  automatic redownload, browser cookies, credentials or session integration is added.
- Cancellation/stale completion after managed publication can conservatively leave
  unassigned verified bytes. Assignments are not applied stale; automatic cleanup of
  potentially shared storage is deliberately deferred.
- Unused editable-variable definitions remain visible/stored without becoming filename
  requirements. Used missing/unusable substitutions, unsafe paths and collisions remain
  operational concerns; representable constraint violations remain advisory.

## Q-Dir local-drop regression correction

On 2026-12-03 the owner reported local-drop rejection from Q-Dir. An actual owner-performed
drop from **Q-Dir 7.83** into an isolated native Qt diagnostic window reproduced the failure.
The payload contained one `file:///` URL, Windows `FileGroupDescriptorW` (596 bytes),
empty `FileContents`, `FileName`, `FileNameW`, `Shell IDList Array`, `UsingDefaultDragImage`,
`DragImageBits`, `DragContext`, `InShellDragLoop` and `ZoneIdentifier`.
Only transport metadata was captured; the diagnostic did not assign or copy the owner's
image, alter its bytes or modify the current project. Private source paths/content are
not repository fixtures. The agent's cross-window drag was rejected by the input guard;
the recorded native drop was performed by the owner.

The classifier incorrectly inferred browser origin from any FileGroupDescriptor, ignoring
the supplied local URL. It now distinguishes generic descriptors from browser promise/web
source evidence. Q-Dir's transport retains a local reference; browser promises retain
managed bytes/source handling. The regression was reproduced before the fix with both
ANSI/Unicode descriptors. Tests also cover a generated-image replay of Q-Dir's format set
through the real Qt slot/assignment path (local reference, no managed directory), and
browser promises with/without Mozilla-specific markers. Plain local/multiple-drop and
browser/export regressions remain covered.

The corrected Q-Dir flow is exercised by Qt payload replay; a post-fix owner drop in the
normal running project window has not yet been observed. That existing Python process
must be restarted to load the updated handler. This narrow regression correction does not
complete broader Q-Dir/FastStone or Stage 5 compatibility acceptance. Stage 4 is unchanged.

Focused check: `python -m pytest -q tests/test_desktop.py -k "qdir_payload or
shell_file_descriptor or native_browser or browser_mime"`: **6 passed**, with one existing
Qt drag-constructor deprecation warning. Ruff lint/format, all 11 current example validations
and an offline source/wheel build passed. A full-suite attempt stalled in the existing Qt
export regression while rebuilding the form after export; a diagnostic stack identified
`QFormLayout.removeRow`, outside the local-drop parser. This intermittent verification issue
also affected the preceding workflow work; it is recorded separately from the demonstrated
Q-Dir regression and does not justify broadening this focused correction.

The full-suite retry passed: **385 passed, 1 skipped, 4 warnings in 116.51 seconds**
(`python -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/qdir-full-retry
--junitxml=.tools/qdir-full-retry.xml --maxfail=3`, with the same runtime environment above).
Skip: unavailable directory-symlink privilege; warnings: Qt drag-constructor deprecations.
The intermittent earlier stall remains a recorded limitation, not a local-drop failure.

## Complete path details and export defaults

Agreed refinement, 2026-12-03 (DEC-034): each review starts with **Export available entries**
checked, and new projects use **archive**. New sets inherit; opening a saved project never
rewrites keep/archive/discard. The five current project examples demonstrate archive.
All retention choices, per-assignment success/rebinding, save-before-removal, shared-reference
protection and local-source safeguards remain. Project schema stays 6; no migrations or aliases.

The compact table retains elided columns, with a selected-entry panel showing complete source,
destination and optional original archive paths directly from the prepared review. These are
absolute filesystem paths, including output root/set folder/filename, rather than a second
rendering of naming rules. Read-only text areas wrap anywhere, scroll and support ordinary
selection/copy shortcuts. Unresolved entries explain their blocker without guessing a path.
Status distinguishes will-export, identical skip, choice-skip, unresolved conflict and blocked
omission; changing a row action updates the selection/details/status. Partial export never
resolves collisions or permits a differing-file overwrite without explicit replacement.

Focused tests in `tests/test_export_review.py` exercise actual Ctrl+A/Ctrl+C and clipboard
reads for both paths and a long wrapped archive; paths over 500 characters are UI fixtures,
not a claim that those filenames can be created on every filesystem. Tests also cover row
selection, unresolved destinations, reset/default/disable behaviour across dialogs, conflict
gates, archive creation default, later-added set inheritance, explicit overrides and GUI
opening/new-project persistence of all saved policies. Existing workflow tests explicitly
select keep when isolating copy-only execution; retention tests still exercise every policy.

Native inspection used an isolated Windows Qt dialog built from the BGII EE Lyra example
and generated PNGs (local plus managed web bytes), with an extra unfilled set. No public
downloads/game artwork or edits to the owner's open project. Observed: full long source and
destination paths, a wrapped `_originals` path, selection changes, truthful unresolved-source
feedback, initially checked partial option and manual unchecking. Native Ctrl+A/Ctrl+C copied
the complete source into the Windows clipboard; fixture instrumentation confirmed an exact
match. Automated Qt clipboard tests separately cover both path fields and longer values.
No export write was performed during this presentation check; service/GUI export and retention
regressions provide that evidence. The isolated window was closed afterwards.

![Native review with complete source, destination and wrapped archive](export-review-details-native.png)

![Native unresolved-entry details with partial export disabled](export-review-unresolved-native.png)

Owner inspection:

1. Restart ISC after saving your work. Open a personal copy of the BGII EE example; assign
   a local or browser image and leave another active slot empty.
2. Choose File → Export project. Select a row; click Source or Destination in the details
   panel, then Ctrl+A/Ctrl+C. Paste into an editor to inspect the complete path. Select a
   managed-web archive row to inspect `_originals`, then an unfilled row to see its blocker.
3. Confirm Export available entries starts checked. Uncheck it: omissions prevent acceptance.
   Reopen review to see it checked again. Conflicting claims still need explicit resolution.
4. Create a new personal project: retention is archive and new sets inherit. Open an existing
   keep/discard project to confirm that its saved policy is preserved. Export success and
   saved-reference verification still precede any managed working-original removal.

Checks used the same Windows/Python/Qt/Pillow environment above: focused suite initially
7 passed; Ruff lint/format and all 11 example structure/semantics/round-trip/parity checks
passed. The full runtime suite initially passed **392 tests, 1 privilege skip, 4 existing Qt
deprecation warnings in 52.13 seconds**. Exact final verification is recorded below. A later
concurrent native-inspection/full-suite attempt ended before producing its JUnit report;
its zero exit status alone is not counted as a pass. Inspection was closed before retrying.
The post-inspection full-suite retry stalled in the existing browser-cancellation/stale-result
test, with the GUI stack at QProgressDialog construction (`window._run_service`) and a native
worker frame. That repeat was stopped; it is not counted as a pass. The initial completed
full-suite result above remains the full regression evidence, before the final presentation-only
size-policy adjustment. Final focused review/retention checks cover that adjustment separately.
The previous intermittent Qt verification limitation remains recorded; worker-lifecycle changes
are outside this requested pass. No target-game or new codec compatibility claim is made.
Stage 6 remains pending owner review.

Final focused command: `python -m pytest -q tests/test_export_review.py
tests/test_web_workflow.py --basetemp=.tools/export-review-focused-final
--junitxml=.tools/export-review-focused-final.xml --maxfail=3`, with runtime extras required
and Qt offscreen: **31 passed in 97.41 seconds**. This includes the final panel sizing,
clipboard/default/persistence checks and all existing service export/retention safeguards.
Final Ruff lint/format, all 11 example validations and `git diff --check` passed.

## Fourth refinement: informational project annotations

DEC-035 belongs to the same export-refinement pass. Project annotations now follow the
template rule: optional positive integers, with supplied values and omissions preserved.
All projects are validated against the single current content contract. The packaged schema
no longer uses `const: 6`; no runtime version dispatch, legacy reader, migration or alternate
property representation was introduced. New projects still conventionally annotate 6.
Examples remain current-format documents, not alternative schema-version fixtures.

Focused command: `python -m pytest -q tests/test_contracts.py tests/test_preview.py
tests/test_export_review.py --basetemp=.tools/project-annotations-focused --maxfail=3`:
**73 passed in 33.58 seconds**. Tests use the same document with annotations omitted,
1/3/6/999, retain unresolved references and all saved data, and verify persistence round trips.
Actual Qt open/save tests cover omitted/3/6/999. Invalid annotation types, malformed required
properties and preview CLI failures still reject with concrete property/context errors.
No new codec or external-application claim; the stage remains pending owner review.

Final full command: `python -m pytest -q -o faulthandler_timeout=55
--basetemp=.tools/project-annotation-full --junitxml=.tools/project-annotation-full.xml
--maxfail=3` with runtime extras required and Qt offscreen: **406 passed, 1 skipped,
4 warnings in 97.41 seconds**. The skip is unavailable Windows symlink privilege; warnings
are the existing Qt drag-event deprecations. Ruff lint/format, all 11 example validations
and diff checks passed. This completed run covers all four export-stage refinements together.

## Default an omitted retention preference

DEC-036 removes web_original_retention from the current schema's required properties.
The existing archive model default now applies when it is omitted, with no legacy loader,
version branch or migration. The next save records archive explicitly. Explicit policies
remain authoritative; invalid supplied values still produce a concise field-specific
project-open error using the existing structural-error formatter. Failed opens retain the
current project. No export or managed cleanup happens simply because a project opens.

Focused verification: `python -m pytest -q tests/test_export_review.py tests/test_contracts.py
tests/test_web_workflow.py tests/test_preview.py --basetemp=.tools/retention-omission
--maxfail=3`, with runtime extras required and Qt offscreen: **99 passed in 6.99 seconds**.
The new GUI test opens a project annotated 3 with retention omitted, checks inherited archive,
saves/reopens and compares all data (only the effective preference is added). A malformed
explicit policy reports its property/value without a schema dump and preserves the active
document. Existing explicit-policy, shared-source, save-failure and export-safety cases pass.
Ruff lint/format passed. Stage 6 remains pending owner review.

Final full run: `python -m pytest -q -o faulthandler_timeout=55
--basetemp=.tools/retention-omission-full --junitxml=.tools/retention-omission-full.xml
--maxfail=3`: **408 passed, 1 skipped, 4 warnings in 65.24 seconds**. The skip is the
unavailable Windows symlink privilege; warnings are existing Qt deprecations. All 11
current example validations and diff checks passed.
