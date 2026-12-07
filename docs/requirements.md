# Canonical requirements

This document records agreed behaviour. IDs are stable references for prompts and
review; sequence numbers here do not redefine stage numbers. Implementation timing
is governed by [stages](stages.md). Examples are illustrative unless separately
verified. Selected contract details are in [configuration](configuration.md).

## Workflow and project meaning

**REQ-WF-01** Create/open a project, add one or more set instances from reusable
set-type templates, enter naming fields and template options, assign existing
images to graphical slots by dropping or browsing, review previews/completion/
validation/destination filenames, then export named copies to configured folders.

**REQ-WF-02** A set can represent a character, unit, expression pack, item, or other
asset collection. A project is an ongoing user-defined collection, normally for a
game/mod, containing one or many sets; it need not cover a whole game. Sets may use
different templates.

## Configuration and identity

**REQ-CFG-01** Authored application settings/templates use TOML. Saved projects use
JSON with schema versions. Application settings contain general preferences,
copy/rename preference, collision policy, interface/cache preferences and defaults.
Copy is the initial mode; source renaming is deferred.

**REQ-CFG-02** Templates may contain descriptive metadata (game, edition, asset type); require stable ID and
version, text/choice/ranged naming fields, stable image-type IDs, filename patterns,
numbering/padding, explicit cardinality for required/optional/repeated types, repeat
ranges/index origin, groups/subgroups, optional dimensions/transparency, and relative
output paths. Templates use `{ext}`; image types may specify optional output_format
(preserve/PNG/JPEG/WebP/BMP), implemented through real encoding, not an extension-only rename.
Templates must not carry copy/rename/preserve-originals flags. No separate game-level file is initially needed.

**REQ-CFG-03** Projects contain ID/name/schema version, template references and
embedded definitions, set instances, asset references, shared output root, default
per-set folder policy, output-format/processing settings and explicit
overrides. Sets have stable ID, required independent display name, template reference,
entered fields/options, stable
slot assignments, optional folder override and applicable project-setting overrides.

**REQ-CFG-04** Resolve destinations as project output root → optional set subfolder
→ template-relative image path. Distinguish inherit, shared root directly, and custom
relative subfolder. Image-type format defaults are overridden by active project, set,
then image-type-in-set settings. Omitted template format means preserve; untouched project
defaults inherit template format. Processing is implemented by REQ-PROC-01–08.

**REQ-CFG-05** Store identities separately from labels and view order. Repeated slots
retain identity across sorting, filtering, and count changes; never silently reassign
images when reducing a count. Prefer relative local references with explicit bases.

**REQ-CFG-06** Save the template definition used by a project. External edits must
not silently change existing projects. Explicit template updates/migrations need a
later defined workflow.

**REQ-CFG-08** Projects and templates are validated by current contents, not by exact
`project_schema_version` or `template_schema_version` matches. Both annotations are optional
positive integers preserved unchanged, including omission. New projects/examples
conventionally annotate 6; template examples annotate 4. An annotation never selects a
reader or bypasses structural/semantic checks. Concrete malformed properties must still
produce contextual errors. Application settings require `application_schema_version = 2`.
Project template entries contain `template` plus optional provenance only. Derive ID
and rule revision from the embedded `template_id`/`template_version`; optional provenance
`source`/`version` is informational and may be absent or differ. Keep it separate from
game-convention verification. No legacy support, migrations, aliases or deprecated forms.

**REQ-CFG-10** Use scoped ISC root names (`project_id`, `project_name`, `template_id`,
`template_version` and the scoped schema declarations) consistently in TOML/JSON/models.
Keep concise names in clearly scoped nested objects and preserve domain field IDs.
Standalone and embedded templates must use identical keys; `template` is the project
entry's saved-definition key. The final naming map is in configuration.md.

**REQ-CFG-09** Set display names are required, separate from stable IDs and template
fields. Creation chooses the first unused `Set N`; user-entered duplicates are allowed.
Independent renaming leaves IDs, filenames and assignments unchanged. Folders change only
where their pattern uses `{set_name}`; other policies retain their explicit behaviour.
Normal navigation shows display names; IDs are available through on-demand details.

**REQ-CFG-07** Text fields support required/optional values, regex and length
constraints, and omitted defaults. Required fields can remain unfilled during editing;
readiness issues do not prevent saving. Validate supplied defaults and invalid regexes.
Keep omitted values distinct from explicit empty strings and never alter entered text.
Template metadata is optional descriptive information, including optional free-text
`verification`, reference URLs and notes. Omitted verification remains unspecified;
content never determines template validity or readiness (declared types still validate).

## Pure core model and readiness

**REQ-CORE-01** Distinguish malformed structure, inconsistent references/definitions,
and valid incomplete editing state. Report stable issue codes with useful locations.
Preserve incomplete and inconsistent supported data through model/data round-trips;
an unresolved source path is not a nonexistent asset-ID reference.

**REQ-CORE-02** Generate stable slots using effective counts or template defaults.
Minimum cardinality counts assigned active slots at any indices, not only the first
N. Reductions removing assignments, explicit identifier edits or customised processing return
reviewable affected identities before mutation; explicit confirmation applies removal atomically.
Unassigned trailing slots containing only untouched generated defaults reduce without confirmation.

