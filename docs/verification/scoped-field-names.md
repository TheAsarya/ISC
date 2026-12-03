# Stage 3 scoped field naming: current verification

Historical checkpoint: the [current independent-placeholder contract and verification](independent-identifiers.md)
supersede any exclusive-placeholder, numeric project-format or constraint-preview instructions below.
The recorded checks still describe their original checkpoint.


Verified **2026-12-02** on Windows x64, CPython 3.13.18, PySide6-Essentials/Qt 6.12.1
and Pillow 12.3.0 in the existing repository `.venv`. Stage 3 remains **implemented /
pending owner review**. Stage 4 is **not started**; later stage scope is unchanged.

## Final representation

The [canonical naming map](../configuration.md#final-naming-map) applies directly to
dataclass attributes, schema properties, TOML headers and JSON keys. Projects use
`project_schema_version = 3`, `project_id`, `project_name`; templates use
`template_schema_version = 2`, `template_id`, `template_version`; application settings
use `application_schema_version = 2`. Project entries contain `template` plus optional
`provenance` with concise `source`/`version`. The complete embedded definition remains
authoritative for that project. Its property names equal the standalone TOML definition.

Nested IDs, `display_name`, labels, references and domain-defined field IDs such as
`portrait_stem` stay unchanged. Display-name renaming does not change destinations.
Template rule revision values are retained because filename/slot meaning did not
change; schema declarations identify the revised document contracts independently.
Optional provenance versions remain informational and need not match a template revision.

The schemas and examples were replaced in place. No alternate schemas/examples,
readers, aliases, migrations or compatibility layers exist. There are no backward
compatibility tests. Existing malformed-input tests exercise the current schema only.
The superseded Details-dialog capture was removed; other layout screenshots remain
valid for the unchanged preview interface. Earlier verification counts describe their
own checkpoints rather than establishing support for earlier formats.

## Checks run

| Check | Command / evidence | Result |
| --- | --- | --- |
| Focused core/contracts/examples/Qt | `.venv/Scripts/python.exe -m pytest -q tests/test_core.py tests/test_contracts.py tests/test_examples.py tests/test_desktop.py --basetemp=.tools/test-scoped-final-focused` | **144 passed**, three existing Qt drag-event constructor deprecation warnings |
| Full suite | `.venv/Scripts/python.exe -m pytest -q --basetemp=.tools/test-scoped-final-full --junitxml=.tools/scoped-final.xml` | **266 passed, 1 skipped**, same three warnings |
| Ruff lint | `.venv/Scripts/ruff.exe check .` | Passed |
| Ruff formatting | `.venv/Scripts/ruff.exe format --check .` | Passed |
| All current examples | Six TOML documents and five project JSON files under `examples/`, structural validation plus template/project semantic checks; JSON round trips and authored/embedded template equality | All **11 passed** |
| Build | `.tools/uv.exe build --offline --cache-dir .tools/uv-cache` | Wheel and source archive built |
| Diff whitespace | `git diff --check` | Passed |

Tests used `ISC_REQUIRE_RUNTIME_TESTS=1` and `QT_QPA_PLATFORM=offscreen`. The skip is
the existing Windows directory-symlink privilege case, with separate reparse/no-outside-write
coverage retained. No Qt or required codec tests skipped.

Current-format tests cover scoped keyword creation, round trips, embedded-template
parity/reference resolution, informational provenance, project-title edits preserving
destination plans, unchanged nested/domain names and real Qt create/save/reopen.
Independent display names, duplicate labels, stable assignments, filename generation,
folder drafts across navigation, failed-save handling, persistence, previews, missing
sources and stale-worker protection remain covered by the passing suite. GUI evidence
for this naming-only correction is real offscreen Qt testing; no new native manual
session, codec, target-game or external-application compatibility result is claimed.

CI now structurally validates every current example rather than only the root synthetic
fixtures. Semantic/parity checks run with the full test suite. Runtime features from
later stages, processing/conversion and export remain unimplemented.
