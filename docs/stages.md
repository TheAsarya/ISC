# Canonical stage register

Verification sections below are historical checkpoints unless explicitly labelled current.
Current contract, controls and verification evidence are in the browser-import/export record linked below;
previous records document their historical checkpoints.

Numbering is fixed. Acceptance criteria describe each stage's intended completion,
not an assertion that later work exists. Later features remain unnumbered backlog.

| Stage | Scope and acceptance criteria | Status |
| --- | --- | --- |
| **1 — Repository, Documentation, and Schemas** | uv/local environment, supported Python, src package, truthful status entry point, Ruff/pytest/CI, canonical docs, parsed-data schemas and synthetic fixtures. Installation/import/entry point, lint, formatting, positive/negative contract tests and unresolved-source validation pass. No future domain or GUI runtime. | Accepted following architecture review at `5f5ec92` |
| **2 — Core Project and Template Model** | Additive text/verification schema refinements; typed pure models, integrity/readiness issues, stable slots and identity-safe editing, snapshot-authoritative data round-trips, limited naming/folder grammar, explicit extension resolution, Windows lexical previews/collision checks and read-only demo. | Accepted following architecture review at `db70b6d` |
| **3 — Managed Assets, Image Inspection, and First Working GUI** | Atomic project persistence/Save As semantics, local references and durable managed byte imports, representative content inspection, oriented thumbnails and slot requirements, bounded cache/background workers; usable Qt project/template/set/field/count/local-slot editing, previews, validation, save/reopen and missing-file tolerance. Acceptance requires a runnable native desktop workflow, service/GUI tests, actual required-format results and screenshots where possible. Limited early example authoring is recorded below. | Accepted by owner at `0f8b49c` |
| **4 — Complete and Refine Desktop Editing** | Extend the first workflow with Undo, richer filtering, missing-file recovery, compact/lazy views and larger-project behaviour. Preserve stable identities and refine responsiveness, interactions and pending edit handling. | Pending — not started |
| **5 — Browser Downloads and External Drag-and-Drop Compatibility** | Integrate actual browser payloads/downloads and ordered bulk drops. Record browser, Explorer, Q-Dir and FastStone versions/payloads/results; a synthetic local drop test does not establish application compatibility. | Single-image browser subset delivered / pending owner review; broader compatibility and bulk assignment remain incomplete |
| **6 — Export and Collision Handling** | Full plan before writes, copy plus the authorized conversion/resize/crop/removal extension, cross-set and Windows-safe destination checks, identical-skip/differing-output review, explicit duplicate-slot resolution, partial export with omissions; advisory manual-identifier constraints (REQ-EXP-05). Verify sources survive and incomplete export is not called complete. No extension-only conversion. | Implemented / pending owner review |
| **7 — Example Templates and Large-Set UI** | Verify appropriate BGII edition/portrait rules, Wesnoth artwork/repeats, SillyTavern expressions/variants; Dwarf Fortress representative scale fixture. Record sources/limitations; do not claim a complete DF exporter or universal game rules. Exercise large-set lazy UI. Limited template authoring delivered early; remaining acceptance below. | Not complete; template-authoring subset delivered early, broader compatibility/scale not started |
| **8 — Packaging and Release Verification** | Build distributable desktop app, verify clean-machine startup, persistence/import/export, packaged codecs and tested drag sources. Document exact support/environment, licensing decisions and remaining limitations before release. | Not started |

## Stage 1 verification record

Verified locally on 2026-12-02, Windows x64, uv 0.13.12, CPython 3.13.18:

| Check | Command / evidence | Result |
| --- | --- | --- |
| Fresh dependency setup | `uv python install 3.13`; `uv sync --locked` into a new `.venv` | Passed; lock resolves 20 packages including optional extras; 13 bootstrap/dev packages installed, without Qt/Pillow |
| Editable import and status | `uv run --locked python -c "import isc; print(isc.__file__)"`; `uv run --locked python -m isc`; `uv run --locked isc` | Passed; identifies ISC and states runtime editing/image/export features are absent |
| Lint | `uv run ruff check .` (equivalent local `.venv/Scripts/ruff.exe check .`) | Passed |
| Formatting | `uv run ruff format --check .` (equivalent local executable) | Passed after applying Ruff formatting |
| Tests | `uv run --locked pytest` | 37 passed; includes schema validity/parity, invalid structures, all folder modes, inactive overrides, empty projects and unresolved-reference preservation |
| Fixtures | `uv run --locked isc-validate application examples/application.toml`; corresponding `template examples/synthetic_pack.toml` and `project examples/example_project_01.json` | All three passed; embedded snapshot equals authored template |
| Package resources | `uv build --offline`; `uv venv .tools/wheel-check`; `uv pip install --python .tools/wheel-check/Scripts/python.exe dist/image_set_creator-0.1.0-py3-none-any.whl` | Source archive and wheel built; clean wheel install passed; isolated Python import, project validation using packaged schema, and status entry point passed |

The host did not have usable Python/uv commands on PATH. uv and Python were installed
for this work, with uv caches/tooling kept in ignored `.tools/`; documented developer
commands assume uv is on PATH. Network-restricted dependency attempts failed initially;
approved network access completed setup. An offline clean-wheel install lacked a cached
dependency; online installation then passed. No outstanding environment blocker remains
for these checks. Build archive contents were inspected: schemas included, local tools,
caches and environments excluded.

CI was configured for bootstrap checks on Linux. A hosted CI run was not verified
in this local Stage 1 record. Qt, Pillow, codecs and external drag sources were not
installed or tested; no corresponding compatibility claim is made. Owner architecture
review now accepts the baseline at `5f5ec9294c1a1e5904ba3e69368ef4cfc507222a`.
This status update does not claim additional Stage 1 verification.

## Stage 2 verification record

Verified locally on 2026-12-02, Windows x64, CPython 3.13.18 and uv 0.13.12.
Local commands used `.tools/uv.exe`, the ignored workspace cache/interpreter and
the repository `.venv`; README commands assume uv on PATH. No new dependencies,
Qt/imaging extras, real artwork or external application integrations were installed.

| Check | Command / evidence | Result |
| --- | --- | --- |
| Baseline inspection | `git status --short --branch`; `git diff 5f5ec92 --stat`; `git fetch origin`; `git remote show origin`; `git rev-list --left-right --count HEAD...origin/main` | Clean baseline matched reviewed commit and remote main (0/0); default branch main |
| Locked setup | `uv sync --locked --offline` | Passed using existing cached dependencies; editable package refreshed; lock unchanged |
| Import/status | `uv run --locked --offline python -c "import isc; print(isc.__file__)"`; `uv run --locked --offline isc`; `uv run --locked --offline python -m isc` | Passed; accurate Stage 2 status |
| Ruff | `.venv/Scripts/ruff.exe check .`; `.venv/Scripts/ruff.exe format --check .` | Passed after formatting, including documented Python example |
| Full tests | `uv run --locked --offline pytest -q --basetemp=.tools/pytest-stage2-release` | 171 passed; includes retained Stage 1 tests, schema parity/compatibility, semantic relationships, lossless WIP/reference data, safe count edits, naming/path/collision and CLI validation layers |
| Fixture validation | `uv run --locked --offline isc-validate application examples/application.toml`; corresponding template/project commands | All three passed; original synthetic fixtures unchanged and unverified |
| Demonstration | `uv run --locked --offline isc-preview examples/example_project_01.json` | Structure/integrity passed, six slots previewed, assignment-only minimums met; all six extensions explicitly unresolved, source/image status unchecked; no export |
| Build/install | `uv build --offline`; `uv venv .tools/stage2-wheel-check`; `uv pip install --python .tools/stage2-wheel-check/Scripts/python.exe --offline dist/image_set_creator-0.1.0-py3-none-any.whl` | Passed in a separate clean environment; final rebuilt wheel reinstalled with `--reinstall --no-deps`; isolated import/core plan, packaged schemas and installed `isc-preview` passed |
| Archive review | Inspected wheel/source archive member lists | Core modules and schemas included; `.tools`/`.venv` excluded |