**REQ-CORE-03** Provide pure project/template registration, set/field/assignment/count/
folder editing and JSON-compatible serialization. Use saved embedded templates and explicit IDs.
No source existence checks, image decoding, network access or filesystem mutation in core.

**REQ-CORE-04** Preview destinations with exact field-ID, index/padding and extension
substitution. Folder patterns support set ID, `{set_name}` and applicable naming fields. Reject unsafe
or unsupported substitutions; do not evaluate Python formatting or expressions. Accept
explicit service-supplied format/extension resolutions, leaving unavailable information
unresolved without blocking unrelated previews. Only preserve behaviour is effective.

## Assets and missing sources (latest agreed policy)

**REQ-ASSET-01** Local file drops reference the original by default; do not duplicate
every local import. Browser image data/downloads require dependable local working
bytes in an organised project-managed asset directory. Original names are metadata,
not identity or destination names. Different files named `image.png` must coexist;
identical imported contents share a managed copy within a project. One asset can
serve multiple slots. Thumbnails are bounded disposable cache data, never originals.

**REQ-ASSET-02** Opening, editing, and saving do not require all referenced sources
to exist. Retain missing assignments, references, original names and known metadata;
later UI shows missing-source state and supports locate, replace, and searching a
selected folder. Missing exported copies are unresolved references too.

**REQ-ASSET-03** A URL is optional provenance, not a guaranteed recoverable original.
Opening a project never automatically redownloads missing sources. Evictable temporary
cache must not be the only dependable storage for saved browser assignments.

**REQ-ASSET-04** Cleanup never deletes external user files. Managed cleanup must
account for shared references and Undo. Optional per-set finalisation can rebind to
verified exported copies and remove redundant managed sources; ongoing use must not
depend on finalisation or on project closure. General cleanup/finalisation beyond the current per-export web-retention workflow remains deferred.

## Export and conflicts

**REQ-EXP-01** Initial export copies complete files, preserving bytes, metadata and
source files. Destination names come from templates/fields, not source names. A
renamed extension is not conversion. Exact metadata guarantees require filesystem
and packaging verification; do not promise untested platform behaviour.

**REQ-EXP-02** Validate a complete export plan before writes. Detect conflicts across
all sets sharing a destination. Skip identical existing outputs; distinguish differing
outputs and apply application collision preferences with batch review where needed.
Distinct slots targeting the same destination require explicit resolution, even if
sources happen to match. Never silently append counters to required filenames.

**REQ-EXP-03** Missing sources must not prevent unrelated sets exporting. Offer
explicit partial export of available images with clear omissions; incomplete exports
must never be reported complete.

**REQ-EXP-04** Account for Windows case-insensitivity, reserved/invalid names, trailing
dots/spaces, and traversal or other paths escaping the destination. Domain/path
resolution and a full export engine are not part of Stage 1.

## Image inspection and processing

**REQ-IMG-01** Minimum input targets: PNG, JPEG, WebP; recognise JPEG aliases such as
`.jfif`. Additional initial targets, subject to runtime verification: GIF, BMP, TIFF,
TGA, ICO, AVIF. Detect actual format from content. A target list is not a support claim.
Stage 3 records actual development decoder results; packaged availability remains
unestablished until release verification.

**REQ-IMG-02** Keep original bytes for unprocessed copying. Apply EXIF orientation
to preview/dimension interpretation. Detect animated, multipage, multiresolution
inputs, and identify the representative image used for preview. Copy complete files;
never silently flatten animation or select an export frame/page.

**REQ-IMG-03** Deferred: SVG, HEIC/HEIF, DDS; layer compositing, dedicated frame
extraction/animation editing and sprite-sheet assembly. Conversion/resize/crop are now
implemented under the authorized export extension. Future sheet export must
allow multiple slots to feed one output image without building sheet machinery now.

**REQ-IMG-04** Stage 3 explicitly validates only a representative: oriented static
image, first displayed animation frame (skip an APNG separate default image), first
TIFF page or largest ICO resolution where supported. Report actual content format,
bytes, display dimensions, transparency capability/nonopaque pixels, frame/page/
resolution information and the representative. Keep Pillow size protections and
clearly report corrupt/missing/oversized sources. Representative checks are not a
promise that all frames/pages satisfy requirements. Preview resizing never rewrites sources.

## Import and desktop interaction

**REQ-UI-01** Target drag sources: web browsers, Explorer, Q-Dir, FastStone. Handle
local paths, image data and downloadable image URLs as actually supplied. Never
assume a browser drop contains the original. Clearly reject unsupported page links
and inaccessible downloads. Verify real application compatibility during Stage 5.

**REQ-UI-02** Downloads and thumbnails run in the background. Occupied-slot
replacement supports Undo. Multiple-image drops fill available repeated-group slots
in order; report excess without silently displacing unrelated assignments.

**REQ-UI-03** Provide set navigation, dynamic naming forms, graphical empty slots
and previews, required/optional status and destination previews, repeat controls within
ranges, completion/validation feedback, grouping/search/missing-assigned-invalid
filters, adjustable thumbnails and compact views. Use lazy/virtualised display for
large collections and preserve assignment identities across view changes.

