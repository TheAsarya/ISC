# Decision history

Status labels: **agreed** means required behaviour from architecture discussion;
**selected** means an implementation choice; **open** needs later resolution.
The requirements and stage register are canonical, not this history alone.

| Date | ID | Status | Decision |
| --- | --- | --- | --- |
| 2026-12-02 | DEC-001 | agreed | TOML authored settings/templates, JSON projects; stable IDs and saved template snapshots; project is an ongoing user collection, not necessarily a whole game. |
| 2026-12-02 | DEC-002 | agreed | PySide6/Qt Widgets desktop, Pillow intended; pure core, I/O services, separate UI; no backend/plugin framework now. |
| 2026-12-02 | DEC-003 | selected | Python 3.13.x, uv/local `.venv`, src layout, Hatchling, pytest/Ruff; GUI/imaging optional extras; JSON Schema Draft 2020-12 via jsonschema for structural checks. |
| 2026-12-02 | DEC-004 | agreed | Local originals referenced by default; browser working bytes are durable project-managed assets; deduplicate identical managed contents within a project. |
| 2026-12-02 | DEC-005 | selected | Content-addressed managed layout, independent asset IDs, slot tuple `(set_id, image_type_id, index)`, explicit folder variants and path bases; snapshot embedded in JSON. |
| 2026-12-02 | DEC-006 | agreed | Missing sources retain assignments/metadata and do not block opening/editing/saving; no automatic redownload; partial export must be explicit. |
| 2026-12-02 | DEC-007 | agreed | Copy-only initial export, project-owned output format default preserve; no template format/retention flags; inactive conversion fields reserve future preferences. |
| 2026-12-02 | DEC-008 | agreed | Cleanup respects shared references and Undo; optional per-set finalisation to verified exported copies; ongoing project usability independent of finalisation/closure. |
| 2026-12-02 | DEC-009 | project-version choice superseded by DEC-026 | Schema version 1 for initial contracts; numeric template versions follow documented compatibility convention; semantic validation deferred to Stage 2. |
| 2026-12-02 | DEC-010 | superseded by DEC-047 | No pre-existing licence. Owner must choose licensing; bootstrap adds none. |
| 2026-12-02 | DEC-011 | agreed | Owner architecture review accepts Stage 1 at `5f5ec92`; implement Stage 2 following the two requested additive schema refinements. This records review acceptance, not new baseline test evidence. |
| 2026-12-02 | DEC-012 | project compatibility wording superseded by DEC-026; template refinements retained | Keep schema version 1 for additive text constraints/optional default and verification metadata widening; preserve original snapshots/omissions. `required` defaults true; regex uses full-match, with exact text retained. Older readers may reject new properties. |
| 2026-12-02 | DEC-013 | agreed | Separate integrity errors from readiness; minimum completion counts assigned active slots anywhere. Ordinary occupied-slot reductions reject atomically and return affected identities; clear explicitly before retry. Inactive storage/Undo deferred. |
| 2026-12-02 | DEC-014 | selected | Explicit caller IDs, dataclasses, detached data codec and schema boundary; literal placeholder parser with exact dotted/hyphen IDs. Reserve `index`/`ext`/`set_id`; folder patterns support applicable fields plus set ID. |
| 2026-12-02 | DEC-015 | selected | Pure Windows lexical plans, conservative casefold collisions, explicit service format/extension assertions, JPEG alias preservation. No source probing, conversion or export execution; unresolved extensions remain visible per slot. |
| 2026-12-02 | DEC-016 | agreed | Owner accepts Stage 2 at `db70b6d` and amends Stage 3 to include services plus the first working Qt desktop. Stage 4 completes/refines editing (Undo/filtering/recovery/scale), Stage 5 handles downloads and verified external drops. Numbering is unchanged. |
| 2026-12-02 | DEC-017 | selected | UTF-8 atomic JSON save via sibling temporary file and replace; Save As rebases local/exported and output-root references. Reject cross-folder Save As whenever managed asset records exist until portable relocation is implemented. |
| 2026-12-02 | DEC-018 | selected | Pillow inspects only the representative: oriented static image, first displayed animation frame (skip APNG default), first TIFF page, largest ICO resolution. Transparency requirements refer to actual nonopaque pixels, separately reporting alpha capability. No claim that all frames/pages were decoded. |
| 2026-12-02 | DEC-019 | selected | Two Qt worker threads, generation/request checks and current-assignment lookup discard stale UI results. Disposable thumbnails use a 32 MiB in-memory LRU; stat fingerprints trigger source refresh. No Qt in inspection/storage/core. |
| 2026-12-02 | DEC-020 | selected | Managed bytes publish exclusively at SHA-256 paths after checked project-local directories; existing targets are hashed before reuse, and symlinks/reparse points are rejected. Originals remain referenced and untouched; clearing never deletes files. |
| 2026-12-02 | DEC-021 | selected | Use PySide6-Essentials for the Qt Widgets desktop extra, retaining Pillow as an imaging extra. The default `isc` entry point now launches the GUI; structural and lexical CLI tools remain separate. The original no-schema-change assumption is superseded by DEC-026; dependency/entry-point choices remain. |
| 2026-12-02 | DEC-022 | selected | Add the small `rfc3986-validator` dependency so jsonschema's declared URI format checks actually run before managed metadata is published. At that checkpoint shapes/version were unchanged (project format subsequently superseded by DEC-026); malformed URIs that previously slipped through an absent optional checker are now rejected. |
| 2026-12-02 | DEC-023 | selected | Ignore `*.json` by default throughout the checkout, except JSON under `src/isc/` and `examples/` for package contracts and synthetic examples. This supersedes relying on a `.isc.json` suffix to ignore personal projects; ordinary `.json` filenames are supported. Keep personal data outside the exception folders. Existing tracked files remain tracked, and separate user-data folder exclusions remain in effect. |

