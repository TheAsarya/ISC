# Architecture and implemented core boundary

The canonical behaviour is in [requirements](requirements.md); this document records
the implemented core, Stage 3 services and first desktop workflow. The single-image browser/export scope is now implemented below; the complete/refined
Stage 4 desktop workflow remains pending.

## Boundaries

| Package | Responsibility | Implemented contents |
| --- | --- | --- |
| `isc.core` | Project/template models, stable slots, naming, requirements validation, export planning | Typed dataclasses, codec, semantic issues, editing operations, slots, naming, recipe resolution, crop geometry and lexical plans |
| `isc.services` | External I/O and imaging adapters | Schema boundary, atomic project persistence/rebasing, local/managed references, Pillow inspection, bounded thumbnail cache, sample generator and lexical preview CLI; bounded web acquisition, reviewed export/retention, Pillow processing and optional local removal |
| `isc.desktop` | Qt Widgets presentation and user interaction | Project/set navigator, dynamic forms/counts/folders, local file slots, previews, validation, save/open and a two-worker Qt adapter |
| `isc.schemas` | Packaged structural contracts | Draft 2020-12 JSON Schemas |

Core must not depend on Qt or user-interface state. Services adapt external resources
to core concepts. Desktop coordinates interaction through those boundaries. Future
image operations must be callable without a desktop so a Python web backend could
reuse them. A browser interface would need different file access and import flows;
neither a backend nor browser implementation is in scope. No generic plugin system
or hierarchy is justified yet.

## Selected bootstrap design

Python 3.13.x, uv, `.venv`, src layout, Hatchling packaging, pytest and Ruff establish
a small reproducible base. Python's `tomllib` parses authored TOML; standard `json`
parses saved projects. `jsonschema` is the single structural validation engine.
Schemas ship as package resources and embed the template schema inside the project
schema, so installed validation requires neither checkout-relative paths nor network
schema fetching. Changes to template shape must update both the standalone schema
and embedded contract, with parity checked by tests. Optional extras declare PySide6
and Pillow without installing them for bootstrap/core checks.

The default `isc`/`python -m isc` entry point now launches the actual Qt desktop.
Imports are lazy so core-only installations can still use the separate CLI tools;
launching without extras reports the exact install command and exits unsuccessfully.
`isc-validate` loads one explicitly selected contract and validates structure only.
It does not evaluate patterns, generate slots, check cross-references, touch source
images, resolve destinations, or perform migrations. Tests validate actual fixture
data and reject malformed alternatives; they do not simulate future image services.

## Data flow and remaining execution boundary

Project persistence retains embedded templates and unresolved references. Core models derive
slots and a reviewable lexical plan. Services inspect images; services execute reviewed byte-preserving copy plans under the Stage 6 amendment. The desktop shows previews, readiness/integrity errors and
missing sources; export review/omissions/conflicts are described below. Background
work and bounded thumbnail cache keep the UI responsive. Managed assets are durable
project data, separate from disposable previews. Shared references and Undo constrain
cleanup. Export/finalisation must not invalidate an ongoing collection.

Managed-storage containment checks exist in Stage 3; export destination containment
and metadata preservation still require Stage 6 execution verification. Structural
schemas and lexical planning are not permission for filesystem writes.

## Stage 2 APIs and ownership

`core.models` contains dataclasses for templates, fields/choices, groups, image types,
cardinality, saved embedded templates, projects/sets, assets/references and slot identities.
Models assume the application boundary has checked JSON-compatible structure. They
are not a replacement structural validator. Templates and leaf records are frozen;
project/set collections are mutable. Do not edit them concurrently. No Qt, Pillow,
network client or filesystem service is imported by core.

`services.projects.parse_project/parse_template` reuse structural schema validation
then call pure `core.codec` conversion. `project_data` returns structurally validated,
detached data. `to_data` and the pure decoders do no I/O. They preserve array order,
omitted optional properties, all supported references/metadata/provenance, inactive
preferences and embedded templates. They neither enforce export readiness nor discard integrity
errors; callers must inspect `validate_project` before relying on references. Direct
dataclass construction and pure decoders are for structurally valid inputs; application
input must go through the service boundary. Stage 3 adds the separate file adapters below.

`core.validation.validate_template/validate_project` return structured `Issue` objects,
with `integrity` or `readiness` category and project/set/template/type/index/field
locations as applicable. Definitions/references, defaults, ranges and placeholders
are checked separately from actual source availability. Readiness does not gate saving.

`core.operations` provides `create_project`, `register_template`, `register_asset`
(metadata only), `add_set`, `update_field`, `assign_asset` (replace or clear using None),
`change_count`, `change_folder`, `update_manual_value` and `rename_set`. IDs are supplied by callers as schema-valid stable
identifiers, independently of display names. Operations return `EditResult.accepted`,
structured issues and affected slot IDs; rejected operations leave state unchanged.
Invalid entered field values may be retained as readiness issues. Embedded template registration
rejects an already registered ID; it never implements an implicit template migration.