**REQ-UI-04** Revised Stage 3 delivers the first usable Qt workflow: new/open,
template registration, add/switch sets, naming/count/folder controls, graphical slots,
single local file browse/drop, background previews/validation, save/reopen and missing
source placeholders. Confirm occupied replacement/clear until Stage 4 Undo exists.
Reject multiple-file drops without ambiguous assignment. Browser import and export are now
delivered by REQ-UI-08 and the execution-order amendment below. Stage 4 completes/refines
editing; broader Stage 5 verifies external source compatibility. Stage numbering is unchanged.

**REQ-UI-05** The Stage 3 architecture refinement prioritises image previews: collapsed
project/set settings, compact toolbar/navigation, no large in-window application heading,
and small accessible Browse/Clear icon buttons. Preserve image metadata, folder drafts,
failed-save handling, stable assignments, missing-source tolerance and stale-worker
protection. Use descriptive template filenames and a distinct `portrait_stem` naming
field in the BGII Enhanced Edition example. Stage 4 remains not started.

**REQ-PERSIST-01** Save UTF-8 JSON with temporary-file publication and atomic replace
where supported; failures preserve the previous project file. Explicit file context
governs relative paths. Save As preserves reference meaning; reject unsupported managed
asset relocation before writing. Missing sources never gate opening/editing/saving.

**REQ-PERSIST-02** Preserve pending per-set folder mode/path edits by stable set ID
across navigation, including empty/invalid custom input, and restore useful validation
feedback. Save and Save As check all folder drafts before writing. Rejected/unfinished
edits abort the save without substituting a previous model value, retaining input and
dirty state and identifying each affected set/problem. Close/New/Open must honour a
failed Save and keep the current project open. Correcting a draft permits normal saving;
incomplete naming fields, unfilled slots and missing sources remain saveable.

## Architecture and examples

**REQ-ARCH-01** Intended desktop stack: PySide6/Qt Widgets, Pillow for inspection and
future processing. Core is Qt-independent; services perform I/O; desktop presents
and interacts. Image operations should be reusable from a Python web backend, but
do not build one. Browser migration needs a new UI and browser file workflows. No
elaborate plugin framework or speculative abstraction hierarchy.

**REQ-EX-01** Initial example targets: Baldur's Gate II portraits (small,
dimension-specific; original and Enhanced Edition templates must be distinct),
Wesnoth units (required/optional artwork,
repeated animation frames), SillyTavern expressions (named expressions/variants),
Dwarf Fortress (large-set UI fixture, not initially a complete game-ready graphics
exporter). Invented rules are not universal game requirements. Game configuration
files and ISC templates are different deliverables. No assets downloaded in Stage 1.

**REQ-EX-02** Limited early delivery brings practical template authoring forward from
Stage 7 for owner GUI evaluation: separate original/Enhanced BGII packs, a modest
Wesnoth workflow and SillyTavern expressions. Use primary documentary research with
URLs, access dates and edition/version scope; distinguish evidence, author defaults,
unresolved rules and target-application tests. Supply current-schema TOML and matching
embedded template projects with empty assignments or generated placeholders. Preserve synthetic
regression fixtures. Example authoring itself adds no schema/runtime/export/conversion/game integration;
Dwarf Fortress scale work and broader compatibility verification remain Stage 7.

## Final agreed Stage 3 refinements

**REQ-CFG-11** All descriptive template metadata/container is optional; verification
is arbitrary optional text with no artificial default or validity/readiness semantics.
Identity, rule revision and operational definition fields remain required; the template
schema revision annotation remains optional/informational.

**REQ-CORE-05** `{index}` retains sequential numbering independently of an optional
labelled text/integer `type_variable` definition. Both placeholders may occur in one
filename; its placeholder requires a definition, while unused definitions are allowed.
Apply existing field constraints. Store values by stable slot identity separately from assignments;
never fabricate sequential values. Optional literal defaults apply independently to initial
and newly added slots only; omitted defaults leave slots unfilled. Never refill existing,
cleared or loaded values during loading, form rebuilds or source refresh. Representable values
outside constraints remain editable/saveable, generate filenames
and advisory warnings; only missing/unusable values leave substitutions unresolved. Count
reduction reviews removal of images, explicit edits and customised processing for confirmation;
untouched generated defaults alone do not require confirmation. Increasing counts preserves existing data. Detect
conflicts by destination, not duplicate values alone; validate placeholder scope.

**REQ-CORE-06** Generate/display image types in template declaration order, then stable
internal index order. Labels/manual values never redefine identity or order. Folder-only
`{set_name}` resolves to display_name and is new-project default; `{set_id}` remains valid.
Reserve both names against fields. Validate each substituted display name as a single
Windows-safe component, without sanitization or separator interpretation. Renaming
updates only folder patterns using it; preserve explicit custom/root/other patterns.

**REQ-UI-06** Text/integer/choice and manual controls accept optional plain descriptions.
Display descriptions on demand via each image preview box's information button beside
Browse and Clear. Start collapsed, with wrapped multiline selectable/copyable text when
opened; no description controls in Set settings or empty help containers. Label-specific
feedback adjacent to fields explains required values,
actual/permitted lengths, full-match regex, choices and numeric bounds. Manual feedback
identifies type/slot; retain overall feedback too. Quantity remains Active slot counts.