## Stage 3 folder-edit correction

**DEC-024 — selected, 2026-12-02:** Retain per-set raw folder mode/path drafts by
stable ID in the desktop layer. Validate every pending draft through existing core
path/edit rules before Save or Save As reaches persistence; show set-specific feedback
and propagate failure through Close/New/Open unsaved-change handling. No schema or
core/service contract changes. This corrects Stage 3's silent save of an older folder
value and loss of unfinished edits on navigation; Stage 3 remains implemented/pending
architecture review, and Stages 4–8 remain not started.

## Early practical-example amendment

**DEC-025 — agreed/selected, 2026-12-02:** The owner authorises a limited early
delivery of Stage 7's example-template authoring for current GUI evaluation, including
both original and Enhanced BGII portrait packs. Selected additional targets are the
Wesnoth 1.18.0 Spearman javelin artwork subset and SillyTavern 1.19.1 expression starter.
Primary-source guides distinguish documentary evidence, author defaults and untested
application compatibility. Keep `illustrative-unverified` metadata with explicit notes;
no schema/runtime expansion. Stage 3 remains implemented/pending owner GUI review;
Stage 4 is not started and Stage 7 is not complete. Dwarf Fortress scale work and
broader compatibility remain Stage 7 responsibilities.

## Stage 3 architecture refinement (field naming superseded by DEC-027)

**DEC-026 — agreed/selected, 2026-12-02:** Project schema 2 supersedes the project-v1
choice and compatibility wording in DEC-009/012 and the original no-schema-change
assumption in DEC-021. Required set `display_name` is independent of stable IDs and
fields; creation chooses the first unused `Set N`, and user labels can duplicate.
`TemplateEntry` contains only `snapshot` and optional `TemplateProvenance` with optional
`source`/`originating_version` strings. Snapshot ID/version alone control identity;
provenance may differ and does not verify game conventions. Remove the former redundant
outer ID/version/source fields and `snapshot_mismatch` check. All current fixtures are
rewritten to schema 2; no legacy reader, migrations, aliases or deprecated forms exist.

Descriptive template filenames replace generic names. The EE template's `portrait_stem`
field and template version 2.0.0 replace its previous filename field. Project/set
settings start collapsed, navigation uses display names, Rename is independent, IDs
are shown by an on-demand Details action, and compact toolbar/slot icon actions leave
space for previews. Image metadata and operational safeguards remain unchanged.
This is Stage 3, pending owner inspection; Stage 4 is not started. Earlier verification
records describe their historical checkpoints and are not current format instructions.

## Scoped ISC naming refinement (schema declarations superseded by DEC-028)

**DEC-027 — agreed/selected, 2026-12-02:** Supersede DEC-026's generic root header
names, project/template schema declarations, `snapshot` entry key and long provenance
version key. Current projects use `project_schema_version = 3`, `project_id`,
`project_name`; templates use `template_schema_version = 2`, `template_id`,
`template_version`; settings use `application_schema_version = 2`. A project entry has
`template` plus optional `provenance` with concise `source`/`version`. Nested IDs,
`display_name`, display labels and domain field IDs stay unchanged. These scoped
names are shared by models, TOML, JSON, schemas and UI references. The field map is in
configuration.md. No legacy readers, aliases, migrations or compatibility layers exist;
version numbers select only the current contracts. Values, filenames, saved definitions,
independent display names and operational safeguards retain their prior meaning.
Stage 3 remains implemented/pending owner review; Stage 4 is not started.

## Explicitly superseded storage proposals

The latest agreed policy supersedes these proposals; do not reintroduce them as defaults:

- Copying every local import into a project library: local originals are referenced.
- Source filenames as storage identity: distinct `image.png` files coexist; managed
  byte identity and independent asset IDs prevent name collisions.
- Browser bytes kept only in evictable temporary cache, or a URL alone treated as
  dependable storage: saved assignments require durable managed working bytes.
