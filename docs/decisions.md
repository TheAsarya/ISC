# Decision history

Status labels: **agreed** means required behaviour from architecture discussion;
**selected** means a Stage 1 implementation choice; **open** needs later resolution.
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
| 2026-12-02 | DEC-009 | selected | Schema version 1 for initial contracts; numeric template versions follow documented compatibility convention; semantic validation deferred to Stage 2. |
| 2026-12-02 | DEC-010 | open | No pre-existing licence. Owner must choose licensing; bootstrap adds none. |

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

- Owner licence choice; Baldur's Gate II edition and all game-specific rules need
  confirmation and actual reference verification before game-ready claims.
- Template update/migration UI, support for multiple versions of one template ID in
  one project, inactive-slot recovery representation, ID allocation and naming grammar
  beyond documented placeholders need later design/architecture review.
- Runtime codec availability, representative frame/page/resolution policy and actual
  browser/Explorer/Q-Dir/FastStone drop payloads need recorded tests.
- Filesystem metadata preservation guarantees, portable output format/extension policy,
  collision review UX and path containment need export-stage verification.
- Managed cleanup/Undo retention and optional finalisation need explicit workflows.
  No retention duration or automatic deletion policy is selected here.
- SVG/HEIC/HEIF/DDS, conversion and other processing, sheet assembly and any web
  migration remain deferred without inventing extra numbered stages.
