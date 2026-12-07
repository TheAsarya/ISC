# Configuration contracts: scoped ISC field names

These are selected Stage 1/2 representations of [agreed requirements](requirements.md).
They cover structure, pure domain semantics and Stage 3 persistence/image references.
Core plans are separate from the reviewed copy-execution service. Author application and
template files as TOML; parse to JSON-compatible data before applying the packaged
[schemas](../src/isc/schemas/). Projects are JSON. Objects are closed to unknown
properties to expose mistakes. Structural/core validation never probes sources;
Stage 3 inspection reports availability separately without invalidating the saved model.
The `rfc3986-validator` dependency enables jsonschema's existing URI format checker;
previously that optional checker could be absent. No handwritten duplicate URI rule is added.

## Versions and validation scope

Projects and templates are validated by their actual current contents, not exact version
declarations. Optional `project_schema_version` and `template_schema_version` are positive
integers retained as informational annotations; omission remains omitted. New projects and
current project examples conventionally declare 6; this is not an acceptance gate.
Application settings still require `application_schema_version = 2`.
Repository examples conventionally declare `4`. A supplied value such as `2` or `999`
never selects a reader, bypasses validation or triggers rewriting/migration.
Standalone and embedded templates use the same content rules and preserve annotations.
There are no aliases, migrations or readers for superseded property representations.
This supersedes both prior project/template exact-number gates; the settings gate remains.

### Final naming map

| Scope | Replacement | Current meaning |
| --- | --- | --- |
| Project root | `schema_version` → `project_schema_version` | Optional informational positive integer; new projects/examples annotate 6 |
| Project root | `id` → `project_id`; `name` → `project_name` | Stable project identity; collection title |
| Standalone template / embedded definition | `schema_version` → `template_schema_version` | Optional informational authoring revision; examples declare 4 |
| Standalone template / embedded definition | `id` → `template_id`; `version` → `template_version` | Stable template identity; revision of its rules |
| Application settings root | `schema_version` → `application_schema_version` | Current settings contract: 2 |
| Project template entry | `snapshot` → `template` | Complete saved template definition |
| Entry provenance | `originating_version` → `version` | Optional informational source revision, separate from template/game verification |

Concise names remain within clearly scoped nested structures: set/asset/field/choice/
group/image-type `id`, `display_name`, `label`, `source`, `path`, and reference keys such
as `template_id`, `asset_id`, `group_id` retain their meaning. Template `label` remains
its display caption. JSON Schema's standard `$id` keyword is unchanged. Domain field
IDs and values (including `portrait_stem` and the synthetic `name` field) are unchanged;
ISC header renaming does not rewrite filename patterns or game/application conventions.

Template `template_id` is stable; `template_version` is a three-component numeric `major.minor.patch`
string identifying a published definition. Selected convention: major for incompatible
slot/naming meaning changes, minor for additive opt-in changes, patch for corrections
that preserve identities. Even patch changes do not silently update saved embedded templates.
An explicit update/migration workflow remains undefined. Stage 1 permits one embedded template
per template ID in a project; multiple versions in one project need a later decision.

Schemas check shapes, required properties, primitive types, enums, ranges on individual
numbers, folder variants and `{ext}` presence. Stage 2 semantic validation implements:
unique IDs, references resolved against embedded template IDs, choice
defaults being members, minimum ≤ default_count ≤ maximum, group cycles, field values
within template constraints, assignment uniqueness and index/count consistency,
placeholder validity and output collisions. Basic regexes are not full path/name
validation. No second implementation duplicates structural schema checks.

## Application settings

See [application.toml](../examples/application.toml). `operation` currently accepts
only `copy`; `rename` is deferred. `collision_policy` is `review`, `skip` or `replace`
for differing existing outputs in a later export engine. Identical outputs are always
skipped; policies do not resolve two planned slots claiming one destination.
Interface settings include thumbnail size, compact view and theme. Cache size bounds
disposable thumbnails, never saved originals. Defaults suggest project/output locations.
Relative application default directories will be interpreted against the settings
file's directory; templates and projects do not inherit an implicit process cwd.

## Templates, cardinality and stable slots

See [synthetic_pack.toml](../examples/synthetic_pack.toml). Metadata and display labels are separate
from stable IDs. Array order controls presentation only. Field kinds are text, choice
(stable choice IDs with display labels), or integer with bounds. Groups refer to an
optional `parent_id`; image types refer to `group_id`.

Each image type has `cardinality.minimum`, `maximum`, `default_count`, and `index_origin`.
Minimum > 0 makes the type required; minimum 0 permits omission. Maximum > 1 is
repeated; `repeat_counts` selects the set's active count within bounds. Active indices
are origin through origin + count − 1. All nonnegative index origins are allowed;
negative origins are rejected structurally. Minimum is the minimum number of assigned
active slots, regardless of which indices are filled: with minimum 2/count 4, indices
2 and 4 suffice. No first-N-index requirement is implied. Other active slots can be
empty. Completion counts unique assignments to known asset IDs, without claiming
source availability or image validity. Singleton slots also have explicit indices.
Padding controls the rendered numeric `{index}` only, never slot identity.