`core.slots.generate_slots` uses explicit counts or embedded template defaults, in stable
template declaration order, then stable internal index order. `core.planning.build_plan(project, extensions)` sorts sets
by ID, retains root separately, lists every active slot, references and relative
previews, reports assignment completion and detects lexical collisions. Entries with
unresolved data remain present; unusable template references/counts produce explicit
issues rather than guessed slots. `lexically_ready` means only that this entry has an
asset ID, resolved relative destination and no applicable issues. Inspect plan-wide
issues as well; future execution must independently inspect all sources/outputs.

```python
from isc.core.models import PathReference, TemplateProvenance
from isc.core.operations import create_project, register_template, add_set, update_field
from isc.core.validation import validate_project
from isc.services.contracts import load_document
from isc.services.projects import parse_template, project_data
from pathlib import Path

project = create_project("my-project", "Ongoing collection", PathReference("project", "../exports"))
template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
provenance = TemplateProvenance(source="examples/synthetic_pack.toml")
assert register_template(project, template, provenance).accepted
assert add_set(project, "character-001", template.template_id).accepted
assert update_field(project, "character-001", "name", "Example").accepted
issues = validate_project(project)  # Empty required artwork is readiness, not corruption.
data = project_data(project)  # JSON-compatible, no file is written.
```

The preview CLI reads only the explicitly requested configuration. It never follows
embedded template source locators, probes asset paths or treats known metadata as fresh inspection.

## Issue codes

Codes are stable caller-facing identifiers; message wording may improve. Locations
identify project/set/template/image-type/index/field where relevant, while messages
name other offending references. More than one issue may describe a single input.

| Category | Codes |
| --- | --- |
| Identity/reference integrity | `duplicate_id`, `unknown_template`, `unknown_asset`, `unknown_image_type`, `unknown_field`, `duplicate_assignment`, `inactive_assignment`, `invalid_reference_base`, `invalid_output_root` |
| Template/count integrity | `reserved_field_id`, `invalid_field_range`, `invalid_regex`, `invalid_default`, `unknown_group`, `group_cycle`, `invalid_cardinality`, `invalid_filename_pattern`, `invalid_template_path`, `invalid_count`, `invalid_folder_pattern` |
| Editing/readiness | `invalid_display_name`, `missing_field`, `invalid_field`, `incomplete_image_type`, `invalid_set_folder`, `unassigned_slot`, `unresolved_extension`, `unresolved_naming_value`, `invalid_naming_pattern`, `invalid_destination`, `destination_collision` |
| Rejected operations | `invalid_edit_target`, `inactive_slot`, `occupied_count_reduction`, plus applicable reference/count/folder codes above |

Rejected-edit issues describe an invalid requested operation, not a mutation of the
stored project's validity. Core never manufactures source-availability issues; Stage 3
inspection adapters add `source_missing`, `source_unreadable`, `source_oversized`,
`source_unsupported`, `source_changed`, `image_width`, `image_height` and
`image_transparency` readiness issues at each applicable slot.

## Stage 3 service and desktop APIs

`Project` uses optional informational `project_schema_version`, `project_id` and `project_name`.
Creation conventionally annotates 6; decoding retains supplied annotations or omission.
`TemplateEntry(template, provenance=None)` replaces the former
redundant wrapper; every lookup uses `entry.template.template_id`, and version is read from the
embedded template too. `TemplateProvenance(source=None, version=None)` is optional
informational data with no version-match or game-verification semantics. Codec output
contains only these current fields. No aliases, legacy formats or migrations exist.

`SetInstance.display_name` is a required independent label. `add_set` chooses the first
unused `Set N`; `rename_set` allows duplicates and preserves IDs, fields and assignments.
Filename generation never reads this label; folder patterns read it only through explicit `{set_name}`. The desktop Rename dialog
rejects blank input explicitly; it never silently saves a substituted value.

Project/set settings start collapsed, the toolbar/navigation are compact, and there
is no large in-window application heading. Slot Browse/Clear are keyboard-focusable
icon buttons with accessible names and tooltips; clearing still confirms and never
deletes sources. Image metadata/inspection are unchanged. IDs are hidden in normal
navigation and shown by **View → Set details**. Returning to a set with an invalid
folder draft expands its settings for feedback.

- `services.persistence`: `ProjectDocument` binds the model to a saved-file directory;
  `load_project`, `save_project`, `reference_path` and `path_reference` provide UTF-8
  JSON, same-directory temporary publication, atomic replacement and Save As rebasing.
  Load/save never probe image existence or follow external template locators.