- Requiring originals to exist to save/open, dropping missing assignments, or
  automatically redownloading on open: references and known metadata survive absence.
- Automatic cleanup or source retention decided solely on project closure: ongoing
  collections remain usable; cleanup/finalisation need explicit later workflows.
- Exported copies assumed permanent/always present: a missing export is unresolved too.

## Unresolved questions and deferred details

- Owner licence choice resolved by DEC-047; target-application execution checks, patch-specific differences
  and broader game-specific workflows remain unresolved before game-ready claims.
  The limited examples now record their own documentary edition/version evidence.
- Template update/migration UI, support for multiple versions of one template ID in
  one project and inactive-slot recovery representation need later design/review.
  Stage 2 selects explicit caller IDs and the limited documented naming grammar;
  adding further syntax requires a new scope decision.
- Packaged codec availability and actual browser/Explorer/Q-Dir/FastStone drop payloads
  still need recorded tests. Stage 3 selects representative policy and records development
  decoder evidence separately; it does not establish packaged or external-app compatibility.
- Filesystem metadata preservation guarantees, portable output format/extension policy,
  collision review UX and path containment need export-stage verification.
- Managed cleanup/Undo retention and optional finalisation need explicit workflows.
  No retention duration or automatic deletion policy is selected here.
- SVG/HEIC/HEIF/DDS, conversion and other processing, sheet assembly and any web
  migration remain deferred without inventing extra numbered stages.

## Final Stage 3 refinements

**DEC-028 — agreed/selected, 2026-12-03:** Project schema 4/template schema 3 replace
DEC-027's declarations; its scoped naming remains authoritative. Application settings
stay schema 2. Make all descriptive template metadata optional, with arbitrary optional
verification text and no inserted default. Supersede DEC-012/025's status restrictions;
existing evidence notes remain factual, with no new game/codec compatibility claim.

Add optional per-type exclusive identifier selector (omitted=automatic); manual type_variable defines
label, text/integer kind, description and applicable constraints. Per-set manual_values
stores stable type/index/value records separately from assignments. No fabricated defaults.
WIP invalid values save and unresolve filenames. Extend DEC-013 count protection to entered
manual values; clear images and values explicitly before reduction. That checkpoint used mutually exclusive placeholders, superseded by DEC-031. Reuse existing validation;
duplicate values are allowed unless destinations conflict. Add descriptions/adjacent
labelled feedback, without a new editing framework or add/remove-slot workflow.

Supersede DEC-014's image-type-ID sorting with declaration order, stable internal indices.
Add reserved folder-only `{set_name}`, the new-project folder default; `{set_id}` remains.
Supersede DEC-026's assertion that every rename leaves destinations unchanged: renaming
now updates only explicit set_name patterns, never IDs/fields/assignments/filenames.
Display names are validated as one folder component without sanitizing or nesting.

Use QSettings-owned independent project/template dialog directories (injectable isolated
test stores). New/Save As use one explicit Overwrite/Rename/Cancel loop, suppressing native
duplicate prompts; ordinary Save remains direct. Keep atomic publication, folder drafts,
failed-save/current-document guards, missing-source tolerance and worker freshness.
Improve the existing Wesnoth example with authored descriptions, manual frame identifiers
and set_name staging folders, without expanding researched game requirements. Owner asked
to restore its experimental local three-character restriction to the researched default.
No migration/legacy readers or Stage 4 work. Stage 3 remains pending owner inspection.

Owner clarification, 2026-12-03: description text is collapsed by default and opened with
each image preview box's information button alongside Browse and Clear. No description
buttons/panels in Set settings. Each panel contains labelled naming-field help and any
applicable manual-variable help; validation feedback remains adjacent to editing controls.

## Content-based template validity

**DEC-029 — agreed/selected, 2026-12-03:** Owner requires template contents, rather than
version-number equality, to determine validity. Supersede DEC-027/028's exact template
schema-version admission gate only. `template_schema_version` is optional positive-integer
informational metadata, preserved verbatim or omitted without an artificial default.
Examples keep their authored value 3, but any positive revision is checked by the same
current content schema and semantic rules, standalone and embedded. Required identity,
rule revision and operational definitions stay required. Invalid properties/types/rules
still fail; annotations never permit unsupported syntax. No migrations, aliases or legacy
readers. Project schema 4/application schema 2 gates remain unchanged. Template registration
and CLI structural feedback name the document property/problem without JSON Schema dumps.
Stage 3 remains pending owner inspection; Stage 4 is not started.

## Optional literal defaults for manual variables