A slot's identity is the tuple `(set_id, image_type_id, index)`, never a label, array
position, filename, or thumbnail. Increasing count adds indices without reindexing
existing assignments. Ordinary count reduction that would deactivate occupied slots
is rejected without changing state and returns affected slot identities. Explicitly
clear those assignments and entered manual identifiers before retrying. No compaction, shifting or automatic removal
occurs. Full inactive-assignment storage and GUI Undo remain later work.

Filename patterns reference entered field IDs, `{index}` and `{ext}`. `relative_output_path`
is a folder below the set destination; `.` can mean no extra folder. No format,
copy/rename or preserve-original flags belong to templates. Optional requirements
express width/height and transparency (`any`, `required`, `forbidden`). Semantic checks
use oriented representative dimensions in Stage 3. Synthetic values are not real game conventions.

### Additive Stage 2 schema refinements

Text fields accept optional `required` (default true), `pattern` (no constraint when
omitted), `min_length` (no lower bound when omitted), `max_length` (no upper bound when
omitted), and `default` (no initial value when omitted). Length counts Python Unicode
code points. Supplied defaults must satisfy all declared constraints, including
nonempty text when required. An invalid default or regex definition is template
integrity failure. A required field without a default is a valid template.

Regex uses Python `re.fullmatch`, never substring search. Invalid expressions report
`invalid_regex`. No whitespace stripping, replacement, slugification or coercion occurs;
required means omitted or exactly empty is unfilled, not that whitespace is stripped.
Any supplied text, including an optional explicit empty string, must satisfy regex and
length constraints. An omitted optional value bypasses value constraints. Omission is
distinct from `""`: omission is unresolved if a naming pattern needs it, whereas `""`
substitutes empty text. Required missing/empty values and other entered-value failures
are readiness issues only; they do not prevent structural save/round-trip. Defaults
apply when creating a set, never silently when opening a saved incomplete set.

Template `metadata` is optional and may be empty. Every property within it is optional:
`game`, `edition`, `asset_type`, `verification` (arbitrary free text), `verification_notes`
and `reference_urls` (URI string list). Omitted values remain omitted with no invented
status. None affects operational validity or export readiness; declared values still
have their structural types checked. Required template properties are scoped ID/rule
version, label, fields, groups and image_types, with their operational nested definitions.

The early practical packs also retain `illustrative-unverified`: their `reference_urls`
and `verification_notes` record documentary research, date, target edition/version and
unenforced requirements, rather than implying an in-game test. Their guides separate
actual ISC checks from documentary evidence. No new metadata status or schema field
is introduced. BMP/PNG/WebP target-workflow requirements are documented in the guides;
templates retain `{ext}`. Current BGII/Wesnoth samples now demonstrate explicit image-type
BMP/PNG formats and author-selected processing, detailed in their guides.

The standalone and embedded template contracts remain equal, checked by tests. Template
examples declare informational `template_schema_version = 4`; project examples annotate
`project_schema_version = 6`. Optional properties, including both schema annotations, retain
omission on round-trip. `required=true` keeps nonempty text defaults meaningful.

### Limited naming grammar

Filename patterns accept exact `{field-id}` references plus `{index}` (decimal with
configured zero padding) and `{ext}` (suffix without dot). A filename must end in
exactly one `.{ext}` suffix, so a literal later suffix cannot imply a different format.
Dots/hyphens in declared
IDs are literal key characters; `{unit.name}` is a field lookup only if that exact ID
exists. Field IDs `index`, `ext`, `set_id`, `set_name` and `type_variable` are reserved semantic errors, avoiding
context ambiguity despite being structurally valid identifiers. Choice values render
their stable IDs and integers render decimal values. Unknown names, nested/unbalanced
braces, escaped braces, attribute/index lookup, format specs/conversions and executable
expressions are unsupported. No `str.format` or expression evaluation is used.