- `services.assets`: `prepare_local_asset` and transactional `assign_local_image`
  reference original files and reuse the asset for the same lexical local path. IDs
  use UUIDs independently of basenames. Only a selected directory is rejected; missing
  paths can remain as unresolved references. No original is copied, moved or rewritten.
- `services.managed`: `import_bytes`/`import_managed_file` publish original encoded
  bytes into checked `assets/sha256/<digest>` paths. Directory links/reparse points
  and nonregular targets are rejected, existing content is hashed before reuse, and
  no-overwrite publication uses Windows rename or POSIX hard linking. Candidate model
  metadata is structurally validated before writes and committed only after success.
- `services.imaging`: `inspect_image` returns immutable metadata plus bounded-size PNG
  preview bytes, with `image_issues` applying per-slot requirements and a trustworthy
  `ExtensionResolution` only on successful current decoding. No Qt imports or source
  mutation. Only the representative is explicitly validated; complete-file export
  remains unchanged/future.
- `services.thumbnails.PreviewCache`: thread-safe 32 MiB LRU keyed by source stat
  fingerprints (path/device/inode/size/mtime/ctime). It conservatively accounts for
  encoded bytes plus decoded thumbnail footprint, evicts oldest entries and invalidates
  stale sources. It never substitutes for originals or writes persistent previews.

The desktop owns the model on the GUI thread. `InspectionTask` runs only service work
on a two-thread `QThreadPool`, delivering results through queued Qt signals. Project
generation, request serial, current source signature and current assignment checks
reject stale results. Workers return bytes/metadata; only the GUI creates `QImage`/
`QPixmap` or updates widgets. Closing cancels queued work and waits for active decodes
so their handles are released. Source signatures are polled every two seconds and
can be refreshed explicitly. Identical-stat changes are not cryptographically detected;
export will need fresh verification. Large-set virtualisation and scheduling refinements
are explicitly Stage 4 work, not claimed by this first grid.

Single-image slot drops now use the MIME interpretation and background acquisition path
below. Bulk assignment and broader Q-Dir/FastStone compatibility remain outside the delivered
subset. Replacement still confirms until Stage 4 Undo is implemented.

Pending set-folder input lives in a small desktop-only dictionary keyed by stable set
ID, retaining raw mode/path values across form rebuilds. Existing core path checks and
`change_folder` accept or reject the draft; rejected text never replaces the model's
folder policy. Both save paths check all drafts before persistence. Failed saves retain
the current document, dirty state and input, including during Close/New/Open prompts.
Replacing the document after a successful open/new (or explicit discard) resets drafts.
This Stage 3 correction adds neither a general editing framework nor a persisted draft schema.

## Early practical example authoring

The limited scope amendment in [the stage register](stages.md) supplies four data-only
packs under `examples/`: separate BGII original/Enhanced recipes, Wesnoth's pinned
Spearman javelin artwork subset and SillyTavern's pinned expression starter. Each
sample embeds its authored template unchanged. Documentary rules that the existing
schema cannot represent (encoding/bit depth/DPI, WML timing and classifier settings)
remain explicit guide limitations, not new validators or runtime branches. No game
specific behaviour enters core/services/desktop. Broader compatibility and scale
remain later work.