No check remains blocked. Build/cache hardlink warnings fell back to copying and did
not affect results. CI retains its Linux platform and adds preview/build checks; no
hosted Stage 2 run is claimed in this local record. Architecture review subsequently
accepted `db70b6db1afc0a8727c57ffabacb653edffe44e7` per the revised Stage 3 request;
this acceptance adds no new baseline verification claims. No source-existence/image/codec, drag-and-drop or
filesystem-execution compatibility has been established by these core checks.

## Stage 3 scope amendment and verification

The owner amended Stage 3 to include the first usable desktop application, moving
basic project/set/local-slot editing forward from Stage 4. Stage 4 retains completion
and refinement of desktop editing; Stage 5 retains browser/external-source work. Stage
numbers are unchanged. Service tests alone cannot establish Stage 3 completion.

Local checks: Ruff lint/formatting, all three fixture validations, the preserved lexical
CLI demonstration, build/archive checks, clean core/runtime wheel installs and an
installed GUI smoke all passed. Final full suite: **222 passed, 1 skipped**, with three Qt
test-event deprecation warnings. A follow-up test of Windows exclusive rename
publication passed **9 tests, 1 skipped**. The clean core-only wheel, with neither
Qt nor Pillow installed, passed **188 tests, 1 skipped**. Required PNG/JPEG/WebP and
the additional generated-format matrix passed (24 image tests, no codec skips).

The skip is actual symlink creation without the required Windows privilege; independent
reparse/no-outside-write tests pass. Ten focused Qt workflow cases cover the editing
acceptance sequence. Native launch and real screenshots were captured, followed by
native field/count editing, occupied-reduction feedback, Save, missing-source detection,
continued editing of another set and a successful full close/reopen. A transient 360
Total Security prompt was cleared by the user; the agent did not operate or bypass it.
Native verification found and fixed an accessibility edit notification and rebuilding
the active count control inside its callback. Counts now rebuild only the slot grid,
and warning dialogs do not block accessibility setter callbacks. Final checks pass.
See [detailed verification and walkthrough](verification/stage3.md). No hosted CI result
is claimed here. Stages 4–8 remain not started.

Architecture-review correction (2026-12-02): desktop drafts now retain pending
custom-folder mode/path input by stable set ID across navigation. Save/Save As check
all drafts before writing, and Close/New/Open honour failed saves. Focused Qt checks:
**21 passed**; full suite: **233 passed, 1 skipped**, with the same three Qt test-event
warnings and Windows symlink-privilege skip. Ruff lint/format and diff checks passed.
See the detailed verification record for regression scope and commands. Stage 3 remains
**implemented / pending architecture review**; later stage statuses are unchanged.

## Limited early delivery of practical examples

The owner's scope amendment permits documentary research and current-schema example
authoring ahead of Stage 7: BGII original and Enhanced Edition are separate packs,
alongside a Wesnoth 1.18.0 Spearman javelin subset and SillyTavern 1.19.1 expression
starter. Each has a template, matching embedded snapshot project, empty assignments,
source/access-date record and practical guide. Acceptance for this limited delivery:
structural/semantic validation, snapshot parity, meaningful naming/count tests and
actual GUI opening where available, with target-app tests explicitly distinguished.
Evidence is recorded in [practical-example verification](verification/practical-examples.md).

Stage 3 remains **implemented / pending owner GUI review**; Stage 4 is not started.
This does not complete Stage 7: Dwarf Fortress scale fixtures, large-set UI exercise,
broader workflow coverage and end-to-end target-application compatibility remain there.
No export/conversion, schema, download, processing or game integration work is added.

## Stage 3 architecture refinements (prior naming checkpoint)

