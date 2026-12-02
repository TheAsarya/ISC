# Architecture and Stage 1 boundary

The canonical behaviour is in [requirements](requirements.md); this document records
the intended architecture and selected bootstrap design, not completed runtime work.

## Boundaries

| Package | Responsibility | Stage 1 contents |
| --- | --- | --- |
| `isc.core` | Project/template models, stable slots, naming, requirements validation, export planning | Boundary only |
| `isc.services` | Persistence, asset management, decoders, downloads, thumbnails, export execution | Parsed-document loader and JSON Schema validator only |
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

Windows-safe path containment, source inspection, semantic validation and filesystem
metadata preservation require later implementation and verification. Stage 1 schemas
provide basic relative-path structure, not a security guarantee for filesystem writes.