The naming refinement uses the same scoped field names directly in model dataclasses
and serialized documents; the generic codec adds no key aliases. Template models use
`template_schema_version`, `template_id` and `template_version`, while nested IDs stay
concise. TemplateEntry stores `template` and optional provenance (`source`/`version`).
The packaged template schema is embedded unchanged in the project contract. See the
[final naming map](configuration.md#final-naming-map). No behaviour or Stage 4 scope changes.

## Final Stage 3 editing refinements

`TypeVariable` adapts to existing field-definition/value semantics; no parallel structural
validator is introduced. Optional `ImageType.type_variable` defines an editable per-slot identifier.
`{index}` independently provides sequential numbering; both placeholders may coexist. Optional `SetInstance.manual_values`
contains `SlotValue(image_type_id, index, value)` independently of `Assignment`.
`update_manual_value` accepts WIP primitive values without changing assignment/identity.
Count edits review assigned images, explicit identifier edits and customised processing,
listing affected slots before confirmed atomic removal. Untouched generated defaults do not block. Plans
unresolve missing/unusable substitutions; representable constraint violations retain
filenames and advisory `manual_constraint` warnings. Ordering follows template
arrays then internal indices, while sets still sort by stable ID in lexical plans.

Desktop manual controls use editable text for WIP preservation, parsing integer controls
only when the whole input is numeric. Description panels use selectable plain QLabel text, toggled by a keyboard-accessible
information button in the slot header beside Browse/Clear. Panels start collapsed,
include labelled naming-field/applicable manual-variable help, and are absent from
Set settings; toggling help changes no model state. Per-field validation stays adjacent;
field issues are presented both locally and globally. Metadata dataclasses/properties
are optional descriptive values, never operating-policy switches.

`desktop.preferences.DialogDirectories` wraps injectable QSettings; it owns independent
project/template directories. Tests use temporary INI stores instead of the owner's
preferences. The desktop shares one destination-selection loop between New and Save As,
with native overwrite prompts suppressed and explicit Overwrite/Rename/Cancel. Persistence
still owns atomic publication and rebasing; the active document changes only on success.
Folder drafts and stale-worker protection retain their existing mechanisms.

The current project/template content contracts replace prior property representations, without
migrations or aliases. Application TOML stays schema 2; dialog folders are QSettings data.
`{set_name}` is an explicit folder built-in and the new-project default; it validates
as one component before substitution. Filename semantics do not gain that placeholder.
See configuration.md for exact data and placeholder scope. Stage 4 is not started.

## Content-based template validation

The single packaged JSON Schema checks the current template structure regardless of
its optional `template_schema_version` annotation. The annotation is an optional positive
integer in the dataclass and codec, retained without selecting a schema or normalizing
to the examples' conventional 4. The same schema is embedded in the project contract;
loading/saving a project preserves the annotation or its omission. Core template/domain
validation remains unchanged and independent of that number. This is not a legacy reader
or alternate-model branch: superseded keys remain unsupported. Project validation now uses
the same content-based rule: its optional positive-integer annotation is modelled as None
when omitted and retained verbatim otherwise. No schema dispatch occurs. Only the application
settings exact-number gate remains. `services.contracts.describe_validation_error` presents schema-engine
errors as document locations/problems in template registration and the validation CLI,
without adding structural validation logic or displaying the internal schema dump.

## Literal defaults for manual identifiers

`TypeVariable.default` is an optional string/integer matching its kind. `as_field` supplies
it to the existing ordinary-field definition checker, avoiding parallel validation rules.
The shared standalone/embedded schema accepts the optional kind-specific property; generic
codecs preserve the default and materialised values without initialising anything.

`core.operations` materialises defaults only in `add_set` and in newly created internal
indices during `change_count`, through a small private literal-value helper. Every new
slot receives the same literal; no index-derived increment. Existing values are never
replaced, including absent/explicitly cleared values on already active slots. Core stores
these values in the existing `manual_values` records independently of image assignments.
The desktop simply renders stored values, so no GUI-default fallback or refresh-time
initialisation is added. Count-reduction guards/collision planning remain unchanged.

Stage 6 must treat manual constraint warnings as advisory: entered 15 outside recommended
1–12 still resolves `frame-15.{ext}` and cannot alone prevent export. Unsafe components,
traversal and destination collisions remain blockers. The reviewed export service now honours
this requirement; constraint checks/default-definition checks remain in place.

## Browser import and reviewed byte-preserving export

Stage 3 is accepted. `desktop.drops` interprets actual Qt MIME transports, including Windows
browser file promises that also masquerade as temporary local URLs. It distinguishes durable
local references from browser content/source URLs. A generic Windows FileGroupDescriptor
is also used by file managers and does not alone identify a browser import: local URLs
remain references unless browser-promise/source evidence identifies the web transport.
`services.web_import` performs bounded
HTTP(S)/data acquisition, content inspection and existing managed-service publication on
worker threads. It returns detached metadata; the GUI commits only when generation/request/
assignment still matches. Original assignments survive all failures. `web_origins` records
multiple supplied names/URLs when identical contents share storage/identity. No browser session
or credentials are accessed. A rare cancellation/switch after publication may leave verified
unassigned managed bytes; they are conservatively retained, not blindly deleted.

`core.planning` remains pure lexical naming and now retains `set_folder` for archive placement.
Unused type_variable definitions no longer impose naming requirements. `services.exporting`
clones a saved document, obtains signature-current source inspection, derives extension resolutions, hashes byte
states and prepares scope review including cross-project destination claims. GUI progress/
review runs around background service calls. The GUI is locked during export; project switches/
close must wait/cancel rather than abandon an operation. Accepted edits/folder drafts are saved
before preparation. Initial review itself creates no output files/directories.

Services recheck identity/content state and containment/alias protection, copy2 into sibling
temporary files and publish new files exclusively or replace differing files explicitly.
Completed outcomes and archive outcomes are retained across cancellation. Metadata guarantees
are copy2's practical mode/timestamp behaviour, not ACL/ownership/ADS/resource-fork guarantees.
The implementation rejects destination links/reparse components and source/project/hardlink
aliases; it does not claim transactions against malicious cross-process namespace replacement
between the last checks and OS publication. Network/cloud filesystems require separate testing.

Retention clones/rebinds successful assignments to verified exported/archive references,
splits shared asset references where policies differ, persists the candidate atomically,
then removes only specific verified managed sources no longer referenced. Explicitly retained
asset/original references and skipped/failed/shared assignments protect bytes. Project-save
failure retains sources and reports incomplete retention. No general orphan-cleanup service
or processing pipeline is introduced. Existing `original_reference` is reserved for distinct
original/output lifetimes and is preserved; current processing uses those distinct references.

`desktop.export_dialog` reviews rows/actions/partial scope; the application collision preference
is persisted in QSettings. New/Save/Close guards, folder drafts and worker freshness remain.
Stage 4 stays whole/pending; this is the authorised Stage 5 subset alongside Stage 6, pending
owner review rather than full Stage 5 compatibility acceptance.

Export review retains compact columns and uses selected-row read-only wrapped/scrollable
text areas for full copyable source/destination/archive paths supplied by the prepared
service review. It does not recompute or guess unresolved paths. Row actions update the
will-export/skipped/blocked status and details together. Each dialog initialises partial
export enabled; conflict/duplicate-claim/explicit-replacement gates remain independent.
New Project models default to archive; add_set leaves the retention override absent so
the effective policy inherits. Codecs retain every explicit saved policy; no schema or
compatibility branch is introduced. Existing save-before-removal safeguards are unchanged.
The retention preference is optional in the current structural contract; ordinary model
construction supplies archive when absent, and serialization records the effective value.
Project-open structural errors use the existing concise property/error formatter, preserving
the active project on failure instead of displaying the schema-engine dump.

## Processing extension

`core.processing` resolves pure effective recipes and normalized crop geometry. Image types
declare optional formats. Core planning accepts slot-specific output resolutions so shared
originals can have different encodings without identity changes. Structural schemas remain
the sole shape validator; crop sum/bounds and duplicate records are semantic integrity checks.

`services.processing` is Qt-independent and shared by explicit output preview and execution.
It orients once, removes background optionally, crops, resizes/pads and encodes/verifies.
Review resolves recipes/metadata and records source/destination states without pixel generation.
Execution generates once, compares generated bytes and publishes that same verified payload
through sibling temporaries; no reviewed processed-output digest exists. Derived results and
removal results have bounded compressed caches; optional removal retains one CPU session (DEC-046 adds a separate SR session).
`services.background` never downloads from inference: its explicit preparation service
downloads/checks/atomically publishes the selected model outside projects.

`desktop.processing_dialog` owns a detached draft, selected-slot comparison and progress.
`CropCanvas` displays a thumbnail with normalized geometry referenced to oriented source
dimensions. Generation/cancellation/signature checks reject stale previews. Slot/model
initialisation never reapplies crop edits or removal defaults on refresh. MainWindow applies
accepted drafts only to the same project/assignment generation, preserving fresh metadata.

Retention binds derivatives separately from original references. Managed archive moves
dependency to verified untouched archives; keep retains working bytes, discard omits the
original only after output verification and project save. Shared retained references still
protect managed content. An original-discarded derivative is identified and cannot be fed
back through processing implicitly. No generic plugin system, backend server, Undo framework,
mask editor or cloud integration is introduced. Exact current data/limits: processing.md.

## Two-model background-removal extension

`services.background_models` contains two immutable descriptors and model-specific session,
preprocessing and full-resolution mask inference functions; no external plugin/adapters.
`services.background` owns explicit preparation, streamed integrity checks, unchanged-file
verification reuse, one serialized CPU session, bounded cross-model compressed cache,
cancellation/errors and shared alpha composition. InSPyReNet imports only numpy/ORT/Pillow;
U²-NetP retains the lazy rembg LocalSession that prevents automatic model downloading.
Model IDs in pure effective recipes resolve project/set/type then slot override. Default
is InSPyReNet, independent of the still-disabled removal choice. Artifact identity/checksum
and pre/postprocessing revision are part of session/result keys. Switching releases the old
session; cancellation while queued or after ONNX returns rejects obsolete results. Desktop
uses the existing async/detached-draft lifecycle and selected-model download consent.
See background-removal.md for the exact contract, terms, optional setup and measured limits.

## Responsive processing and reviewed execution (DEC-040)

`desktop.processing_dialog.ProcessingJobs` owns one original-load worker and one output/
preparation worker at application lifetime, not a dialog. Original decoding is therefore
independent of a busy inference consumer. Tasks carry detached recipes/source/signature/serial and emit
bytes/metadata. Closing cancels that consumer and immediately commits/discards its settings;
no waitForDone or widget-owned worker pool. QObject receivers reject late/stale deliveries,
and finished job signals are released on the GUI thread. Original load is independent of
explicit processed output. The fit preview uses its available content rectangle and preserves
all output edges; controls/settings are compact/collapsible and screen-constrained.

`services.processing.OutputPreviewCache` keeps up to eight / 32 MiB encoded thumbnails keyed
by source stat identity, complete recipe and model artifact/revision. Shared removal remains
keyed by complete oriented pixels + model identity/revision, independent of geometry/encoding.
One serialized inference completes/cache-publishes once begun; a cancelled consumer cannot use
its result for downstream work, but queued consumers can reuse that completed shared result.
This avoids per-consumer invalidation of common work without adding a scheduler/framework.
Sessions remain bounded to one heavyweight model. No implicit downloads or substitute model.

Review reuses signature-current metadata or calls property-only `inspect_image(preview_edge=0)` for relevant missing/changed assets: no
preview crop/resize/encoding. Out-of-scope claims use stored definitions/metadata; uncertain
suffix claims remain explicit. Existing processed destinations have identity unknown. After
confirmation execution checks source/target state, generates once, hashes actual bytes,
compares, then safely publishes the same buffer or skips identical. Required target changes
abort rather than expanding authorization. Original archive/retention protections are unchanged.

The existing count operation first returns affected identities without mutation; explicit
confirmed application uses that same path. GUI confirms detailed discarded assignments/values/
processing and rechecks the instance against its reviewed snapshot. `SlotValue.generated=True`
marks untouched literal initialization; every explicit edit/clear removes that marker, even
if the value equals its original default. + and count forms share this operation. Form rebuilds
retire widgets asynchronously rather than synchronously destroying native controls in queued
export-completion callbacks. Core still has no Qt/filesystem logic.

## Presentation-only workspace and processing panels (DEC-041)

The existing QGridLayout repositions retained SlotCard widgets when viewport width or the
Grouped/Compact choice changes. It does not rebuild cards, call update_feedback or request
inspection/rendering. Type-row widgets are retained/hidden in Compact and restored in Grouped;
slot order and signal connections stay unchanged. A coalesced viewport-resize callback updates
column count; deferred scroll restoration clamps the prior position to the resulting range.
The toolbar is a sibling of the editor scroll area, so it remains visible. Type selection,
read-only description popup and + preserve zero-slot/type access. The duplicate heading
processing button called the same type-in-set action as a card and is removed. Project/set
controls and View's selected-type processing action retain all scopes without a new button
above the cards. QSettings owns the layout preference, never the project model.

ProcessingDialog retains all controls and preview buffers. One bounded settings scroll area
is explicitly shown/hidden above a QSplitter; its content remains visible inside it, and
hiding the entire area removes its layout allocation. Form long-row wrapping, expanding
fields, minimum-content combo hints and horizontally ignored informational-label hints stop
long text forcing window width. DEC-043 supersedes configuration help boxes with short option tooltips.

Both preview panels contain a compact header and expanding viewport; settings and output/status
information are outside the panes, so neither loses height to unrelated controls. Splitter
stretch factors start with comparable allocation; natural minimum hints choose horizontal or
vertical arrangement. Settings height is bounded relative to available dialog height. Original
painting and output pixmap fitting recompute display transforms only; no worker/cache/core
logic changes and no normalized crop mutation. This uses existing Qt layouts, not a new layout
framework. Detailed geometry/non-regression evidence is in verification/gui-layout.md.


## Scope-specific configuration presentation (DEC-043)

DEC-043 supersedes DEC-042's shared description-box instruction and the selected-slot scope
selector. ProcessingDialog retains the original/crop/output workers and detached image draft;
ProcessingDefaultsDialog uses the same dialog/control builders and draft validation path in a
fixed-scope mode, creating no canvas, output widgets, image slot, source or worker dependency.
Project defaults resolve with no set/type/index; set defaults resolve without type/index; image-
type defaults resolve without an index. core.processing.effective_recipe accepts these omitted
contexts and uses its existing precedence loop. No sentinel slot/models or second resolver.

Defaults widgets represent own explicit preferences; inherit/mixed/blank/zero sentinel controls
map to existing omitted/None preference fields, not new serialized values. The effective summary
is computed for the actual scope, without a more-specific first slot's crop/removal/model.
Changing one field preserves other inherited choices. MainWindow applies only accepted format/
processing fields at the chosen project/set/type, after checking document generation; other
sets/slots/assets and fresh source metadata stay in the current document. Cancel discards the
detached draft. Image controls retain per-slot removal/model/crop and explicit output refresh.
Changing defaults does not adjust an existing slot's normalized crop.

QFormLayout keeps two adjacent columns with real Preferred/minimum label hints, wrapping labels
where needed. Earlier horizontal Ignored label hints allowed zero-width labels despite
isVisible/accessibility passing; tests now check visible regions, whole-word widths, wrapped
height and label/control geometry under actual ISC styling. Long field options do not control
label or dialog width. Short per-option tooltips replace configuration description boxes;
image-type/field descriptions retain their separate existing presentation.

ProcessingComboBox bounds closed width and expands screen-bound unelided/scrollable popups.
One closed-wheel handler forwards a cloned event to the containing scroll viewport, even with
focus. Native deliberate keyboard/mouse/popup behavior remains. The same class is used for
configuration elsewhere (folders, retention, naming choices, layout preference and export
policy/actions), not a global event filter; image-type navigation stays a QComboBox.

Compact SlotCard add_requested still routes its stable identity's type to _add_slot /
_count_changed, exactly as Grouped. This pass does not alter count safeguards, cards/layout
switching, cache/render/export services or saved contracts. Broader stage status is unchanged.


## Card predictions and result presentation (DEC-044)

core.processing.processing_geometry computes rounded/clamped manual crop bounds, cropped size,
resized image size and output canvas size without I/O, Qt or image libraries. The pixel service
uses exactly these values for crop/fit/resize/pad, preserving its original order, bounds and
rounding; the card predictor reuses them rather than approximate geometry. Existing actual-pixel
regressions plus odd-size/fractional/boundary tests compare predicted dimensions to encoded
outputs. No new export planning/rendering pipeline or processing semantics.

core.image_status accepts current oriented source properties, an effective recipe and template
recommendations. It returns neutral planned-operation information, remaining/unknown advisory
warnings and details. Known transparency survives unchanged selection/size; crop/resampling or
removal can make its survival unknown, while opaque formats imply opaque output and genuinely
unused translucent padding implies transparent pixels. No model/codec availability success is
inferred. Missing inspection means unknown prediction, not missing assignment or fabricated
compliance. Desktop feedback retains source inspection failures/suffix warnings and separate
source details, replacing source-only dimension complaints with output-aware advice only in the
card display. Export safety/readiness validation is unchanged.

SlotCard's crop badge derives from saved slot crop data, not thumbnails. Neutral information,
amber advice and optional plain selectable details remain distinct. A coalesced widget-layout
height calculation respects wrapped text/preview minima as content/width changes, preventing
source/status overlap without image work. Clear's current action is recomputed from assignment
and cardinality; the handler rechecks before using existing assign_asset or _count_changed.
No separate deletion/count implementation, source deletion or new persisted fields.

Export results match primary outcome keys to the actual review scope. Structured statuses and
deduplicated warning lists drive success/warning totals; nonprimary outcomes and retention
errors remain separate. Routine source-retention information has its own transient information
list on ExportItem, not a warning inferred by parsing strings. The review/execution pipeline
and ExportOutcome status meanings are preserved. QTextEdit receives literal plain text first;
QTextCursor formats only status/advisory/error ranges, with restrained section typography.
Filenames/messages are never parsed as HTML. Plain-text reporting and Ctrl+A/Ctrl+C remain exact.

## Optional main-card crop outline (DEC-045)

CardPreview retains QLabel thumbnail rendering and paints only a saved normalized crop outline
over its actual centered, device-independent pixmap rectangle. No new image buffers/processing
or interactive handles. SlotCard's existing crop badge becomes a checkable QToolButton. New or
changed crops default on; same-crop refresh and Grouped/Compact reflow preserve an explicit hide.
Crop removal clears/hides the button and outline. Missing thumbnails draw no guessed rectangle.
This is transient card presentation, independent of the model, dirty flag and inference caches.


## Optional super-resolution (DEC-046)

core.processing resolves optional AI preferences and predicts 4× working geometry without I/O.
services.super_resolution owns its explicit one-model registry, verified local installation,
CPU ORT session, overlap/trim tiling, alpha resampling and bounded intermediate cache.
services.inference shares a cancellable kernel/session gate with removal. Pixel orchestration
orders AI before removal/resize; manual crop defaults after AI, with an optional before order
(DEC-050). Removal restores masks to the supplied working size.
Desktop reuses scoped settings/drafts and application-owned workers; never runs inference
on setting edits/defaults/review. No runtime torch or generic backend framework. Detailed
identity/cache/resource/cancellation contracts: super-resolution.md.

## Official Vulkan and incremental lifecycle (DEC-048–049)

services.vulkan owns pinned Windows artifacts, disclosed atomic preparation and isolated
external-process execution. services.super_resolution retains the CPU SuperResolver and
adds a small two-backend coordinator, operation-local fallback consent and actual-backend
cache identity; no generic plugin abstraction. Shared inference gate covers GPU subprocess
and CPU/removal sessions. Core retains the same model/geometry/settings and knows no hardware.
Desktop execution.py bridges worker fallback requests to cancellable GUI questions; application
QSettings selects hardware policy. No preference/model rewrite on fallback.

Preview workers separate source-only original_preview from explicit output preview_output.
Output requests recheck completed caches when dequeued; edits only mark stale/display exact
cache. Backend/artifact/source/recipe freshness guards reject stale or closed consumers.
CPU/Vulkan stage caches are separate and downstream changes preserve unchanged upstream work.

PreviewCache retains bounded inspection metadata separately from thumbnail PNGs and shares
per-signature flights. MainWindow tracks pending source/signature subscribers, retaining valid
cards/results across routine refresh. An evicted thumbnail invokes reload_thumbnail with known
metadata, not complete reinspection. Explicit refresh may recheck; timer polling uses stat
signatures rather than full file hashing or unchanged-card feedback rebuilds.

Export has its own operation token instead of invalidating project/source generation. Pending
same-project inspection results can arrive under the editing lock without re-enabling controls.
Preparation reuses only current metadata and deduplicates shared sources while retaining full
source/destination state hashing. Cancel unlocks/resumes monitoring; successful save does not
refresh everything. Same-operation document installation after retention preserves unchanged
source results and pending work; changed references are pruned/reinspected individually.
Normal project switching still invalidates old workers. See vulkan.md for concrete limits.

## Shared crop geometry and hard eligibility (DEC-050)

Core.processing owns source-space crop_bounds, model scale, 40,000,000-pixel AI intermediate
limit and processing_geometry/processing_limit_problem. Geometry exposes integer source crop,
neural input, intermediate and final sizes without I/O. Renderer computes it before neural
work, checks dynamic resources including original buffers, applies crop before or after AI
exactly once and uses the same final resize sizes. Export preparation calls the same pure
eligibility logic from current inspection dimensions; review never renders. CPU/Vulkan retain
only necessary execution-specific tile/memory/disk/path constraints, no blanket input-side cap.

crop_order overlays through existing active preference and optional slot dataclasses/codec;
no second settings representation, version gate or migration. Desktop reuses labelled shared
controls, effective summaries and draft/stale handling. Output preview recipe keys include
order; stage caches remain keyed by actual input pixels and model/backend identity. Crop-before
changes upstream inputs; crop-after preserves reusable full-image work. DEC-040's former
no-cropped-inference restriction is superseded only for explicitly selected crop-before.

## Export reliability and reporting boundary (DEC-051)

services.exporting.checked_destination derives protected sources from all live assignments and
managed ownership, not mere historical asset presence. destination_context carries exact primary
asset/derivative ownership consistently through preparation, execution and publish_copy. Archives
receive no exception. The project file state is recorded with the review and rechecked with source
and destination identity/content before publication. Orphan metadata is retained without reserving
unrelated external output paths. Missing active paths and other sets remain protected. Source
verification/identical skipping does not authorize rewriting the source. See export.md for limits.

ExportItem keeps source observations in neutral information, output predictions/findings in separate
output_information/output_warnings, and unrelated warnings independently. Shared core image_status
and processing_geometry predict without pixels/inference. The existing encoder verification decode
also inspects encoded alpha; verified renderer properties (or state-verified untouched inspection)
replace only output predictions. Actual outstanding findings drive review/results consumers through
all_warnings. This supersedes carrying original dimension warnings into corrected output outcomes;
source facts remain visible and effective working-resolution warnings remain advisory.

Desktop bulk choice is independent of row controls, reevaluates eligibility each time, reports
changed/already/excluded accurately and preserves row/scroll position. Individual action changes
select their action cell rather than column zero. No new persisted model, schema, asset subsystem,
processing semantics or inference permission. Detailed current spec: export.md; evidence:
verification/export-reliability.md. Refinement pending owner review; stage register unchanged.

## Public ONNX substitution (DEC-052)

The existing single Model descriptor now pins othytenk's FP32 ONNX, immutable revision/size/hash
in super-resolution.md. A distinct filename preserves existing local backup bytes. Existing
prepare_model streams/verifies/publishes after the desktop's explicit download consent; the
CPU session check accepts a symbolic batch axis while continuing batch-one execution. No new
model-management or cache infrastructure: existing hash/revision/fingerprint keys separate the
artifact in stage and final-preview caches. Vulkan descriptors/routing remain unchanged; both
ONNX graphs' parameters and operations match. Evidence: verification/public-onnx.md.

Deferred: the previously agreed refactor for reuse across workflows, retaining pure core and
service I/O boundaries. This substitution does not perform it. ICC normalization is also only
a possible investigation if colour-related inference problems arise: RGB/RGBA conversion alone
does not necessarily colour-manage to sRGB. No colour feature or dependency added.