**DEC-030 — agreed/selected, 2026-12-03:** Extend the current manual text/integer contract
with optional `default`, validated through ordinary field-default semantics. Supersede
DEC-028's no-default capability; its prohibition on fabricated sequential values remains.
Creation of sets or additional active slots writes one independent literal per new slot,
never increments integers, and leaves slots unfilled if no default exists. No loading,
codec, GUI-rebuild, navigation or source-refresh fallback; preserve saved/edited/cleared
values and their identities/images. Existing count-protection and collisions apply even
to repeated defaults. Same schema/model/representation, no migrations or compatibility
machinery. Schema annotations remain informational; project/application gates remain 4/2.
The optional synthetic Badge demonstrates text `"01"`; Wesnoth intentionally omits defaults
so new slots still require distinct entered frame names rather than duplicate literals.

Record Stage 6 requirement REQ-EXP-05: manual constraints are advisory, so entered integer
15 outside recommended 1–12 must still produce `frame-15.{ext}` and cannot alone block export.
Unsafe paths/components and collisions remain protected. This task does not implement export
or change current validation/preview handling. Stage 3 stays pending owner review; later
stages are not started by this refinement.

## Independent placeholders and image-type descriptions

**DEC-031 — agreed/selected, 2026-12-03:** Remove the former exclusive selector directly,
with no aliases/readers/migrations. Optional type_variable presence defines editable slot
values. `{index}` and `{type_variable}` independently substitute and may coexist. An absent
referenced definition or unused definition produces one contextual error with a correction,
not per-slot/unknown-placeholder cascades. Default initialisation, stable identities,
assignments, count safeguards and collisions remain. Project schema is now 5; authored
examples annotate template content revision 4 (still optional/informational); application
schema remains 2. Replace all current examples/snapshots in place.

Representable entered values outside constraints retain filenames and advisory warnings.
The previous planner gate contradicted this requested behaviour; remove that inconsistent
gate without weakening constraint feedback/default-definition checks or path/collision
safeguards. Missing/unusable substitutions stay separate. REQ-EXP-05 remains mandatory
for Stage 6; no export execution is added.

Add optional description directly to image types. One expandable shared information box
per active type avoids repeating long text on every frame. Reuse plain wrapped selectable/
copyable help; no empty boxes or readiness effects. Existing per-card naming/variable
information buttons remain. Wesnoth 2.1.0 demonstrates the shared practical description.
Stage 3 remains pending owner inspection; Stage 4 is not started.

## Browser-import → named-export execution-order amendment

**DEC-032 — agreed/selected, 2026-12-03:** Owner accepts Stage 3 at `0f8b49c`. Bring Stage 5's
single-image browser-import subset forward alongside Stage 6 while retaining numbering and
leaving Stage 4 whole/pending. Broader Stage 5 compatibility/bulk work is not complete.
Delivered scope remains pending owner review after checks; no processing/conversion/Undo.
Supersede DEC-031's unused-definition rejection: optional unused variables retain controls,
values/defaults but impose a usable-value requirement only where their placeholder is used.
Adopt REQ-DESIGN-01 in canonical guidance: only necessary interpretation/safety restrictions
block; prefer inference and support authored/incomplete/unconventional work with advice.

Use existing managed SHA-256 storage for inspected browser bytes/downloads. Native Windows
file promises can also present temporary local URLs; interpret their supplied content/source
as managed imports rather than permanent path references. Preserve local file reference-only
behaviour, exact encoded bytes, available names/URLs in informational web_origins, and old
assignments until a fresh background result commits. HTTP(S)/data acquisition is bounded
and cancellable, with no browser session/authentication integration.

Project schema 6 requires web_original_retention (keep/archive/discard; original keep default superseded by DEC-034),
with per-set overrides also allowing inherit. Template content annotations remain optional
and informational at example revision 4; application settings contract remains 2. Assets
optionally identify managed web origin, origin-name/URL records and distinct original_reference
for future processing. No aliases, old formats or migrations. Current fixtures replaced.

Fresh-service export review covers selected scope while retaining cross-project claims.
Advisory dimensions/transparency/manual constraints do not block usable filenames. Identical
bytes skip without rewriting; differing destinations obey review/skip/explicit replacement.
Duplicate claims need one writer. Explicit partial reports every entry and archive action.
Copy2 sibling temporaries, exclusive new-file publication or explicit replace, immediate
source/target/link/containment/alias rechecks protect against tested failures. Practical
mode/timestamp preservation is recorded, not ACL/ADS/network-volume guarantees. No global
transaction against malicious last-instant namespace races is claimed.

Retain originals per successful assignment, including identical output. Keep preserves managed
storage; archive uses set-folder _originals/hash.extension with collision-safe review names;
discard rebinds to the verified normal byte copy. Save references atomically before specific
managed removal; shared/retained references and each set policy protect needed bytes. Save
failure keeps originals. Missing outputs/archives retain metadata/assignments on reopen.
No local source deletion or general orphan cleanup. A rare stale/cancelled import after
publication may conservatively leave unassigned managed bytes rather than risk shared data.