**REQ-PERSIST-03** Persist independent project open/create/save and template-load folders
in application preferences, not projects/templates. Update on accepted selections only;
cancellation preserves them; missing directories fall back. Save As offers current path.
New and Save As present Overwrite/Rename/Cancel once, with native overwrite prompt disabled.
Rename retains the attempted filename on return; ordinary Save has no repeated prompt.
Publication failure/cancellation never replaces the active document, clears its dirty state
or damages existing files; existing folder-draft/unsaved-change guards remain in effect.

**REQ-CFG-12** Do not reject an otherwise valid template because its informational schema
revision differs or is omitted. Validate actual properties/types and domain rules, retaining
unsupported-property and invalid-definition errors. Present malformed-template feedback
with the document property location and problem, without dumping JSON Schema internals.
The application settings gate remains unchanged; project annotations now follow the same
content-based policy as templates (REQ-CFG-08, DEC-035).

**REQ-CFG-13** Both supported manual variable kinds (text/integer) accept optional literal
`default`, with ordinary field default type/definition checks. Apply independently on new
slot creation, including count increases, without numeric increments or identity/assignment
changes. Preserve edited/cleared values and omission on all noncreation paths. Defaulted
values retain count protection and destination-collision reporting; never silently rename
or renumber duplicate defaults. Automatic numbering remains unchanged.

**REQ-EXP-05 — Stage 6 non-regression requirement:** Manual identifier constraint violations
remain advisory. For example, entered integer 15 outside recommended bounds 1–12 still names
`frame-15.{ext}` and must not block export solely for that violation. Preserve unsafe-path,
Windows component/traversal and collision safeguards. This task records the requirement only;
no export implementation or changes to advisory validation/current preview behaviour.

**REQ-CFG-14** `{index}` and optional defined `{type_variable}` are independent filename
placeholders and may coexist. A referenced placeholder requires its definition; an unused
definition is allowed and keeps its controls/values/defaults. A usable value is needed only
when referenced. Missing definitions produce one contextual error naming type/correction,
without cascades.

**REQ-UI-07** Image types accept optional informational `description`. Display a shared
expandable wrapped multiline selectable/copyable information box near the type's preview
group, available during assignment/inspection. Avoid repeating long text for each slot;
omission produces no empty box. Description content never affects validation/readiness.

## Accepted browser-import / export scope amendment

**REQ-DESIGN-01** Require configuration/blocking checks only for correct interpretation or
safe operation; prefer inferred behaviour over redundant settings. Support manual authoring,
incomplete work and unconventional values. Use advisory feedback where operation remains
possible and document the concrete reason for restrictions that block it.

**REQ-UI-08** Accept one browser image via supplied encoded content, Windows file promise,
image data or remote source URL. Prefer its image source/content to a surrounding webpage.
Reject ambiguous multiple items. Local paths remain references. Acquire/inspect in background
with progress/cancellation, preserve old assignments on failure and discard stale results.
No credential/session integration. Record actual browser/version/payload evidence separately.

**REQ-EXP-06** Review selected-set or project scope with current source inspection and independently verified byte states,
showing every source/destination, warnings, conflicts and omissions before writes. Do not
blanket-block on unrelated sets or unused fields/variables. Dimension/transparency and
representable identifier constraints are advisory. Missing/unreadable sources, unresolved
needed substitutions, unsafe paths/aliases, unresolved claims and write failures block only
affected operations. Each review starts with Export available entries enabled; users may
disable it. This never resolves conflicts or authorises overwriting by itself.
Explicitly review partial exports and report written/identical/skipped/
omitted/failed/cancelled entries; never call partial results complete.

**REQ-EXP-07** Untouched operations copy complete encoded files; requested processing
generates and verifies actual encoding before safe publication. Never rename sources. Recheck source
and destination state before safe temporary-file publication. Skip identical bytes; differing
existing outputs use application review/skip/explicit replacement preferences. Duplicate
claims need one explicitly chosen writer even for identical sources. Verify actual containment
and protect local sources, project files and managed storage, including aliases/links. Cancel
between files, preserving accurate completed work and prior destinations on copy failure.

**REQ-ASSET-05** Project web-original retention is keep/archive/discard; per-set override
may also inherit. New projects default to archive; new sets inherit unless overridden.
Opening existing projects preserves their saved policies; an omitted preference uses archive
and is materialised on save. An explicit invalid value receives concrete feedback.
Apply only to managed web originals, per successful assignment
(including verified identical outputs), not project completion. Archive under the set's
`_originals`, or output-root `_originals` for root policy, with collision-safe names. An unchanged exported copy may serve as the retained original; avoid unnecessary duplicate
archive copies. Processed derivatives must retain a distinct original reference unless
explicit managed-web discard is selected. Never represent a derivative as untouched original.

**REQ-ASSET-06** Before managed removal, verify the exported/archive replacement, persist
new references successfully, and ensure no assignment/retained asset reference or affected
set policy still needs the source. Save failure retains working originals and reports
incomplete retention. Failed/skipped/omitted/cancelled assignments retain sources. Never
remove local user files; no general orphan cleanup. Missing exports/archives preserve
references, assignments/metadata and appear missing on reopen.

