# Configuration contracts v1

These are selected Stage 1 representations of [agreed requirements](requirements.md).
They are initial contracts, not a complete domain engine. Author application and
template files as TOML; parse to JSON-compatible data before applying the packaged
[schemas](../src/isc/schemas/). Projects are JSON. Objects are closed to unknown
properties to expose mistakes. No runtime source-file existence check occurs.

## Versions and validation scope

`schema_version = 1` is an integer selecting the document shape, independently for
application/template/project documents. Unsupported versions are rejected. A future
breaking shape change requires a new schema version and explicit migration; do not
reinterpret an old version silently. Embedded snapshots carry their own schema version.

Template `id` is stable; `version` is a three-component numeric `major.minor.patch`
string identifying a published definition. Selected convention: major for incompatible
slot/naming meaning changes, minor for additive opt-in changes, patch for corrections
that preserve identities. Even patch changes do not silently update saved snapshots.
An explicit update/migration workflow remains undefined. Stage 1 permits one snapshot
per template ID in a project; multiple versions in one project need a later decision.

Schemas check shapes, required properties, primitive types, enums, ranges on individual
numbers, folder variants and `{ext}` presence. Semantic rules deferred to Stage 2:
unique IDs, references resolving, matching reference/snapshot IDs/versions, choice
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

See [template.toml](../examples/template.toml). Metadata and display labels are separate
from stable IDs. Array order controls presentation only. Field kinds are text, choice
(stable choice IDs with display labels), or integer with bounds. Groups refer to an
optional `parent_id`; image types refer to `group_id`.

Each image type has `cardinality.minimum`, `maximum`, `default_count`, and `index_origin`.
Minimum > 0 makes the type required; minimum 0 permits omission. Maximum > 1 is
repeated; `repeat_counts` selects the set's active count within bounds. Active indices
are origin through origin + count − 1. Minimum is the required completion threshold;
an empty active slot beyond it is optional. Singleton slots also have explicit indices.
Padding controls the rendered numeric `{index}` only, never slot identity.

A slot's identity is the tuple `(set_id, image_type_id, index)`, never a label, array
position, filename, or thumbnail. Increasing count adds indices without reindexing
existing assignments. Reducing below occupied indices must require an explicit choice
and preserve recoverable assignments/Undo; do not silently compact or shift images.
The exact UI for inactive assignments belongs to Stage 4 and may require a schema
revision after the core model is reviewed.

Filename patterns reference entered field IDs, `{index}` and `{ext}`. `relative_output_path`
is a folder below the set destination; `.` can mean no extra folder. No format,
copy/rename or preserve-original flags belong to templates. Optional requirements
express width/height and transparency (`any`, `required`, `forbidden`). Semantic checks
will use oriented image dimensions. Synthetic values are not real game conventions.

## Projects and snapshots

See [annotated fixture guide](../examples/README.md) and [project.json](../examples/project.json).
`templates` records ID, version, advisory source locator and complete snapshot. The
snapshot is authoritative for existing sets; the external source is not reapplied on
open. Sets refer to the template ID, contain entered `fields`, `repeat_counts`,
`assignments`, explicit folder mode and optional settings `overrides` (an empty object
means no overrides). Snapshots and reference integrity receive semantic checks later.

`output.root` has a `base` and `path`. Base `project` means the saved JSON file's parent
directory; `absolute` means an absolute platform path. Local asset references use the
same bases. Relative local paths may contain `..` to reference external originals.
Absolute/relative agreement is a later semantic check. Prefer relative references when
practical, but relocation may break external references without making the project invalid.

`output.default_set_folder` is `{"mode":"root"}` or
`{"mode":"pattern","pattern":"{set_id}"}`. Pattern syntax initially reserves
`{set_id}`; other substitutions need a later specification. A set's `output_folder` is:

| Value | Meaning |
| --- | --- |
| `{"mode":"inherit"}` | Use project default folder policy |
| `{"mode":"root"}` | Use shared project output root directly |
| `{"mode":"custom","path":"characters/example"}` | Use this relative subfolder |

Folder override is explicit rather than using null/empty-string ambiguity. Custom and
template-relative paths use portable `/` separators, cannot be absolute or traverse
upward. Resolution is output root → chosen set subfolder → template-relative path →
rendered filename. Full Windows checks (case folding, reserved names, invalid characters,
trailing dots/spaces), symlinks/reparse points, containment and collisions remain later
requirements; a passing schema does not authorise writing to a path.

Project `output.output_format` defaults by convention to
`{"active":false,"format":"preserve"}` and is required explicitly in v1. Other future
choices may be recorded but `active` must remain false. All exports remain preserve
until conversion is implemented. Future set `overrides.output_format` and
`overrides.image_types.<image_type_id>.output_format` follow the same inactive shape;
future precedence is image type → set → project. `output.processing.active` must also
be false. These fields reserve preferences only; extension changes are not conversion.

## Assets, durable storage and missing sources

An asset has independent `id`, `original_name`, `reference`, retained `known_metadata`,
and optional provenance URL. Assignments refer to asset IDs so one asset serves many
slots. Source names never become identity or generated output names. Reference kinds:

- `local`: original user file; no default duplication. Base is project or absolute.
- `managed`: project-relative durable path plus SHA-256 digest. Selected layout is
  `assets/sha256/<digest>`; digest identity avoids source-name collisions and enables
  project-local byte deduplication. Future import must verify bytes before reuse;
  Stage 1 validates digest shape only. Managed files are not thumbnails/cache.
- `exported`: reserved for explicit future finalisation rebinding to verified outputs,
  with project or absolute base. Stage 1 performs no rebinding or deletion.

ID allocation and digest verification are service responsibilities in later stages.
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