`relative_output_path` is literal; only filename patterns and the project folder
pattern have substitution semantics. Per-set custom subfolders are literal too.
Substituted field values must not inject `/` or `\`; no sanitising or counters are added.

## Projects and embedded templates

See [annotated fixture guide](../examples/README.md) and
[example_project_01.json](../examples/example_project_01.json).
Each `templates` entry contains a required complete `template` and optional
`provenance`. There are no outer `id`, `version` or `source` keys. Identity and version
come only from `template.template_id` and `template.template_version`; set `template_id` references
resolve against those embedded template IDs. Duplicate embedded template IDs are integrity errors.

Optional `provenance` contains optional string `source` and `version`
properties. It can be omitted or empty, and originating version need not match the
embedded template version or follow numeric version syntax. These values are informational:
they do not control identity, validation, trust or template updates. Sources are not
opened/fetched during project loading. Template metadata `verification` and its
research notes describe game conventions separately; provenance does not verify them.

Every set has required nonempty `display_name`, independent of its nested stable `id` and
`fields`. Creation chooses the first unused exact `Set N`, starting at 1; user-entered
names may duplicate. Renaming leaves identity, fields and assignments unchanged.
Only folder patterns using `{set_name}` incorporate this label; filenames never do. The navigator shows
display names; **View → Set details** exposes IDs/provenance. Use the independent
**Rename** action (or double-click) to edit the display name.

Embedded templates are authoritative; external definitions are not reapplied on open. Sets
contain entered `fields`, `repeat_counts`, `assignments`, explicit folder mode and
optional settings `overrides` (an empty object means no overrides).

`output.root` has a `base` and `path`. Base `project` means the saved JSON file's parent
directory; `absolute` means an absolute platform path. Local asset references use the
same bases. Relative local paths may contain `..` to reference external originals.
Stage 2 checks absolute/relative agreement lexically for POSIX and Windows paths;
drive-relative `C:foo` and root-relative `\foo` cannot act as project-relative paths.
Prefer relative references when
practical, but relocation may break external references without making the project invalid.

`output.default_set_folder` is `{"mode":"root"}` or
`{"mode":"pattern","pattern":"{set_name}"}` (the default for new projects). Project folder patterns accept `{set_id}`, `{set_name}`
and exact naming-field IDs of each inheriting set's saved template, e.g.
`units/{name}/{set_id}`. They do not accept `{index}`, `{type_variable}` or `{ext}`. Unknown fields are
integrity errors for affected inheriting sets; syntax is checked even in empty projects.
An empty rendered folder is an invalid destination, never implicit shared-root mode.
A set's `output_folder` is:

| Value | Meaning |
| --- | --- |
| `{"mode":"inherit"}` | Use project default folder policy |
| `{"mode":"root"}` | Use shared project output root directly |
| `{"mode":"custom","path":"characters/example"}` | Use this relative subfolder |

Folder override is explicit rather than using null/empty-string ambiguity. Custom and
template-relative paths use portable `/` separators, cannot be absolute or traverse
upward. Resolution is output root → chosen set subfolder → template-relative path →
rendered filename. Stage 2 checks Windows invalid/control characters, device names,
trailing dots/spaces, anchored/upward child paths, field-injected separators and
case-insensitive (`casefold`) collisions across all included sets. Two slots claiming
one destination conflict even when they share an asset. The configured output root
itself may be absolute or parent-relative, with lexical name/base checks; restrictions
on child paths do not prohibit legitimate external source paths.

Existing output files, byte identity, symlinks/reparse points, actual resolved containment,
permissions and metadata preservation remain Stage 6 execution responsibilities. A
passing lexical plan is not permission to write or a promise of source availability.
Case folding is a conservative lexical comparison, not a filesystem query.

Project `output.output_format` defaults to inactive preserve, meaning inherit from the
image type rather than forcing preserve over an explicit template format. Active overrides
and processing now execute; see [the current processing contract](processing.md) for exact
precedence, defaults, normalized per-slot data and original/derivative references. Earlier
inactive-only restrictions are superseded in place; no old readers or migrations exist.

### Extension resolution and preview plans

`build_plan` accepts asset-ID or per-slot-ID mappings to explicit service-supplied
`ExtensionResolution(format, extension=None)`. The caller must provide trustworthy
content-format information; core never infers it from original names, reference suffixes,
or potentially stale known metadata. Without it, `unresolved_extension` is reported
for that slot; other entries can still preview independently. The demo supplies none
and displays `{ext}` only as an unresolved preview marker, never a concrete destination.

When a matching existing extension is supplied (with or without a leading dot), its
spelling/case is preserved. JPEG accepts jpg/jpeg/jfif/jpe; `.jfif` is not re-labelled PNG
or converted. Mismatching/unknown format-extension pairs remain unresolved. Without an
existing suffix, an explicit known format selects its canonical suffix (JPEG → jpg,
TIFF → tif, otherwise the documented format's usual lowercase suffix). The alias table
is a naming policy, not evidence that any decoder or codec was tested. Inactive project,
set and image-type preferences still inherit; active effective formats now name planned
encoded outputs. Services verify actual encoding, not this lexical plan alone.

Plans retain the based root separately from each relative destination, slot/asset ID,
source reference, preview, completion and issues. Invalid lexical paths can be shown
for diagnosis but their entries are not `lexically_ready`. Optional unassigned slots
are listed as unassigned, without changing type-level minimum completion. No plan is
executed or persisted by the core.

## Assets, durable storage and missing sources

An asset has independent `id`, `original_name`, `reference`, retained `known_metadata`,
and optional provenance URL. Assignments refer to asset IDs so one asset serves many
slots. Source names never become identity or generated output names. Reference kinds:

- `local`: original user file; no default duplication. Base is project or absolute.
- `managed`: project-relative durable path plus SHA-256 digest. Selected layout is
  `assets/sha256/<digest>`; digest identity avoids source-name collisions and enables
  project-local byte deduplication. Stage 3 imports verify existing bytes before reuse;
  structural validation alone still validates only digest shape. Managed files are not thumbnails/cache.
- `exported`: used by explicit successful export retention rebinding to verified outputs,
  with project or absolute base. Current per-export retention is described below.

Core editing APIs require explicit stable IDs; desktop/service-created records use UUIDs.
Digest verification is a Stage 3 managed-storage service responsibility.
Do not treat the illustrative digest as proof of bytes. Known metadata may be empty
or stale and remains when files disappear. Missing state is derived by future source
resolution, not a persisted boolean. Opening/editing/saving preserves unresolved
references and assignments. URLs are provenance; never automatically redownload on
open or promise recovery. Browser assignments need durable managed bytes from import.

Managed cleanup must count shared references and Undo history; it may never remove
externally referenced files. Finalisation may verify exported copies before rebinding
and removing redundant managed sources, but ongoing usability and retention cannot
depend solely on project closure. No cleanup/finalisation state machine is reserved
speculatively beyond the necessary exported reference kind.

## Stage 3 persistence and Save As

The desktop retains pending per-set folder mode/path input by stable set ID, including
empty and invalid custom paths, across navigation. Rejected input stays outside the
persisted model, with inline feedback. Save and Save As check every set's folder draft
before writing; any rejected/unfinished folder edit aborts the save, identifies the set
and problem, and retains input/dirty state. Choosing Save during Close, New or Open
also honours this failure. Correct the path or explicitly choose inherit/shared-root
to resolve the draft. This guard does not prevent saving incomplete naming fields,
unfilled image slots or missing sources. Drafts are desktop-only and require no schema change.

The current project content contract includes required display
names and embedded template entries. Current embedded templates, source paths, IDs,
optional properties and inactive preferences round-trip within that format. JSON files
are UTF-8 with a trailing newline; a sibling temporary file is flushed/fsynced before
`os.replace`. A failed write/publication preserves the previous project file. Atomicity
and power-loss durability depend on the filesystem; network filesystems and crash
durability have not been established by the simulated failure tests.

The context is always the project JSON file's parent, never the process directory.
Local assignment prefers relative paths, retaining absolute paths on different Windows
drives. Save As clones/rebases relative local/exported references and the configured
output root to preserve their original meaning, including paths that do not exist.
Absolute references remain unchanged. The caller adopts the rebased model/context
only after saving succeeds. Advisory template locators are retained verbatim; saved
embedded templates remain authoritative.

Save As in the same folder is supported for all reference kinds. Cross-folder Save As
is rejected before writing whenever any managed asset record exists, even if its file
is missing: portable asset relocation is not implemented, and missing references must
not silently change meaning. This conservative rule is intentional. Local/exported-only
projects can Save As elsewhere; it is reference rebasing, not portable source copying.

The four persisted `known_metadata` properties (size, width, height, format) are updated
only after successful inspection and retained on missing/unreadable sources. Additional
representative/transparency/frame information is transient inspection data and is
recomputed on reopen; stale saved metadata is never proof of current availability.

## Stage 3 image and managed-storage semantics

Transparency `required` means at least one pixel of the decoded representative has
alpha below 255; `forbidden` means every representative pixel is opaque. An opaque
RGBA image is alpha-capable but passes forbidden and fails required. Palette
transparency is converted for inspection too. Dimensions are display-oriented using
EXIF transpose on a detached preview; originals are not rewritten. In multiframe cases,
these checks cover the labelled representative only, not all frames/pages/resolutions.

Successfully decoded content supplies extensions to the existing planner. Matching
suffixes, including `.jfif` for JPEG, keep their spelling. A missing/misleading suffix
uses the actual format's canonical suffix with an explicit warning; encoded bytes
are never converted. Missing/corrupt/unsupported/oversized sources stay unresolved.
Pillow bomb protections remain enabled; warnings are treated as errors and representative
dimensions are checked before pixel decoding. Runtime support is recorded in the
[verification report](verification/stage3.md), not inferred from installed dependencies.

Managed import is a service only: supplied bytes or an explicitly managed file, no
network acquisition or browser drop integration. Project-relative managed directories
are checked for containment and symlinks/reparse points before publication, and digest
targets are opened as regular files and hashed before reuse. Windows rename is exclusive;
POSIX uses exclusive linking because ordinary POSIX rename can overwrite. Publication
failure removes the service's temporary file and leaves the model unchanged. Directory
creation may remain after a failed import; no partial encoded file is published.
These checks cover configured paths and ordinary races, not a sandbox against a hostile
process continuously replacing directories. Export-path checks remain separate Stage 6 work.

Clearing/replacing an assignment retains its asset record and never deletes an original
or managed file. No cleanup, finalisation, automatic redownload, project-close deletion,
conversion was added only by the later authorized processing extension.

## Final Stage 3 identifier and description contract

The current project and template content contracts replace previous property
representations directly; application settings TOML remains schema 2. Template schema
revision 4 is an informational authoring annotation, optional and never an admission gate.
Only current property names/definitions are supported; no aliases or legacy readers exist.

`{index}` provides sequential numbering with the configured padding, independently of
an optional `[image_types.type_variable]` definition. That definition adds an editable
per-slot identifier substituted by `{type_variable}`. Both placeholders may coexist,
for example `frame-{index}-{type_variable}.{ext}`. There is no exclusive selector.
A placeholder without its definition is one contextual template-definition error.
Unused definitions are allowed: their values/controls/defaults remain, but planning needs
a usable value only when the placeholder is used. The planner retains that error without per-slot cascades.
The ordinary field IDs and `{ext}` remain usable in filenames. `set_name` is a folder
built-in only; variable/index substitutions are filename-only. Reserved IDs avoid ambiguity.

Manual definitions contain required `label` and `kind` (`text` or `integer`). Optional
`description` is plain text. Text accepts `pattern` (Python full match), `min_length`,
`max_length`; integer requires `minimum` and `maximum` (nonnegative, matching existing
integer fields). Both kinds accept an optional literal `default`, with the same declared-type
and definition constraints as ordinary field defaults. No choice mode or separate required
flag is supported. Representable entered values generate filenames even outside numeric/text constraints,
with advisory `manual_constraint` warnings. Missing/empty/wrong-kind values remain saveable
but unresolved (`invalid_manual_value`). Text preserves significant zeros; integers
render as numbers. No coercion of saved strings or whitespace stripping occurs.

A set optionally stores `manual_values` as a list, for example:

```json
"manual_values": [
  {"image_type_id": "ranged", "index": 1, "value": "007"},
  {"image_type_id": "ranged", "index": 2, "value": "02"}
]
```

Each record addresses stable internal slot identity; it is independent of `assignments`.
Value is string or integer so unfinished/wrong-type integer input can be preserved.
On loading, omission means no saved values: defaults are never backfilled. Duplicate records for one
slot, unknown/nonmanual types and inactive stored indices are integrity errors. Untouched
generated defaults can be removed from unassigned trailing slots without confirmation.
Explicit identifier edits (including empty clears), image assignments and customised processing
require reviewed confirmation before count reduction. Count increases preserve all data. Duplicate values alone are
allowed: resulting case-insensitive destinations determine conflicts. Declaration order
controls generation and preview ordering; editable identifiers never sort or reindex slots.

Text/integer/choice naming fields and manual definitions accept optional `description`.
Each image preview box has an information button beside Browse/Clear when descriptions
exist. Its collapsed-by-default panel shows labelled naming-field descriptions plus the
applicable manual-variable description. Text is wrapped, multiline, selectable and copyable.
Set settings has no description buttons or panels; fields without descriptions add no empty
help containers. Opening/hiding help changes no project data or dirty state. Per-field feedback names the label, value/length and constraint; manual feedback
also identifies image type/internal slot. The overall summary is retained. Integer manual
controls preserve invalid input as text until corrected. Active slot counts remain the
only quantity controls.

`{set_name}` substitutes `display_name` as one validated folder component. Separators,
reserved Windows names, dots/trailing spaces and other invalid names produce unresolved
folders; they are neither sanitized nor interpreted as extra nesting. Literal separators
in the folder *pattern* still express directories. `{set_id}` remains an alternative.
Custom folders and root policy ignore renaming. Destination collision checks remain active.

## Desktop dialog preferences and existing files

QSettings (`ISC` / `Image Set Creator`) owns two independent `dialogs/project` and
`dialogs/template` directories, persisted across restarts outside projects/templates.
Only accepted selections update them; cancellation retains them. Unavailable directories
fall back to the user's home. New/Open use the remembered project directory; Template uses
its own. Save As initially offers the active project's complete path. Output/image browse
preferences are not added by this amendment.

New and Save As disable the file dialog's native overwrite confirmation, then offer one
explicit **Overwrite / Rename / Cancel** choice for an existing file. Rename returns to
selection with the attempted filename; Cancel retains the active document and edits.
Ordinary Save updates its current file without confirmation. New's active-document change
and Save As's dirty-state clearing occur only after atomic publication succeeds. Existing
folder drafts, failed-save/unsaved-change guards and managed-relocation safeguards apply.
No filesystem race-proof export engine, conversion or Stage 4 editing work is introduced.

## Manual identifier defaults (Stage 3)

Each supported `type_variable` kind (`text`, `integer`) accepts optional `default`. Its
JSON Schema type matches that kind; definition validation reuses ordinary field checks:
text required/nonempty, length and regex full match; integer declared bounds. A default
violating these constraints makes the template definition invalid, just as an ordinary
field default would. No new variable kinds or default expressions are introduced.

```toml
[image_types.type_variable]
label = "Frame code"
kind = "text"
default = "007"
pattern = "[0-9]+"
min_length = 2
max_length = 3
```

For an integer definition, use `kind = "integer"`, `minimum`, `maximum`, and a literal
integer such as `default = 3`. For three newly created manual slots, that means 3, 3, 3,
never 3, 4, 5. Text zeros stay significant and integer zero is a supplied default.
Omission means no initial value. Explicit empty text is not a valid required default;
users may still clear a previously initialised value while editing.

Only core `add_set` and slot creation during `change_count` materialise defaults in saved
`manual_values`. Initial slots and newly added internal indices each receive the literal
independently. Count increases never fill older slots lacking a value, including explicitly
cleared/omitted ones. Loading, codecs, form rebuilds/navigation and source refresh never
apply defaults. Their absence in saved data is authoritative even when the embedded template
contains a default. Removed empty slots, if later recreated by increasing count, are newly
created slots and receive the literal again. No inactive-slot retention is introduced.

Existing retained values/images keep their stable identities and assignments. Untouched
literal defaults are marked `generated: true`; they do not alone require reduction confirmation.
Every explicit identifier edit, even to the same value or empty, omits that marker and requires
confirmation before removal, as do assigned images and customised processing. Automatic numbering remains unchanged. Duplicate literal
defaults are allowed; destination collisions remain explicit and are never silently resolved
by incrementing, renaming or appending counters. The synthetic optional Badge demonstrates
`default = "01"`; the Wesnoth frame recipe intentionally omits defaults to require distinct
researched 1/2/3 values rather than accidentally initialise all frames alike.

This extends the current content contract in place. Project examples annotate 6; application
settings remain 2. Template schema revision 4 remains optional informational metadata, not
an acceptance gate. Both standalone and embedded definitions share the updated schema/model.
No alternate representations, migrations or aliases exist.

## Stage 6 non-regression: advisory manual constraints

Manual identifier constraint violations are advisory for export. A usable entered integer
15 outside recommended bounds 1–12 must still produce `frame-15.{ext}` and must not block
export solely for that constraint warning. Stage 6 must preserve traversal/invalid-component,
unsafe-path and destination-collision safeguards, and must not conflate advisory constraint
feedback with those blockers. This requirement concerns entered values; template default
definitions must still pass their existing checks.

Current planning and reviewed export preserve representable substitutions
with advisory `manual_constraint` warnings and does not treat them alone as lexical blockers.
Missing/unusable substitutions, unsafe destinations and collisions remain separate concerns.
Stage 6 retains this distinction; defaults still pass strict definition checks.

## Image-type descriptions

An image type may declare optional plain `description` directly under `[[image_types]]`.
It is informational only, with no validity/readiness semantics beyond its string type.
One expandable information box per active image type is displayed above its preview group;
long text is not copied into every slot. The information button uses the established plain,
wrapped, multiline, keyboard-accessible, selectable/copyable presentation. Text stays available
while assigning/inspecting images. Omitted descriptions add no empty box. Naming/variable
help remains on the existing per-card buttons beside Browse/Clear; it is separate from the
shared type description. Declaration order and stable internal slot indices are unchanged.

## Project 6: web originals and export

Project root optionally supplies `web_original_retention = "keep" | "archive" | "discard"`
(JSON string). Omission uses archive, like new projects; the effective value is written on
the next save. Existing explicit saved values are preserved on load. Invalid supplied values
are reported rather than silently replaced. This is a default in the current contract,
not an old-format reader or migration.
`sets[].overrides.web_original_retention` optionally accepts those
values or `"inherit"`; omission also inherits. No retention preference belongs in templates.
No project-close cleanup policy is introduced. Project examples annotate 6, application schema stays 2,
and template annotations remain optional/informational. All current examples are replaced.

An imported managed web asset has `web_original: true`, its existing original_name/reference/
known_metadata/provenance_url, and optional `web_origins` array. Each origin has original_name
and optional source_url (informational URI). Deduplication shares `assets/sha256/<digest>`
bytes while retaining available source names/URLs. `original_reference` optionally uses the
same AssetReference shape, reserving a distinct original/output link for future processing;
processing uses that reference when present; no automatic URL recovery is implemented. Local originals do not gain web
retention behaviour. Plain managed API imports are not automatically treated as web originals.

After successful export, keep leaves managed references unchanged. Archive copies encoded
bytes under `<set folder>/_originals/<sha256>.<actual extension>`; shared-root sets use
`<output root>/_originals`. Same verified content/path is reused; an occupied different archive
name gets a collision-safe UUID variant included in review. Game-required output filenames
are never adjusted. Discard rebinds each successful assignment to its verified normal output,
which serves as its retained original for this byte-preserving stage, avoiding a second copy.
Archive rebinds to its verified archive. New asset IDs split references if other assignments
need different retention. Preserve original names, provenance and known metadata.

Only after replacement verification and successful atomic project save may the specifically
superseded managed source be removed. Remaining assignments or retained asset/original_reference
records protect it; every set's policy is honoured. Save failure leaves managed bytes and old
project references intact. Failure/cancellation/omission/choice-skips keep working originals.
Verified identical outputs count as success. Missing exported/archive sources remain valid
saved references with assignments/metadata; inspection derives missing state on reopen.
There is no general orphan purge. Cross-folder Save As remains unsupported with managed
references (including original_reference), until relocation is implemented.

Export review uses current filename/folder rules, signature-current inspection metadata
and independent full-byte states. Missing/changed inspection data is decoded as needed. Recommendations (dimensions/transparency, representable constraints) are
warnings without override requirements. Only unavailable sources, unresolved used substitutions,
unsafe destinations/aliases, unresolved claims and write failures block affected entries.
Unused fields/definitions and unrelated sets do not blanket-block selected export. Choose one
writer and skip other duplicate claims explicitly. Review/skip/replace is an application
preference in QSettings `export/collision_policy`; its review combo sets the preference for
future reviews, while this review's row actions are explicit. Authored application TOML keeps
its collision-policy contract; automatic preference-file discovery is not added here.

Each new review checks Export available entries by default, without persisting that checkbox
across dialogs; it can be disabled. Conflicts still require explicit choices and differing
files require explicit replacement. No retention or collision option is removed.
Explicit partial export reports every written, identical, skipped, omitted, failed or cancelled
entry, plus archive and retention results. It is complete only when all reviewed entries succeed
and retention has no failure. Cancellation is checked between files, during transfer chunks and
before publication; a running OS copy/read may finish before cancellation is observed.
HTTP connect/read timeout is 5 seconds and browser imports are capped at 64 MiB. No session,
cookie or credential integration; unsupported/ambiguous/page/inaccessible drops explain failure.
Native Windows browser file promises must not be stored as temporary local references.
Generic Windows file descriptors alone do not imply browser origin; Q-Dir can supply
them with a real local file URL and an empty FileContents entry. That local URL remains
a reference, without a managed copy. Explicit browser promise/source evidence retains
the managed-import behaviour described above.
If only decoded pixels exist and no encoded source is available, retain a PNG working original
with an explicit unavailable-original-encoding note; never imply recovery of unknown bytes.

Destination execution rejects traversal, Windows-invalid components, destination links/reparse
points, managed-storage destinations and source/project aliases including hardlinks. Temporary
copies and immediate state rechecks protect existing files from copy failures/concurrent changes
observed before publication. This is not a filesystem-wide transaction or an adversarial race
proof. Tested local filesystem guarantees/limitations are in the verification record.

A slot rebound to its own exact exported destination can verify and skip that identical file
on re-export. This authorises no write to a source: changed state aborts, and local-source,
project, hardlink and other protected-reference alias checks remain in force.

Review details show full absolute filesystem paths from the prepared review, not a second
rendering of naming rules. Read-only text areas wrap/scroll and support normal selection and
copy shortcuts. Selection changes refresh source, destination, optional archive and status.
An unresolved destination displays its review blocker rather than a guessed output prefix.
The property representation is unchanged; defaults are creation/UI behaviour,
not migrations or rewriting of stored keep/archive/discard values. Examples demonstrate
archive with inherited per-set policies.

## Current processing contract

[processing.md](processing.md) is the authoritative current supplement: optional image-type
formats, existing preference activation/precedence, encoder options, RGBA background, per-slot
crop/removal records, output/original references and safe retention. It supersedes earlier
preserve-only/future-processing descriptions. Both schema annotations remain informational;
current shape validation, not version dispatch, determines acceptance.

## Optional background-model selection (current)

`output.processing.background_model`, set `overrides.processing.background_model`, and
`overrides.image_types.<id>.processing.background_model` accept `inspyrenet-base` or `u2netp`.
As with other processing fields, only active groups overlay supplied values; omission inherits.
An optional `slot_processing[].background_model` overrides those defaults independently of
`remove_background` (whose final default remains false). Final omitted selection resolves to
InSPyReNet Base ONNX, per owner amendment. Restoring slot inheritance omits its selection;
restoring scope inheritance clears its group. Saving/loading does not require the selected
backend when unused. No annotation change, migrations, aliases or alternate shapes.
Full example and current pipeline/lifecycle: processing.md and background-removal.md.

## Removal inheritance and edit provenance (DEC-040)

All processing scopes additionally accept optional Boolean `remove_background`; active groups
overlay supplied fields only. An optional slot Boolean overrides them: omitted=inherited,
true=enabled, false=disabled. New slots omit it; saved explicit false stays false. Model choice
is independent. Opening/editing unrelated controls never inserts a slot override. Example:

```json
{"output": {"processing": {"active": true, "remove_background": true}},
 "sets": [{"overrides": {"processing": {"active": true, "remove_background": false}}}]}