This amendment accepts Stage 3 at `0f8b49c`, brings the single-image browser part of Stage 5
forward with Stage 6, leaves Stage 4 whole/pending, and does not complete broader Stage 5.
It supersedes the earlier deferral of per-export retention and unused-definition rejection;
Undo/general orphan cleanup and broader external-app/bulk work remain deferred. The
processing extension below explicitly supersedes the earlier processing deferral.

**REQ-EXP-08** Retain compact review columns and provide selected-entry details with full
absolute source/destination paths from the reviewed plan, including output root, optional
set folder and filename. Allow text selection/copying and wrap/scroll long paths. Keep the
details synchronised with selection and actions. Explain unresolved destinations instead
of guessing a path. Clearly distinguish will-export, identical, choice-skipped, conflict
review and blocked/omitted entries. Archive paths are also available when applicable.

## Accepted export processing extension (DEC-037–038)

The owner accepts the browser/import/export baseline for this extension. Stage numbers
remain fixed and Stage 4 whole/pending. Verification is separate from owner acceptance.

**REQ-PROC-01** Resolve format and processing defaults through template, project, set and
image-type-in-set scope. Show effective format/origin and inheritance restoration. Preserve
optional current-format annotations, saved choices and missing-source work; no migrations.
**REQ-PROC-02** Support none/fit/crop-to-fill/pad with target recommendations or explicit
dimensions, no implicit stretching, optional upscaling, actual output sizes, LANCZOS and
RGB/RGBA background. PNG/JPEG/WebP/BMP encode through actual runtime capabilities.
**REQ-PROC-03** Per-slot normalized oriented-original crop: centred largest initial rect,
target aspect lock, free resize otherwise, inside/edge/corner interaction, reset/bounds.
Preview scaling never alters coordinates; different assignments reset only that slot crop.
**REQ-PROC-04** Original/output comparison in compact selected-slot editor; same recipe and
geometry for preview/export. Expensive work off-thread, bounded caches, cancellation and
generation/recipe/source-signature protection. No unnecessary full-resolution grid buffers.
**REQ-PROC-05** Process from untouched originals; keep byte copying for no-op operations.
Verify generated encoding/dimensions/digest, canonical converted suffix and resulting claims.
Keep original protection, collision/overwrite review, partial results and failure safety.
Recommendation violations stay advisory; genuine blockers affect only their operations.
**REQ-PROC-06** Multi-frame/page/resolution containers copy completely when unchanged. Pixel
processing needs explicit representative consent and identifies the static result; match
inspection's first displayed frame/page or largest ICO, including APNG default-poster handling.
**REQ-PROC-07** Retain straightforward metadata, including PNG prompt text, supported EXIF,
XMP and compatible ICC where practical; remove stale orientation/dimensions. Document actual
limits; no custom prompt mappings, sidecars or metadata UI. Keep complete original bytes.
**REQ-PROC-08** Distinct derivative/original references and visible retention actions. Archive
untouched managed originals by default; honor keep/discard, shared references and save-before-
removal per successful assignment. Local originals are never removed. Open target folder
opens an existing directory/ancestor without creating it. Update practical BMP/transparent
PNG examples, with researched requirements separate from author choices and untested game use.
**REQ-BG-01** Optional local automatic removal, unchecked per slot by default, before final
resize/pad/encoding. Manual crop defaults after removal; explicit crop-before is available
under REQ-PROC-16. Preserve originals and source alpha. Persist choice; compare output to
original. Disclose model terms/download/size/application storage before downloading. Reuse
session and bound cached results; inference off-thread with cooperative cancellation and
stale-result rejection. Missing dependency/model or failed inference must not substitute
untreated output silently. No cloud API, mask editor or replacement-background feature.

## Background-model extension (DEC-039)

**REQ-BG-02** Keep removal disabled; default omitted model selection to `inspyrenet-base`,
with explicit `u2netp` alternative. Active project/set/image-type-in-set settings and per-slot
model override inherit without changing assignments/crops or enabling removal. Persist
choices even when dependencies/models are unavailable and removal is disabled.
**REQ-BG-03** Use only the pinned Base ONNX artifact, fixed batch-one 1024 preprocessing,
full-resolution soft-mask reconstruction and existing-alpha multiplication. Never repeat
graph normalization, threshold edges or silently substitute another model/untreated pixels.
No claim of upstream dynamic-resolution or PyTorch parity without measurement.
**REQ-BG-04** Explicit disclosed/checksummed streamed model preparation only; no download
on loading/preview/export. Model-aware fingerprint/revision cache, at most one heavyweight removal
session, serialized cancellable inference and changed-file invalidation. Retain U²-NetP's
verified local rembg integration; optional runtime imports and direct numeric dependencies.
Separate mocked correctness tests from real local CPU timing/memory/quality evidence.

## Focused GUI / processing / export refinements (DEC-040)