**DEC-033 — correction, 2026-12-03:** FileGroupDescriptor is a shared Windows shell
transport, not sufficient evidence of browser origin. A captured Q-Dir 7.83 local drag
combined a local URL with FileGroupDescriptorW and empty FileContents, and was rejected
by DEC-032's overly broad classifier. Preserve local URL priority in that case; browser
promise markers or descriptors with web source evidence still select managed imports.
No schema, retention, export or stage-scope change. Native payload capture and generated
Qt assignment regressions are distinguished in the browser/export verification record;
broader Q-Dir/FastStone compatibility remains incomplete.

**DEC-034 — agreed refinement, 2026-12-03:** Supersede DEC-032's new-project keep default
with archive for managed web originals. Existing saved policies remain authoritative; new
sets inherit, and all choices/successful-export/save/shared-reference safeguards remain.
New review dialogs initialise Export available entries checked; users can disable it.
That checkbox does not resolve collisions or authorise replacement. Keep compact columns
and add selected-entry complete copyable absolute path details with wrapping/scrolling,
including an archive when applicable. Unresolved entries explain the reviewed blocker.
No schema/format change, migrations, processing or new stage scope. Stage 6 remains
implemented / pending owner review; Stage 4 and broader Stage 5 scope are unchanged.

**DEC-035 — fourth refinement in DEC-034's pass, 2026-12-03:** Supersede project
exact-schema-number gating. Like template_schema_version, project_schema_version is an
optional positive-integer informational annotation, retained unchanged or left omitted.
New projects conventionally annotate 6. Every document uses the same current structural
contract regardless of annotation (including 3/6/999); concrete invalid contents still fail.
No legacy readers, aliases, alternative schema branches or migrations. Application settings
remain gated at 2. This changes acceptance of annotations, not supported document shapes.

**DEC-036 — defaultable preference correction, 2026-12-03:** Supersede the required
web_original_retention property in DEC-032. Omission uses the existing archive model default
and records it on save; explicit keep/archive/discard remains unchanged. Explicit invalid
values still receive contextual errors. The same current schema/model handles all documents;
no version dispatch, migration, alias or old-format branch. Use concise structural error
formatting for failed project opens and retain the current document. Retention execution
safeguards and pending owner-review status remain unchanged.

**DEC-037 — agreed export extension, 2026-12-03:** Owner accepts the browser/export baseline
for this work. Supersede project-only output-format restrictions and processing deferrals:
optional image-type formats plus active project/set/image-type-in-set overrides use the
existing preference objects. One service recipe drives output preview/review/export; core
owns resolution/naming and normalized geometry, desktop owns interaction. Keep no-op byte
copies, advisory recommendations and safe publication. Explicit representative consent is
required for static processing of containers. Preserve straightforward metadata with declared
limits, distinct original/derivative references and verified save/shared-retention safeguards.
Update practical examples in place. Stage 4 stays pending; processing is pending owner inspection.

**DEC-038 — selected optional local remover, 2026-12-03:** Pin rembg 2.0.88 CPU and explicit
U²-NetP, rather than inheriting rembg's default model or adding cloud services. MIT backend;
Apache-2.0 upstream model attribution with the author's separate dataset caution recorded
in background-removal.md. ISC licensing was undecided at this historical checkpoint (superseded by DEC-047). First-use model preparation is
disclosed/confirmed, application-level, checked and atomic; inference never auto-downloads.
Removal is off per slot by default, before geometry and encoding. Reuse session and bounded
compressed cache; unavailable/error/cancelled/stale results do not silently become untreated
exports. Real inference evidence is separate from network-independent mocked integration.
No mask editor, background-image replacement or animation editing.

**DEC-039 — selected extension, 2026-12-04:** Add only InSPyReNet Base ONNX v1.0.0 beside
existing U²-NetP. The owner's latest instruction supersedes both DEC-038's U²-NetP default
and the attachment's evaluation-only default: omitted selection now resolves to InSPyReNet;
removal remains off. Active project/set/type processing fields and independent optional slot
model selection inherit without source/crop changes. Use a small built-in descriptor registry,
model-specific sessions/masks and shared preparation/lifecycle/alpha/cache. Pin actual release
size/SHA-256; retain MIT upstream notices. No PyTorch/transparent-background runtime or
implicit downloads/fallback. Fixed 1024 input and align-corners reconstruction do not assert
parity with upstream dynamic-resolution/PyTorch. Keep one heavyweight CPU session, release on
switch, revalidate changed files and key bounded results by artifact/pre/post revision.
Actual private-input evaluation and measured resource costs are recorded separately; no
artwork is bundled or quality guarantee inferred. Existing stage numbers/status remain;
this focused extension is pending owner inspection after passing checks.

