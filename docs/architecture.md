# Architecture and implemented core boundary

The canonical behaviour is in [requirements](requirements.md); this document records
the intended architecture, bootstrap design and Stage 2 core APIs. Image services,
desktop workflows and export execution remain future work.

## Boundaries

| Package | Responsibility | Implemented contents (Stages 1–2) |
| --- | --- | --- |
| `isc.core` | Project/template models, stable slots, naming, requirements validation, export planning | Typed dataclasses, data codec, semantic issues, editing operations, slots, naming and lexical destination planning |
| `isc.services` | Persistence, asset management, decoders, downloads, thumbnails, export execution | Parsed-document loader, JSON Schema boundary, model adapters and read-only preview CLI |
| `isc.desktop` | Qt Widgets presentation and user interaction | Boundary only; no GUI |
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

The entry point prints an accurate bootstrap status and exits. It is not a GUI shell.
`isc-validate` loads one explicitly selected contract and validates structure only.
It does not evaluate patterns, generate slots, check cross-references, touch source
images, resolve destinations, or perform migrations. Tests validate actual fixture
data and reject malformed alternatives; they do not simulate future image services.

## Future data flow (required intent, not implemented)

Project persistence retains snapshots and unresolved references. Core models derive
slots and a reviewable export plan. Services inspect images and execute a validated
copy plan; desktop shows previews, errors, omissions and conflict choices. Background
work and bounded thumbnail cache keep the UI responsive. Managed assets are durable
project data, separate from disposable previews. Shared references and Undo constrain
cleanup. Export/finalisation must not invalidate an ongoing collection.

Source inspection, filesystem containment and metadata preservation require later
implementation and verification. Structural schemas and lexical planning are not a
security guarantee or permission for filesystem writes.

## Stage 2 APIs and ownership

`core.models` contains dataclasses for templates, fields/choices, groups, image types,
cardinality, saved snapshots, projects/sets, assets/references and slot identities.
Models assume the application boundary has checked JSON-compatible structure. They
are not a replacement structural validator. Templates and leaf records are frozen;
project/set collections are mutable. Do not edit them concurrently. No Qt, Pillow,
network client or filesystem service is imported by core.

`services.projects.parse_project/parse_template` reuse structural schema validation
then call pure `core.codec` conversion. `project_data` returns structurally validated,
detached data. `to_data` and the pure decoders do no I/O. They preserve array order,
omitted optional properties, all supported references/metadata/provenance, inactive
preferences and snapshots. They neither enforce export readiness nor discard integrity
errors; callers must inspect `validate_project` before relying on references. Direct
dataclass construction and pure decoders are for structurally valid inputs; application
input must go through the service boundary. File-writing workflows remain Stage 3.

`core.validation.validate_template/validate_project` return structured `Issue` objects,
with `integrity` or `readiness` category and project/set/template/type/index/field
locations as applicable. Definitions/references, defaults, ranges and placeholders
are checked separately from actual source availability. Readiness does not gate saving.

`core.operations` provides `create_project`, `register_template`, `register_asset`
(metadata only), `add_set`, `update_field`, `assign_asset` (replace or clear using None),
`change_count` and `change_folder`. IDs are supplied by callers as schema-valid stable
identifiers, independently of display names. Operations return `EditResult.accepted`,
structured issues and affected slot IDs; rejected operations leave state unchanged.
Invalid entered field values may be retained as readiness issues. Snapshot registration
rejects an already registered ID; it never implements an implicit template migration.

`core.slots.generate_slots` uses explicit counts or snapshot defaults, in stable
image-type-ID/index order. `core.planning.build_plan(project, extensions)` sorts sets
by ID, retains root separately, lists every active slot, references and relative
previews, reports assignment completion and detects lexical collisions. Entries with
unresolved data remain present; unusable template references/counts produce explicit
issues rather than guessed slots. `lexically_ready` means only that this entry has an
asset ID, resolved relative destination and no applicable issues. Inspect plan-wide
issues as well; future execution must independently inspect all sources/outputs.

```python
from isc.core.models import PathReference
from isc.core.operations import create_project, register_template, add_set, update_field
from isc.core.validation import validate_project
from isc.services.contracts import load_document
from isc.services.projects import parse_template, project_data
from pathlib import Path

project = create_project("my-project", "Ongoing collection", PathReference("project", "../exports"))
template = parse_template(load_document(Path("examples/template.toml")))
assert register_template(project, template, "examples/template.toml").accepted
assert add_set(project, "character-001", template.id).accepted
assert update_field(project, "character-001", "name", "Example").accepted
issues = validate_project(project)  # Empty required artwork is readiness, not corruption.
data = project_data(project)  # JSON-compatible, no file is written.
```

The preview CLI reads only the explicitly requested configuration. It never follows
snapshot source locators, probes asset paths or treats known metadata as fresh inspection.

## Issue codes

Codes are stable caller-facing identifiers; message wording may improve. Locations
identify project/set/template/image-type/index/field where relevant, while messages
name other offending references. More than one issue may describe a single input.

| Category | Codes |
| --- | --- |
| Identity/reference integrity | `duplicate_id`, `snapshot_mismatch`, `unknown_template`, `unknown_asset`, `unknown_image_type`, `unknown_field`, `duplicate_assignment`, `inactive_assignment`, `invalid_reference_base`, `invalid_output_root` |
| Template/count integrity | `reserved_field_id`, `invalid_field_range`, `invalid_regex`, `invalid_default`, `unknown_group`, `group_cycle`, `invalid_cardinality`, `invalid_filename_pattern`, `invalid_template_path`, `invalid_count`, `invalid_folder_pattern` |
| Editing/readiness | `missing_field`, `invalid_field`, `incomplete_image_type`, `invalid_set_folder`, `unassigned_slot`, `unresolved_extension`, `unresolved_naming_value`, `invalid_naming_pattern`, `invalid_destination`, `destination_collision` |
| Rejected operations | `invalid_edit_target`, `inactive_slot`, `occupied_count_reduction`, plus applicable reference/count/folder codes above |

Rejected-edit issues describe an invalid requested operation, not a mutation of the
stored project's validity. No unavailable-file issue is manufactured by core: source
availability and image validity are explicitly unchecked until later services exist.