**REQ-PROC-09** Opening processing loads only the original/crop editor, never inference.
Edits mark output stale; explicit Refresh output preview distinguishes Original, Current,
Stale, Processing and Unavailable/failed. Show valid cached output immediately. Give previews
most space; fit the entire cropped/processed output dynamically, without clipping. Preserve
verified crop persistence/application; no crop redesign. OK/Cancel close immediately with
transactional draft commit/discard, irrespective of preview success. Application-owned jobs
ignore closed/deleted receivers; no GUI-thread pool join. Explain pending kernel cancellation.
**REQ-PROC-10** In crop-after mode reuse full-oriented-image removal results across crop/resize/pad/encoding
variants and preview/export consumers. Bound memory and inference concurrency; reuse sessions
and completed/in-flight work when practical. One consumer's cancellation cannot invalidate
another's shared inference. Explicit crop-before uses its actual selected inputs (REQ-PROC-16);
no alternate-model preview substitute.
**REQ-BG-05** Optional removal Boolean inherits project → set → type-in-set → slot; omit to
inherit and retain explicit true/false. Default resolves false. Model selection follows the
same hierarchy and never enables removal. Opening controls/loading never writes redundant
overrides. Verify selected model preparation idempotently; valid means Already installed and
ready, no download. Missing/corrupt models need explicit disclosed installation/repair.
**REQ-EXP-09** Review generates zero pixel outputs: inspect only assigned source contents
inside selected scope; use lightweight cross-set destination claims, with unknown suffix
claims identified conservatively. Resolve recipes/final filenames and existing-file states.
Unchanged files can compare identical during review; processed existing identity is unknown
until execution. Authorize potential replacement before execution, without expanding it if
target/source changes. This supersedes pre-review processed-output hashes in REQ-PROC-05/DEC-037.
**REQ-EXP-10** Generate each processed output once per export operation, compare actual
bytes, skip identical and publish the same verified generated bytes atomically. Retain all
source/alias/link/collision/overwrite, cancellation, partial reporting and save-before-cleanup
safeguards. Image X/Y counts reviewed images including skipped/omitted/failed/cancelled;
identify type/filename and removal/model, geometry, encoding, writing activities. Use
indeterminate activity for unknown progress; separate archives/retention from image counts.
**REQ-EXP-11** Apply explicitly selected bulk Copy/Replace/Skip to eligible scope entries only;
reevaluate on every invocation, distinguish changed/already/excluded counts with reasons, leave
blocked, incompatible or duplicate writers visible, and permit subsequent individual edits.
Keep selected row/details and scrollbar positions; individual edits must not jump to column zero.
Guidance and full-path details wrap/scroll and support copying; partial export starts enabled.
**REQ-EXP-12** Resizable screen-constrained results show concise image counts and separated
Image X/Y reports with status, full destination, processing and errors. Scrollable read-only
text supports selection/Ctrl+A/Ctrl+C; Close/folder controls remain outside the report.
Preserve archive/retention diagnostics and existing outcome semantics.
**REQ-CORE-07** Persist generated-default provenance by stable slot identity; value equality
does not prove absence of editing. Merely rendering controls is not editing. Type-heading +
uses the same count-change operation as settings, shows added slots immediately and disables
at maximum. Reviewed reductions identify discarded data, cancel unchanged, confirm atomically,
preserve retained identities and never delete sources. Compact accessible secondary controls
prioritize previews. These are one authorized focused pass, not new numbered stages.

## Focused presentation supplement (DEC-041)

**REQ-UI-09** Fixed workspace toolbar Grouped/Compact preference belongs to the application,
not projects. Grouped starts each declared type on a separate row; Compact uses a continuous
width-responsive grid. Preserve template/slot order and type labels on cards. Reuse card and
preview objects when switching/reflowing; issue no inspection/inference/render requests.
Retain focus/selection and clamp scroll position to the new range where feasible. Keep type
descriptions, processing and + available without repeated compact-mode headers. Remove the
redundant type-row processing shortcut while retaining project/set/type/slot access.
**REQ-UI-10** Compact scrollable settings above comparable Original/crop and Processed output
panels; hiding settings releases all its layout space to both previews, not an empty frame.
Reopening shows existing values without draft changes or processing. Wrap/constrain long
labels and information, keep information selectable/copyable, and keep the dialog resizable
and initially screen-constrained. Use side-by-side panels where space permits, stacking on
narrow widths when needed. Each image fits its viewport with aspect preserved; update only
display transforms on resize/collapse/reflow, retaining cached/stale/processing states and
normalized crop coordinates. Keep crop handles usable. No schema/processing/data changes,
compatibility machinery or new layout framework; owner review remains pending.


## Processing controls and compact-card addition (DEC-042)

**REQ-UI-11** (updated by DEC-043) Every processing dropdown has a persistent conventional
label immediately beside it, with real rendered width/height, buddy and accessible name.
Keep labels readable/unclipped during resizing and ordinary Windows scaling; compact controls
must not collapse their labels. Short control/option tooltips explain choices, replacing the
superseded Processing help/description-box instruction. Preserve accurate None/Fit/Crop/Pad
and no-upscale explanations without changing image operations. Closed controls stay bounded;
popups allow full option text and deliberate keyboard/mouse/popup-wheel interaction.

**REQ-UI-12** Compact cards expose a small accessible + beside image actions, targeting their
own image type through the existing grouped count-change operation. Disable at maximum; add
immediately in declaration/type/index order, retaining existing assignments, identifiers, crops
and processing. Grouped controls and zero-slot toolbar addition remain unchanged. No separate
compact count state, schema change or implicit processing work. Pending owner review.