**DEC-040 — agreed focused refinements, 2026-12-04:** Crop persistence/application is owner-
verified; preserve it without redesign. Supersede DEC-037's pre-review generated output hash
and regeneration design, processing-dialog auto-inference/close joining, and count-default
protection rules in DEC-013/028/030. Review only scope sources/properties/filenames/claims;
processed existing identity is unknown. After confirmation generate once, compare actual
bytes and publish those same verified bytes, preserving prior-source/target state and
retention protections. Bulk actions remain eligibility/duplicate/overwrite constrained;
progress and copyable reports distinguish reviewed images from archives/retention.

Open only Original/crop independently; explicit output refresh, current/stale/failure states,
valid bounded cached thumbnails and larger whole-output fit. Application-owned original/output
workers close independently of widgets. Completed/in-flight full-image removal can be reused;
a cancelled consumer cannot invalidate another's inference. One heavyweight session/inference
remains serialized, no cropped inference or model approximation. InSPyReNet is still the default
selected model; removal defaults false but now inherits optional Booleans at all existing
scopes and slot. Explicit saved true/false is preserved; opening controls adds no overrides.
Preparation verifies installed weights idempotently; download/repair remains explicit and atomic.

`SlotValue.generated=true` records untouched literal initialization; every explicit edit/clear
is meaningful irrespective of equality and drops that marker. Review count removals before
mutation; confirmed application removes trailing records atomically, no file deletion. Retain
stable IDs; + and form counts share the same operation. Omitted provenance denotes an authored/
edited value, never equality-based inference or a legacy-format branch. Current schema shapes
are extended directly with no migrations/aliases. No stage renumbering or complete Stage 4
claim. Optional initial assignment inference is deliberately not implemented. Verification and
owner acceptance stay separate; this focused pass is pending owner inspection after checks.

**DEC-041 — selected presentation supplement, 2026-12-04:** Add fixed-toolbar Grouped/Compact
using application QSettings `workspace/image_layout`; keep declaration/slot order and reuse
existing cards/previews during width-driven reflow. Grouped retains type rows; Compact removes
those rows, with type description/+ on the toolbar and existing processing access. Inspection,
inference and preview generation are not layout work. Preserve focus and feasible scroll state.

Inspection found the additional type-heading processing button invoked _edit_type_processing
on the first index, duplicating the card's image-type-in-set entry point. Remove it; preserve
project/set/card/scope-selector controls and add View → Selected image type processing for the
selected toolbar type, including zero active slots. No repeated processing button above cards.

Refine DEC-040's presentation only: explicit scroll-area visibility removes collapsed settings
space; compact retained controls above comparable Original/crop and Processed output panels.
Move slot/model settings out of the output pane; share status/details below both. Wrap/bound
settings hints and copyable information. Expand both viewports and choose orientation using
available width/natural minimum hints. Resize/collapse only update Qt display transforms; keep
crop geometry, recipes, source assignments and worker/cache/export behavior. No schemas, data
migration, compatibility aliases or new layout framework. This limited layout delivery is not
full Stage 4 implementation and stays pending owner review after checks.


**DEC-042 — selected control refinements, 2026-12-04 (description-box and slot-scope UI superseded by DEC-043):** Extend DEC-041 with visible/buddy/
accessible labels on all processing dropdowns and one optional selectable/copyable Processing
help box in existing settings scrolling. Show complete selected strings, inherited/explicit
scope state and accurate engine behavior, especially no-upscale Fit/Crop versus exact Pad
canvas. Bound closed combos independently of long options; screen-bound full-text popups.
One desktop combo subclass forwards closed-wheel input to settings scrolling, regardless of
focus, while explicit popup, mouse and keyboard interaction remain Qt-native. No processing
semantics or persisted contract changes.

Add a Compact card + next to its actions, targeting that card's type through the existing
Grouped count operation; disable at maximum and retain type/index order/data. DEC-041's shared
Type/info/+ toolbar remains, including zero-slot access; per-card addition supplements it.
Grouped is unchanged. No new framework, schema, aliases, migration or Stage 4 completion.
Verification is separate from pending owner review: verification/processing-controls.md.


**DEC-043 — focused processing-configuration correction, 2026-12-04:** Supersede DEC-042's
configuration description-box requirement with short per-option tooltips and persistent,
conventional adjacent labels that receive real rendered layout space. Keep bounded dropdown
widths and existing authored image-type/field descriptions separate. Accessibility and
isVisible alone do not prove readable labels: check visible regions, wrap height/width and
adjacent geometry, including narrow windows and native Windows scaling.

Use the existing ProcessingComboBox for configuration dropdowns elsewhere: folders, retention,
naming choices, layout preference and reviewed export policy/actions. No global interception
of unrelated widgets; leave image-type navigation distinct. Closed wheel input scrolls parent
panels without changing focused selections/drafts/preferences; explicit popup/keyboard/mouse
selection remains native.