```

This abbreviated fragment illustrates scope values, not a complete project fixture. The slot
checkbox uses mixed state for inherit, checked for enabled, unchecked for disabled; the effective
removal/model label explains the result. Scope controls also restore inheritance.

`manual_values[].generated` is optional Boolean provenance: only true means untouched
core-generated default. Omitted/false means explicit/author-entered; never infer from equality.
`update_manual_value` stores an explicit clear as empty text (including a None clear request)
so clearing remains an edit across save/reopen. Plain rendering/loading never marks edits.
Confirmed count reduction removes only trailing assignments/value/processing records and leaves
source files and retained slot identities intact. Removed/recreated indices are new slots.
The current shape is replaced directly: no version dispatch, aliases or migration machinery.

## Desktop layout preference (DEC-041)

The current workspace selector persists `workspace/image_layout` in the same injectable
QSettings store used for dialog locations/collision preference. Values are `grouped` (default)
and `compact`; this is application presentation state, absent from project JSON and template
TOML. Tests use temporary INI stores instead of the owner's settings. No application/schema
property, version annotation change, automatic TOML-settings discovery or migration is added.
The existing authored interface fixture remains structurally unchanged.

Processing settings collapse, panel orientation and display transforms are desktop geometry,
not new processing options. Reopening settings reuses its widgets and values; layout changes
serialize no data. Processing scopes, removal/model inheritance, original sources, assignments,
normalized crops, cache keys and export behavior remain unchanged.


## Processing control guidance (DEC-042)

These refinements add no persisted fields or settings. DEC-043 supersedes the configuration
Processing help box with persistent adjacent labels and short option tooltips.
The existing format/processing resolution, slot overrides, normalized crops, counts and
application-only Grouped/Compact preference remain unchanged. Compact-card + uses the same
count operation and literal initial defaults as Grouped, never separate counters or re-numbering.


## Scope-specific defaults editing (DEC-043)

Project/set/type defaults use the existing output_format and processing preferences only.
Controls show their own stored override or inherit; a separate effective summary resolves the
selected scope, not a representative slot. Resize/model/removal/format inherit, mixed Boolean
states, blank background and zero dimension/quality controls represent omitted preferences;
these GUI sentinels are never serialized as new values. Inherit dimensions still fall back to
image-type recommendations when the recipe is used for an image. Project/set summaries cannot
assert one template's target/format for every type, so identify those per-type fallbacks.

OK applies only that scope's format/processing fields, preserving other defaults, per-slot
choices and all assignments. Cancel applies nothing. An empty project needs no synthetic set
or slot. Type defaults work with zero active slots. Individual-image editing changes only its
crop/removal/model record. Inheritance and current-format round trips use the existing schema;
DEC-043 introduced no compatibility layer, migration, property or annotation revision.
DEC-046 subsequently adds optional AI preferences, documented below.


## Derived card state and contextual removal (DEC-044)

No JSON/TOML property, schema annotation or preference is added. A manual-crop badge reads
existing slot_processing.crop; resize="crop" is a separate shared setting and cannot enable
that badge. Source metadata and output prediction are distinct derived views, never saved as
new authoritative metadata. Unknown output transparency remains unknown until actual processing.

An empty card can remove only index_origin + active_count - 1 when active_count > minimum.
No particular numeric index is intrinsically mandatory. Existing generated-value provenance,
meaningful-edit confirmation and atomic count-reduction semantics apply unchanged; occupied
cards clear assignments without reducing counts. Source files are never removed by this action.
Transient export result information/warnings and image totals are not persisted configuration.

The crop badge is now a show/hide button for a visual outline (DEC-045). Existing crop coordinates
remain authoritative. A new/reopened/changed crop shows by default; same-card refresh/layout
switching respects a temporary hide. Rebuilt/reopened cards return to the default. This is not
a new application/project preference and does not change saved coordinates or image bytes.


## Optional AI preprocessing (DEC-046)

Add optional ai_upscale (Boolean) and upscale_model (realesrgan-x4plus) in existing
output.processing / set and type processing overrides, and slot_processing. Active defaults
overlay only supplied values; slot false explicitly disables. Omission inherits, built-in
AI is off, model is realesrgan-x4plus. Model selection never enables AI. Restore inheritance
clears the same existing scope. No new representation, migration or schema-version gate.
Save/load requires no model or inference dependencies. Geometry is 4× before manual crop;
allow_upscale retains its separate conventional-resize meaning. See super-resolution.md.

## Machine-local AI execution preference (DEC-048)

Application settings may supply `[processing] upscale_backend = "auto"` (`"vulkan"`, `"cpu"`
also valid). The GUI stores the corresponding preference in QSettings
`processing/upscale_backend`; see examples/application.toml and vulkan.md. This is not a
project property or new model ID. The selector applies immediately to this computer, separate
from Cancel/OK of project-processing drafts. Auto fallback/explicit per-operation CPU consent
never rewrites it or serialized processing. No project/template schema changes or compatibility
machinery. Model/executable storage is application-level; preparation is explicit and disclosed.
No persisted cache/backend annotation or hardware dependency is added to saved projects.

## Crop-order preference (DEC-050)

Optional `crop_order: "after" | "before"` is accepted in output.processing, active set/type
processing overrides and slot_processing. Omission inherits and ultimately resolves to after;
explicit after overrides before. Example scoped values: `{"active": true, "crop_order": "before"}`
or slot `{"image_type_id": "portrait", "index": 1, "crop_order": "before"}`. Crop remains an
independent normalized oriented-original rectangle, never re-authored when order changes.
Existing generic codec persists omission and explicit choices; current schema extended in
place, informational annotations unchanged, no migrations/aliases/parallel schema. Existing
examples continue to demonstrate the omitted crop-after default. Changing assignment clears
its crop but retains order/other overrides. Count reductions protect order-only customized slots.
See processing.md for exact integer geometry, 40,000,000-pixel intermediate limit and caches.

## Export review/result data (DEC-051)

No configuration/schema/dependency change. Export protection uses current slot assignments and
managed ownership; historical unassigned external asset metadata remains serializable without
reserving its former path. Existing exact derivative/original references supply a narrow primary
replacement context, never a new persisted permission. Source observations, predicted output
advisories and verified output findings are transient. Actual encoded dimensions/format/alpha
replace predictions; unrelated warnings remain. See export.md and verification/export-reliability.md.

## CPU artifact identity (DEC-052)

No project/template/application setting shape changes. realesrgan-x4plus remains the model ID;
CPU uses the pinned public FP32 descriptor and new application-level filename in super-resolution.md.
No alternate model selector or accepted backup hash is added. Existing checksum/revision keys
invalidate previous CPU processed results; Vulkan identity and machine preference are unchanged.
Prepare CPU model explicitly requests download consent; otherwise valid installed bytes are
reused. The historical local ONNX stays available for documented manual restoration only.