## Scope-specific processing configuration (DEC-043)

**REQ-UI-13** Fixed-scope Project processing defaults is visibly labelled beside its compact
settings button and works in an empty project. Set processing defaults and selected image-type
defaults clearly identify their target and require no assigned image or active type slot.
Only applicable shared format/geometry/encoding/removal/model/inheritance controls appear;
no crops, source/output previews, slot controls or first-slot dependency. Defaults editing
never inspects images or performs inference. Detached drafts commit only the intended scope
on OK; Cancel leaves the project unchanged. Existing optional preference fields/activation and
one effective resolver are reused; inherited fields remain inherited when another field changes.
Keep crop editing, original/output comparison and slot removal/model overrides in the individual
image editor, which cannot silently edit a shared defaults layer.

**REQ-UI-14** Apply the one ProcessingComboBox implementation to configuration choices:
project/set folders, retention, naming choices, layout preference and export collision/actions.
Closed wheel input, focused or not, must preserve values/settings/dirty state and do no processing;
scroll the containing panel where present. Keep intentional click/keyboard and open-popup
scrolling. Do not globally filter unrelated widgets; image-type navigation remains separate.
No schema changes, aliases, migration machinery or stage expansion.


## Image cards and export-result presentation (DEC-044)

**REQ-UI-15** Grouped/Compact cards show a small accessible crop icon exactly when saved slot
processing has a manual crop, independently of preview availability. Automatic crop resize
mode alone does not set it. Refresh immediately after edits without generating pixels.
DEC-045: the icon is a checkable show/hide button for the saved crop rectangle over the main
thumbnail. Show the outline by default for a new/reopened/changed crop; preserve an explicit
hide during same-card refresh/layout changes. It is a noninteractive visual guide, aligned
to the oriented thumbnail including letterboxing and device scaling. No edits, processing,
dirty state or persisted preference from toggling; a missing preview cannot show a guessed box.

**REQ-UI-16** Card feedback distinguishes oriented source properties from predicted output.
Use one pure geometry calculation shared with rendering, including integer crop bounds,
rounding, aspect-preserving modes and upscaling. Routine planned operations are neutral; show
remaining/unknown recommendation mismatches as advisory warnings. Fit/Crop may miss dimensions
or aspect without sufficient resolution/upscaling; Pad fixes canvas size without implying
content fills it. Removal is not evidence of transparent output; opaque encodings stay opaque.
Do not inspect, infer, encode or render solely to update status. Preserve source details and
expose fuller selectable/copyable prediction details. Keep metadata/status layout readable and
nonoverlapping. This display change does not change operational blocking rules.

**REQ-UI-17** Reuse the card Clear action contextually: occupied clears assignment with existing
confirmation and keeps the slot; empty removes only the last active index of that type if the
new count is at least minimum. Use index_origin/count/minimum, never intrinsic mandatory
indices. Disable empty nonremovable actions. Route removal through existing atomic reviewed
count reduction: untouched generated defaults do not require confirmation, edited identifiers
and slot processing do, with discarded data identified. Cancel preserves all state; confirmation
preserves retained identities/assignments/settings and source files in both layouts.

**REQ-EXP-13** Results begin X of Y reviewed images processed without errors. Count each reviewed
entry once, excluding archives/retention. Successful newly-written and verified-identical images
are distinct; both may be clean or successful with nonfatal warnings. Include only genuine
successes in X and explicitly count successful-warning images/warnings. Skipped/omitted/failed/
cancelled/unreported entries do not count as successes. Archive/retention failures stay explicit
and cannot be hidden by image-write success. Use structured outcomes and warning lists, not
report-text parsing. Green clean successes, amber actual nonfatal warnings, red errors/failures,
neutral skips/omissions/cancellations and routine processing information. Colour relevant
statuses/messages, not entire sections. Preserve per-image paths, filenames, processing,
errors and retention details in a wide resizable scrollable viewer with literal selectable/
copyable text (Ctrl+A/Ctrl+C), restrained separation and accessible Close/folder controls.


**REQ-PROC-11** Optional AI preprocessing enlarges its oriented source input 4× before removal
and output resizing. Manual crop defaults after AI, with optional before under REQ-PROC-16. Omission is disabled. Preserve normalized crops and 4× working
resolution, including restored removal masks. Existing allow_upscale is independent.

**REQ-PROC-12** Existing project/set/type/slot inheritance resolves ai_upscale/upscale_model;
model availability never gates persistence. Explicit preparation, pinned integrity, no implicit
download or substitute enhancement, bounded backend-specific tiling/resources/caches, cooperative cancellation and explicit
preview refresh apply. Review never infers; only confirmed export can process. See
super-resolution.md for selected limits, alpha policy and actual provenance.

**REQ-DEV-02** For GUI changes inspect the native application when useful to verify rendered
labels, layout and interaction. Tests supplement inspection; report unavailable inspection.

## Official Vulkan and incremental inspection supplement (DEC-048–049)