Supersede DEC-037/041/042's first-slot-based project/set/type editor and scope selector with
fixed-scope labelled defaults forms. Project works without sets/templates/slots/images; set
and type work without assigned images, and type may have zero active slots. Reuse shared dialog
controls/detached drafts and the existing effective resolver with optional scope contexts, not
sentinel slots or a second preference model. Defaults show their own explicit or inherited
fields and a scope-only effective summary. OK applies only the selected scope's format and
processing fields after freshness checks; Cancel applies none. Shared-default edits never
rewrite slot crops (superseding the old simultaneous target/crop adjustment in that workflow).
Individual-image editing retains only crop/preview and slot removal/model overrides. No
inference/inspection for defaults, schema/version changes, aliases or migration machinery.
Existing workers, explicit preview refresh, inheritance, round trips, count controls and export
safeguards remain. This is a focused supplement pending owner review, not Stage 4 completion.



**DEC-044 — agreed card/optional-slot/results refinement, 2026-12-05:** Add a saved-manual-crop
badge to both layouts, independent of previews; do not infer it from automatic resize mode.
Supersede source-only grid requirement feedback with source/output distinction and conservative
prediction. Extract exact pure geometry from the existing pixel operations and reuse it for
both execution and status; preserve rounding/upscaling/order and all operational blockers.
Routine processing is neutral, unresolved recommendations advisory, transparency unknown where
not established. Add optional selectable details, without rendering/inference for status.

Empty trailing slots above minimum may use the existing Clear action as Remove slot. Existing
atomic count reduction, generated-default provenance and meaningful-data confirmation remain
authoritative; occupied cards still clear assignments, retained slots stay stable, files stay
untouched. Correct card minimum height for wrapped metadata/status discovered during inspection.

Use review-scope outcome keys/statuses and structured warning lists for X of Y without-errors
counts, separating new writes, identical files, clean/warning successes and non-successes.
Archives/retention are auxiliary and their failures must remain explicit. Routine retention
information is separate from warnings. Apply restrained relevant-range colours with literal
QTextEdit/QTextCursor text, retaining plain copy/report structure and full diagnostics; no HTML
interpretation, elaborate headers or export pipeline redesign. No schemas, new framework,
compatibility machinery or stage expansion. This refinement remains pending owner review.


**DEC-045 — owner clarification, 2026-12-05:** Extend DEC-044's badge-only presentation: use the
crop icon as a button to optionally display the actual saved crop rectangle on the main preview.
Owner requires it shown by default when a crop is set. No direct editing/handles; preserve the
individual editor. New/reopened/changed crops show by default; same-crop refresh/layout switching
respects explicit hiding. Display on the existing oriented thumbnail with device-independent
centering; no preview means no fabricated outline. No processing, schema, persisted preference,
assignment/crop edits or new stage scope. Pending owner review after checks.


## DEC-046 — Optional native 4× AI preprocessing (2026-12-05)

Selected: RealESRGAN_x4plus official EMA weights → pinned dynamic ONNX opset 17, CPU only.
Oriented original → optional AI → optional removal → normalized manual crop → existing
resize/fit/crop/pad → encoding. Optional `ai_upscale` / `upscale_model` inherit at existing
project/set/type/slot scopes; omission means disabled, independent of `allow_upscale`.
No loading/saving gate depends on optional backend availability. Separate bounded caches,
sessions, shared inference gate, context tiling and cooperative cancellation preserve explicit
refresh/review boundaries. Geometry predictions multiply working size without inference.
Hosting is unresolved: explicit checksum-verified local ONNX installation, no invented URL,
external upload or runtime conversion. Provenance, resource/tile/alpha limits and actual
verification are in super-resolution.md and verification/super-resolution.md.

## DEC-047 — Owner-selected MIT licence (2026-12-05)

Supersedes DEC-010's unresolved owner decision and all current undecided-licence statements.
Owner explicitly authorizes MIT for ISC-owned code, Copyright (c) 2026 TheAsarya.
SPDX package metadata and built distributions include LICENSE and third-party notices.
BSD/MIT/Apache upstream/model notices remain separate; this does not relicense models,
dependencies, input/output artwork or establish every future distribution obligation.

## DEC-048 — Official optional Vulkan execution (2026-12-05)

Supersedes DEC-046's CPU-only execution limitation, not its stable model, CPU provenance or
pipeline/alpha semantics. Select independent official v0.2.0 Windows executable, not Upscayl;
explicit x4plus weights from the separate official 20220424 model archive. Local pins and
complete MIT/NCNN/libwebp notices recorded in vulkan.md; no binaries/weights redistributed.
All convolution parameters compared against the original EMA source, acknowledging FP16
rounding and different output pixels. External hidden-console subprocess initially, GPU0,
tile64, bounded resources/temp files/diagnostics, cancellation and validated 4× PNG contract.

