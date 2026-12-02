# Canonical stage register

Numbering is fixed. Acceptance criteria describe each stage's intended completion,
not an assertion that later work exists. Later features remain unnumbered backlog.

| Stage | Scope and acceptance criteria | Status |
| --- | --- | --- |
| **1 — Repository, Documentation, and Schemas** | uv/local environment, supported Python, src package, truthful status entry point, Ruff/pytest/CI, canonical docs, parsed-data schemas and synthetic fixtures. Installation/import/entry point, lint, formatting, positive/negative contract tests and unresolved-source validation pass. No future domain or GUI runtime. | Implemented / pending architecture review |
| **2 — Core Project and Template Model** | Qt-independent models, stable IDs and slot generation, naming fields/options/counts, semantic requirements and snapshot use. Test references, ranges, identity preservation, project round-trips with missing sources and deterministic names. Define explicit template update boundaries without silently applying external edits. | Not started |
| **3 — Managed Assets and Image Inspection** | Durable browser-managed data, local references, deduplication, retained unresolved metadata, content-based format inspection, orientation and representative preview policy, bounded cache. Test source-name collisions/shared assets, missing sources and actual codec matrix; do not infer support from dependencies. | Not started |
| **4 — Desktop Editing Workflow** | Qt Widgets project/set navigation, dynamic forms, slots/previews/counts, completion/validation, browse/local assignment, replacement/Undo, missing-source recovery, filters and compact/lazy display. Verify stable identity and responsiveness across view/count changes. | Not started |
| **5 — External Drag-and-Drop Compatibility** | Integrate source-supplied paths/image bytes/download URLs, background work, clear unsupported-page/download failures, ordered multi-drop and excess reporting. Record actual browser, Explorer, Q-Dir and FastStone versions/payloads/results; claims limited to tests. | Not started |
| **6 — Export and Collision Handling** | Full plan before writes, byte/metadata-preserving copy, cross-set and Windows-safe destination checks, identical-skip/differing-output review, explicit duplicate-slot resolution, partial export with omissions. Verify sources survive and incomplete export is not called complete. No extension-only conversion. | Not started |
| **7 — Example Templates and Large-Set UI** | Verify appropriate BGII edition/portrait rules, Wesnoth artwork/repeats, SillyTavern expressions/variants; Dwarf Fortress representative scale fixture. Record sources/limitations; do not claim a complete DF exporter or universal game rules. Exercise large-set lazy UI. | Not started |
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
| Fixtures | `uv run --locked isc-validate application examples/application.toml`; corresponding `template examples/template.toml` and `project examples/project.json` | All three passed; embedded snapshot equals authored template |
| Package resources | `uv build --offline`; `uv venv .tools/wheel-check`; `uv pip install --python .tools/wheel-check/Scripts/python.exe dist/image_set_creator-0.1.0-py3-none-any.whl` | Source archive and wheel built; clean wheel install passed; isolated Python import, project validation using packaged schema, and status entry point passed |

The host did not have usable Python/uv commands on PATH. uv and Python were installed
for this work, with uv caches/tooling kept in ignored `.tools/`; documented developer
commands assume uv is on PATH. Network-restricted dependency attempts failed initially;
approved network access completed setup. An offline clean-wheel install lacked a cached
dependency; online installation then passed. No outstanding environment blocker remains
for these checks. Build archive contents were inspected: schemas included, local tools,
caches and environments excluded.

CI is configured for bootstrap checks on Linux. A hosted CI run has not been verified
in this local record. Qt, Pillow, codecs and external drag sources were not installed
or tested; no corresponding compatibility claim is made. Architecture review remains
pending. Stages 2–8 remain not started.

## Deferred features (no new numbered stages)

Source renaming; conversion, resizing/cropping/compositing/frame extraction/sheet
assembly; SVG/HEIC/HEIF/DDS; managed cleanup and optional per-set finalisation;
explicit template migration workflow; browser interface/backend. Future sheet export
must permit multiple slots contributing to one image. Schedule these through explicit
scope decisions without renumbering the canonical register.