**REQ-PROC-13** Keep stable x4plus identity and ONNX CPU. Machine-local Auto (default),
Vulkan and CPU preferences select execution, not project processing semantics. Auto tries
prepared usable official Vulkan, otherwise reports CPU fallback nonmodally; explicit Vulkan
requires a clear CPU choice on failure. Never retry cancellation. Pin official executable,
model components, sizes/checksums and notices, distinguishing locally calculated hashes.
Explicit disclosed atomic preparation only; no preview/export installation. Isolated shell-free
hidden-console subprocesses must validate status/output/4× geometry, preserve alpha and final
ISC encoding, bound resources/concurrency/diagnostics and terminate/kill/reap on cancellation.
Backend-specific cache identity includes actual execution/build/precision/parameters; no CPU
pixels reported as Vulkan. Default pipeline: oriented original → AI → removal → crop → resize → encoding;
REQ-PROC-16 permits explicit manual crop before both optional AI stages.

**REQ-PROC-14** Processed previews require explicit Refresh output preview; confirmed export
is a separate explicit request. Never schedule output generation from assignment, dialog
opening, settings/model/crop edits, card refresh, set/layout switching or review open/cancel.
Exact valid cached outputs may display automatically. Original thumbnails/crop editing remain
independent. Preserve cancellation, coalescing and stale/closed-dialog guards. This explicitly
supersedes any earlier permission for automatic initial processed previews after assignment.

**REQ-IMG-05** Inspect only new/changed/genuinely missing results in routine source refresh.
Retain unchanged signatures/metadata, reuse thumbnails, coalesce shared pending requests.
Evicted disposable pixels do not invalidate metadata; reload only needed preview bytes.
No routine full-content hashing for unchanged thumbnails. Keep bounded caches, external-change
monitoring and project/reference/source freshness guards; explicit source refresh may recheck.

**REQ-EXP-14** Save and review open/cancel must not discard current or pending inspections or
increment source identity solely for that lifecycle. Deliver pending same-document results
safely while editing is locked. Reuse signature-current metadata in preparation; independently
verify content/state before writes. Retention invalidates only affected references. Review
still performs no inference/crop/resize/encoding. Cached display metadata never authorizes writes.

## AI dimensional limits and crop-order supplement (DEC-050)

**REQ-PROC-15** Limit AI-upscaled intermediate to 40,000,000 pixels inclusive, using actual
selected model scale (x4plus 4 means 16× pixel count), separate from final export dimensions.
Remove blanket 4096 input-side cap. Keep necessary backend-specific safeguards and dynamic
source/working-memory preflight. Dimensional eligibility never promises resource availability.

**REQ-PROC-16** Optional inherited crop_order after(default)/before at project/set/type/slot
scope moves only the manual crop across both independently optional AI stages. Preserve
EXIF-oriented source-space coordinates/framing, shared integer edge rounding and exactly-one
crop. After checks full-source AI size; before checks actual cropped input. No manual crop
means no practical effect. No automatic order/margins/expansion/new modes. Display adjacent
label, tooltips, inherit state and current predicted geometry/eligibility; changes never infer.

**REQ-EXP-15** Review known hard processing limits without inference/rendering and explain
blocked entries with dimensions/count/limit. Existing explicit partial policy may export other
available entries; preserve outcome distinctions, collisions, publication and source safety.
No silent processing disablement/order changes. Dynamic memory is checked at execution.

REQ-PROC-11/13's former fixed crop-after order is now the default, with REQ-PROC-16's explicit
before alternative. Actual-input cache identity retains upstream work for crop-after but
invalidates affected crop-before stages when pixels/size change. Strict explicit preview and
safe async cancellation remain. No legacy representations or migrations.

## Export reliability and processing-aware reporting (DEC-051)

**REQ-EXP-16** Protect the project file, all assigned source/original paths across all sets,
including missing active paths, and owned managed storage/aliases. Unassigned historical
external asset paths do not reserve destinations; do not delete their files to release paths.
Report category, full destination/conflict paths and relevant asset/slot. Reuse protection at
review/preflight/publication with narrow exact owned-derivative authorization, never exempting
retained originals or another asset. Recheck project/source/destination state before publication.

**REQ-EXP-17** Keep neutral source observations separate from inference-free predicted output
advisories and verified output findings. Use shared recipe/status/geometry; verify actual
encoded dimensions/format/alpha. Replace predictions with actual findings, remove corrected
source mismatches, retain genuine residual/unknown conformance and effective-resolution concerns.
Recommendations stay advisory. Actual outstanding findings determine warning totals/colours;
retain all outcome distinctions and separate retention diagnostics. See export.md.

## Public CPU artifact substitution (DEC-052)

**REQ-PROC-17** Use the pinned, interface-verified public FP32 x4plus ONNX artifact specified
in super-resolution.md. Existing explicit preparation must disclose immutable URL, size,
checksum, terms and storage before download; reuse valid installation and preserve files on
failure/cancellation. No execution-time acquisition/conversion or new dependency/selector.
Keep stable model identity, Vulkan and all existing pixel/order/resource/safety semantics.
Artifact-specific existing cache keys distinguish replacement results. Retain the verified
local ONNX backup independently of its development conversion environment. Comparative evidence
must distinguish publisher claims, actual inference/visual checks and mocked regressions.