Machine-local Auto/Vulkan/CPU leaves projects hardware independent. Auto prepared-GPU failure
reports CPU reason nonmodally; explicit Vulkan asks for operation-local CPU retry. Cancellation
never retries. Preparation is disclosed, verified, idempotent and atomic, never execution-time.
Both stage cache and final preview identity reflect actual backend/build/precision/parameters.
Real RX570 evidence and limitations are recorded separately from documentary research. No new
model, DirectML, native binding, plugin framework or Stage 4 scope.

## DEC-049 — Strict preview trigger and incremental inspection (2026-12-05)

Supersedes any earlier permission to generate initial processed previews on assignment.
Refresh output preview is the only preview-processing trigger; confirmed export remains its
own explicit request. Cached exact output may display; original thumbnails remain automatic.
Separate original-only work from renderer, retain safe async cancellation and stale guards.

Keep stat-signature metadata and bounded disposable thumbnails separately, coalesce shared
pending requests, reload evicted pixels without invalidating metadata. Save/review open/cancel
retain current/pending source results; export token is distinct from source generation.
Retention updates invalidate affected references only. Reusable inspection metadata never
replaces independent export content/state verification. Explicit source refresh may recheck.
No routine full-content hashing, persistence schema change or compatibility machinery.
Focused pass pending owner inspection; fixed stage numbering/status otherwise unchanged.

## DEC-050 — 40 MP intermediate and explicit manual crop order (2026-12-05)

Supersedes DEC-046/048's 16,777,216-pixel and blanket 4096-side guards; use exactly 40,000,000
AI intermediate pixels inclusive, model-scale aware, distinct from final canvas limits.
No verified technical need for a dimension-side cap in these tiled implementations; retain
backend tile/context/path/disk/time/memory and source decoder safeguards.

Supersedes fixed crop-after-only / DEC-040 no-cropped-inference instructions with optional
crop_order after(default)/before through existing project/set/type/slot inheritance. Before
processes the selected source region; after preserves full-image context for both AI stages.
Round normalized source edges once and map integers by scale for after, replacing separate
working-space rounding so both modes preserve the same source framing. Apply crop once.
No context margins, automatic switching, modes, models or migration machinery.

Shared pure geometry/eligibility informs cards/dialog/review and execution preflight. Block
known over-limit entries in review without inference; partial policy/outcome reporting and
filesystem safeguards remain. Source decoding memory still counts with crop-before; dynamic
resource checks repeat on execution. Order/actual pixel inputs determine cache identity;
strict explicit previews remain. Focused refinement pending owner inspection; stages unchanged.

## DEC-051 — Active destination protection and honest output reporting (2026-12-06)

Protect assigned sources/retained originals across all sets, missing active paths, project and
owned managed storage/aliases. Supersede treating every historical external asset path as reserved;
retain those records/files, with no pruning/deletion subsystem. Carry one exact owned-derivative
context through review/preflight/publication, excluding retained originals and other active assets.
Recheck reviewed project file as well as source/destination state; atomic publication limits remain.

Supersede implicit selected-row bulk intent from DEC-040 with explicit Bulk action + Apply. Every
invocation reevaluates eligibility and counts changed/already/excluded; duplicate writers still
need individual resolution. Preserve action-column scroll, row and synchronized details.

Separate neutral source observations, geometry/status predictions and actual encoded-output
findings. Supersede retaining source-only dimension complaints after corrected output. Preserve
unrelated/remaining/unknown/effective-resolution concerns and advisory conformance policy. Verify
encoded alpha using the existing output decode, without changing pipeline ordering or pixels.
Current spec export.md, actual evidence verification/export-reliability.md. No schema/compatibility
machinery, new stage or broader feature acceptance. Implemented / pending owner review after checks.

## DEC-052 — Default public FP32 ONNX, retained local backup (2026-12-07)

Supersede DEC-046's unresolved-hosting/local-only default with othytenk FP32 artifact at
immutable b20f3321199c8f4fd0a681642adcd3af86609c05, SHA-256
 ec90f9f71386729be0d7ffb324ac4c61a55f3539c8e7ff42ab57984952005ce9 (publisher/LFS,
independently verified). Existing descriptor/preparation/CPU tiling, small symbolic-batch check
and explicit download prompt suffice. New filename preserves old installed/local backup;
existing revision/hash identities prevent reuse mislabeled as new CPU results. No extra model
option, dependency, compatibility reader or conversion step. Vulkan artifacts/routing unchanged.

Both ONNX graphs' named weights/operations match; real small-image RGB/alpha/tile/removal
comparisons and visual checks support adoption with comparable measured timings, not a universal
quality/performance guarantee. BSD-3-Clause publisher/upstream attribution, exact pins, backup
location/restoration and limits are in super-resolution.md and verification/public-onnx.md.
Original conversion scripts remain, but the ONNX backup does not require that environment.
ICC-to-sRGB handling and the previously agreed cross-workflow reuse refactor remain deferred;
neither is performed. Fixed stage statuses unchanged; focused substitution pending owner review.