Project schema 2, required independent set display names, snapshot-only template
entries with optional informational provenance, descriptive template filenames and
EE `portrait_stem` were the contracts at that checkpoint; the scoped naming refinement below supersedes those field names. All current fixtures/examples use them;
there is no legacy support or migration. The preview-focused layout collapses settings,
compacts navigation/actions, and exposes IDs only through Details. Folder drafts,
failed-save handling, stable assignments, missing-source tolerance and stale workers
remain acceptance safeguards. See [current verification and screenshots](verification/stage3-refinements.md).
Stage 3 remains **implemented / pending owner inspection**. Stage 4 is **not started**;
Stage 7 remains incomplete with only its previously authorised example subset delivered.

Checks at that checkpoint: **266 passed, 1 skipped** in the full suite; **144 passed** in focused
core/contract/example/Qt checks. Ruff lint/format and all fixture/snapshot checks pass.
The skip is the existing Windows symlink-privilege case. Native BGII EE rename/Save
was verified to change only the display name, with unchanged IDs, assignments, fields,
destinations and metadata. Current real GUI screenshots and walkthrough are linked above.

## Stage 3 scoped naming checkpoint (declarations superseded below)

Projects use `project_schema_version = 3`, templates use `template_schema_version = 2`,
and settings use `application_schema_version = 2`. Root identity/revision names are
scoped, and entries use `template` plus optional provenance `source`/`version`. Nested
IDs and domain fields remain concise/unchanged. All current artifacts are replaced
in place; there are no older schemas/examples, migrations or compatibility aliases.
See [the final naming map](configuration.md#final-naming-map) and
[verification](verification/scoped-field-names.md). Stage 3 remains **implemented /
pending owner review**. Stage 4 is **not started**; later stage scope is unchanged.

## Deferred features (no new numbered stages)

Source renaming; layer compositing, dedicated animation/frame editing and sheet assembly; SVG/HEIC/HEIF/DDS; managed cleanup and optional per-set finalisation;
explicit template migration workflow; browser interface/backend. Future sheet export
must permit multiple slots contributing to one image. Schedule these through explicit
scope decisions without renumbering the canonical register.

## Stage 3 final-refinement checkpoint (superseded below)

The owner authorises optional descriptive metadata, manual per-image identifiers,
field descriptions/actionable validation, persistent dialog directories, explicit
Overwrite/Rename/Cancel recovery, declaration-order views and set_name folder patterns.
Current contracts: project schema 4, template schema 3, application schema 2; direct
replacement only, no legacy/migrations. Exact representation is in configuration.md.
Acceptance requires focused core/Qt regressions, full suite, Ruff, all current example
checks, and native practical-example walkthrough/screenshots. See
[final verification](verification/stage3-final.md) for actual evidence and limitations.
Stage 3 remains **implemented / pending owner inspection**. Stage 4 is **not started**;
Stages 5–8 retain their existing statuses, including Stage 7's limited early subset only.

## Stage 3 template-annotation checkpoint

Template contents now determine validity regardless of the optional positive-integer
`template_schema_version` annotation. Both authored/embedded definitions use the same
current schema; annotation/omission round-trips unchanged. No alternate representations,
aliases or migrations. Project/application gates remain 4/2. This explicitly supersedes
the exact template-number gate in earlier checkpoints, not their historical test results.
See [verification](verification/template-annotations.md). Stage 3 remains **implemented /
pending owner inspection**; Stage 4 and later scope/status are unchanged.

## Stage 3 manual-default checkpoint

Optional literal defaults for supported text/integer manual identifiers apply only when
slots are created (including count increases), never increment or refill existing/cleared
values, and retain counts/assignment/collision safeguards. The synthetic Badge and matching
embedded example demonstrate the existing representation. See [verification](verification/manual-defaults.md).
Stage 3 remains **implemented / pending owner review**. Stage 6's advisory-constraint
non-regression requirement (REQ-EXP-05) is recorded, without export or validation changes.
Stages 4–8 retain their prior statuses; no new stage or migration/compatibility work.

## Accepted Stage 3 independent-placeholder baseline

Replace the exclusive selection mechanism with optional type_variable definitions; index
and editable-variable placeholders can coexist. Single contextual definition errors avoid
cascades. Add shared image-type descriptions. Preserve literal defaults, stable assignments,
count controls/collisions and advisory constraint handling; correct the inconsistent preview
gate while retaining warnings and safety checks. Current projects use schema 5; template
examples annotate content revision 4, with schema annotation still optional/informational.
See [verification and practical walkthrough](verification/independent-identifiers.md).
Stage 3 remains **implemented / pending owner inspection**; Stage 4 is **not started**.
Stage 6 remains unimplemented with the advisory-constraint non-regression requirement.

## Current execution order: browser-import subset alongside Stage 6 export

The owner accepts the Stage 3 baseline at `0f8b49c` and explicitly brings the single-image
browser-import portion of Stage 5 forward alongside Stage 6. Stage numbers remain fixed.
Stage 4 remains whole and pending; none of its Undo/filtering/recovery/scale work is marked
complete. Stage 5 is not complete: broader browser/source compatibility, Q-Dir/FastStone
and bulk workflows remain in its scope. The delivered subset and Stage 6 export/retention
are **implemented / pending owner review** after the checks recorded in
[verification and walkthrough](verification/browser-export.md).

Acceptance for this delivered scope: actual Windows browser payload evidence and managed
preview, fresh-source selected/project export review, advisory warnings, explicit conflict/
partial handling, safe publication/rechecks/cancellation, verified per-assignment retention
with save-before-removal, missing-reference reopen behaviour, full regression suite/Ruff/
fixtures/build/installed checks and an owner inspection walkthrough. The Stage 3 outstanding
unused-definition correction and general permissive-authoring principle are included.
No conversion/source renaming, general orphan purge or broad Stage 4 completion is implied.

Final verification on 2026-12-03: 381 passed, 1 Windows symlink-privilege skip,
3 existing Qt deprecation warnings; Ruff lint/format, all 11 example contracts/semantic
integrity/round trips/template parity, offline source/wheel build and isolated installed
GUI import/export/create/save/reopen passed. Native Floorp drop/preview observed; owner
confirmed export and re-export; output/archive bytes and saved retention references were
independently checked. Native conflict review remains unobserved; offscreen Qt conflict
replacement is covered. See the linked record for exact evidence and limitations.

Focused Q-Dir correction, 2026-12-03: captured Q-Dir 7.83 local payload exposed a generic
Windows descriptor/browser-origin misclassification. Local URLs now remain references;
browser promise handling is retained. Six focused Qt tests passed; the full-suite retry
passed 385 tests with one privilege skip and four Qt deprecation warnings. An earlier
intermittent export-test form-rebuild stall is documented in the verification record.
Ruff, all 11 examples and offline build passed. No stage status/scope change; normal-window
post-restart owner confirmation and broader external-source verification remain outstanding.

Export-stage refinements, 2026-12-03: compact review gains selected-entry complete copyable
path details, each review starts with Export available entries enabled, and new projects
default to archive with inherited set policies. Existing saved policies remain unchanged.
No contract/schema revision, conversion, compatibility layer or later-stage work is added.
Stage 6 remains implemented / pending owner review. The browser/export verification record
records focused clipboard/default tests, full regressions and actual native GUI inspection.
Verification: initial full suite 392 passed / one privilege skip / four Qt warnings; final
focused review plus retention/export service checks 31 passed. Ruff, all 11 examples and
diff checks passed. Native complete-path copying, row/archival/unresolved details and
checkbox toggling were exercised with generated images. Later full repeats hit the known
intermittent Qt worker verification issue; exact evidence/limitations are in the linked record.

The same export-refinement pass includes DEC-035: project schema annotations are informational
like template annotations, with current-content validation and unchanged annotation/omission
round trips. No old structures/readers/migrations or other stage work. Stage 6 remains
implemented / pending owner review; this supersedes earlier exact-project-version statements
in historical checkpoints, without reinterpreting their recorded test results.
Combined final checks for all four refinements: 406 passed, one Windows privilege skip,
four existing Qt deprecation warnings; Ruff, all 11 examples and diff checks passed.
Project annotation-focused checks passed 73 tests, including Qt open/save and malformed
current-content errors. Stage 6 remains pending owner review.

DEC-036 corrects an unnecessarily required preference in the same pass: missing retention
uses archive and saves the effective policy. Existing explicit policies remain unchanged;
invalid structures show concise property-specific errors. No stage scope/status change.
Verification: 99 focused tests and full suite 408 passed / one privilege skip / four Qt
warnings; Ruff, all 11 examples and diff checks passed. See the export verification record.

## Authorized processing extension (current)

Owner acceptance of the browser-import/export baseline precedes this extension. Stage 6
adds conversion, resizing, normalized interactive cropping, practical metadata preservation,
original/derivative references and optional automatic background removal. Stage 4 remains
whole/pending; broader Stage 5, Stage 7 scale and Stage 8 packaging acceptance are unchanged.
No stages are renumbered. The consolidated [refinement register](refinements.md) distinguishes
implementation, verification and owner acceptance. Current [processing verification](verification/processing.md)
records actual encoders, GUI/core/service tests, optional real inference and remaining limits.
No screenshots or inspection walkthroughs are produced for this increment, as requested.

Implemented / pending owner inspection after delivery checks: **447 passed, 2 skipped,
4 existing Qt warnings**, plus separate real-inference smoke and clean installed-package
checks. The skips are unavailable Windows directory-symlink privilege and the deliberate
normal-suite real-model opt-in. Ruff, all 11 example contracts/semantic/parity/round trips,
source/wheel builds and installed encoders/GUI processing without rembg passed. Actual local
CPU removal produced transparent PNG and flattened JPEG while preserving original bytes;
this is not game/photographic quality or packaged-release certification.

## Focused InSPyReNet extension (DEC-039)

Add pinned InSPyReNet Base ONNX alongside U²-NetP and make it the selected-model default
per the owner's final instruction, while leaving removal off. Only background backend,
selection/inheritance, preparation/lifecycle and verification scope is added. No Stage 4
completion, broader drag-source/scale/packaging acceptance or numbered stage change.
Delivery checks and real Windows CPU measurements are recorded in
[InSPyReNet verification](verification/inspyrenet.md); implementation remains pending owner
inspection, separate from the accepted browser/export baseline.

DEC-039 delivery checks passed: **463 passed / 3 skipped / 4 existing Qt warnings**;
Ruff, all 11 examples, locked setup, builds/archive inspection and isolated installed-wheel
preview/export without removal dependencies passed. Separate final prepared-model tests:
2 passed; real Windows CPU evaluation covered both models on the same five inputs including
three owner-supplied photos. Source originals unchanged; no photos/cutouts/models bundled.
Extension implemented / pending owner inspection; no Stage 4 completion or quality parity claim.

## Focused GUI, processing and export refinements (DEC-040)

One authorized pass within the existing execution-order amendment; no new numbered stage or
Stage 4 completion. Crop persistence/application was verified by the owner and is preserved.
Priority scope: review/execution separation, responsive explicit previews, bulk review/actions,
copyable guidance/results and Image X/Y progress; shared inference/idempotent preparation;
inherited removal, compact controls, direct + and provenance-based confirmed count reductions.
Optional initial assignment inference is not implemented. Current evidence and material limits:
[GUI/processing/export verification](verification/gui-processing-export.md). Keep owner inspection
pending independently of implemented/check-passing status.

DEC-040 delivery checks passed: **478 passed / 3 expected skips / 4 existing Qt warnings**;
Ruff, all 11 example contracts/semantics/template parity/round trips, locked setup, builds and
isolated installed-wheel preview/export without removal dependencies passed. Separate real
prepared-model tests passed for both backends. Native Qt layout probes at Windows 100%/150%
scaling fit all primary controls and populated whole-output previews/reports. Initial stalled/
failed attempts and subsequent corrections are recorded in the verification report. The pass
is implemented / pending owner inspection; no Stage 4 completion or extra numbered stage.

## Focused GUI layout supplement (DEC-041)

Presentation-only supplement to existing processing/export work: fixed Grouped/Compact
workspace mode with retained cards and application preference, removal of a redundant
processing shortcut, bounded collapsible processing settings and comparable expanding preview
panels. No project/schema/processing behavior changes, new stage or full Stage 4 completion.
The narrow layout subset is brought forward; Undo/filtering/recovery/lazy-scale work remains
pending. Tests and Windows scaling evidence: [GUI layout verification](verification/gui-layout.md).
Mark this supplement implemented only after applicable checks pass, and pending owner review.

DEC-041 checks passed: **486 passed / 3 expected skips / 4 existing Qt warnings**, eight
focused layout cases, Ruff and all 11 example validations. Native Windows Qt probes at
100% and 150% with inherited ISC styling verified comparable panels, real space recovery on
collapse, unchanged crops/buffers and usable primary controls. Offline builds passed. Scope
remains layout-only, implemented / pending owner review; schemas/project data and all broader
stage statuses remain unchanged. Exact evidence/limitations are in the linked layout record.


## Focused processing-control supplement (DEC-042)

Visible accessible processing labels, optional copyable inheritance/option guidance, compact
closed dropdown widths with full popups, safe closed-wheel scrolling and Compact-card + are
a targeted supplement to DEC-041. Existing engine/crops/export policy and saved contracts are
unchanged. No new stage, Stage 4 completion or broader acceptance is claimed. Verification is
recorded in [processing controls](verification/processing-controls.md); owner review is pending.

DEC-042 checks passed: **35 focused Qt cases; 492 passed / 3 expected skips / 4 existing Qt
warnings** in the full suite, Ruff/formatting and all 11 example validations. Native hidden
Windows Qt probes at 100%/150% passed compact-width and focused-wheel/draft checks. Offline
source/wheel builds and README entry/validation commands passed. Implemented / pending owner
review; processing, saved contracts and broader stage statuses remain unchanged. Exact scope,
commands, evidence and limitations are in the linked verification record.


## Processing-configuration GUI correction (DEC-043)

Correct DEC-042's configuration label/explanation presentation and remove first-slot defaults
editing. Fixed project/set/type forms, including empty projects and zero-active-slot types,
reuse existing preferences/resolution and detached draft acceptance. Preserve individual crop/
preview, inherited removal/model settings and export behavior. Shared closed-wheel handling now
covers configuration elsewhere. No stage is renumbered or started/completed by this pass.
Implementation checks and direct-inspection limits: [configuration verification](verification/processing-configuration.md).
Pending owner review; applicable check results are recorded there after completion.


DEC-043 checks passed: **46 focused Qt tests; 503 passed / 3 expected skips / 4 existing Qt
warnings** in the full suite, Ruff/formatting and all 11 example validations. Actual native
inspection used an isolated empty project; hidden geometry probes covered 100%/150% and
480-pixel-wide scope forms. Offline builds passed. Implemented / pending owner review, with
unchanged broader stage statuses; exact evidence and limitations are in the linked record.



## Image-card, optional-slot and export-results refinement (DEC-044)

Focused supplement within existing processing/export delivery: saved crop badges, shared exact
geometry for output-aware advisory card status, existing count-reduction access on empty trailing
cards, accurate image-only outcome totals and restrained result styling. Preserve pixel/export
semantics, source safety and broader stage statuses. No Stage 4 completion or new numbered stage.
Checks, actual native inspection and limitations: [card/results verification](verification/card-results.md).
Pending owner review; applicable check results are recorded there after completion.


DEC-044 delivery checks passed: **531 passed / 3 expected skips / 4 existing Qt warnings**;
19 final focused Qt card/layout cases, Ruff/formatting and all 11 current example validations.
Actual native inspection covered both layouts, crop badge visibility/removal, optional removal,
occupied clearing, mixed-result colours, full selection/copy and scrolling to retention failures.
Offline builds passed. Implemented / pending owner review; broader stage statuses unchanged.
Evidence, iteration corrections and limits are in the linked card/results record.


## Main-card crop outline clarification (DEC-045)

Extend the existing saved-crop badge to toggle the actual noninteractive rectangle on the main
thumbnail, shown by default for a saved crop. Only presentation changes; crop editing, saved
data, processing, export and stage statuses remain unchanged. Implemented / pending owner review. Checks: **535 passed / 3 expected skips / 4 existing Qt
warnings**, Ruff/formatting, all 11 examples and offline builds. Native inspection confirmed the
default-visible rectangle and hiding via its button. Initial export-dialog test stall and
isolated rerun are recorded in [card/results verification](verification/card-results.md).


## Optional Real-ESRGAN / MIT refinement (DEC-046–047)

Focused authorized processing extension; no renumbering or complete Stage 4/8 acceptance.
Implementation and actual delivery checks are recorded in verification/super-resolution.md.
Extension pending owner inspection. ISC-owned licensing is now MIT; packaging redistribution
verification and unresolved hosted-ONNX delivery remain explicit.

## Official Vulkan / incremental inspection / explicit-preview refinement (DEC-048–049)

Focused supplement to the processing/export work, not a new numbered stage or Stage 4 start.
Official Windows NCNN executable alongside ONNX CPU, verified preparation, machine preference,
safe fallback/cancellation, backend-aware caches, incremental source/result lifecycle and
strictly explicit output preview generation. Evidence and actual limitations are recorded in
[verification/vulkan-inspection.md](verification/vulkan-inspection.md). Pending owner inspection;
Stage 4, broader Stage 5/7 compatibility/scale work and Stage 8 acceptance remain unchanged.

## 40 MP and manual crop-order supplement (DEC-050)

Focused processing/export refinement, pending owner inspection after its delivery checks;
fixed stage statuses unchanged. Source-space crop geometry, inherited optional order,
40,000,000-pixel inclusive intermediate eligibility and inference-free reviewed exclusions
replace previous limits/order restrictions. Evidence: [verification/crop-order.md](verification/crop-order.md).
No Stage 4 start or packaging/compatibility acceptance.

## Export reliability/review usability supplement (DEC-051)

Focused correction within existing export delivery: active/owned destination protection with
consistent derivative context and project/source/destination rechecks; explicit repeatable bulk
actions and stable review scrolling; source/predicted/verified findings with accurate outstanding
warning counts. No Stage 4 start or other stage-status change. Checks: 642 passed / 4 expected
skips, 4 existing Qt constructor warnings; Ruff, all 11 fixtures, lock/build and installed-wheel
checks as recorded in verification/export-reliability.md. Actual native review and real generated
image exports inspected; new AI branches use mocked inference. Implemented / pending owner review.

## Public FP32 CPU artifact substitution (DEC-052)

Focused replacement within existing processing work, pending owner review. Immutable public
artifact, verified explicit download, preserved ignored local ONNX backup and unchanged Vulkan
routing. Existing cache identities distinguish replacement results. Real tensor/pixel/tiled/
InSPyReNet comparison supports adoption on the tested small samples; no universal quality or
performance claim. No new dependency, selector, migration, stage start or reuse refactor.
Checks: 646 passed / 4 expected skips / 4 existing Qt warnings, separate existing real CPU
alpha test passed; Ruff, all11 examples, offline lock/build and existing installed-wheel
checks. Native download disclosure/decline inspected. Exact provenance, times, backup restore
and limits: [verification/public-onnx.md](verification/public-onnx.md).
