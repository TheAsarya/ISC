# Stage 3 correction: content-based template validity

Historical checkpoint: the [current independent-placeholder contract and verification](independent-identifiers.md)
supersede any exclusive-placeholder, numeric project-format or constraint-preview instructions below.
The recorded checks still describe their original checkpoint.


Verified 2026-12-03 on Windows x64, CPython 3.13.18, PySide6-Essentials/Qt 6.12.1
and Pillow 12.3.0 in the existing repository `.venv`. Stage 3 remains **implemented /
pending owner inspection**; Stage 4 is **not started**.

## Correction and boundary

`template_schema_version` is now optional positive-integer informational metadata,
not an exact-version admission gate. Standalone and embedded definitions are checked
against the same current content schema and semantic rules. Supplied annotations
(including 2 or 999) and omissions round-trip unchanged; no default is inserted.
Example declarations remain 3 by convention, not necessity. Models/codecs do not
select readers, rewrite annotations or migrate representations. Unsupported properties,
wrong types and invalid operational definitions still fail. Project/application version
gates remain 4/2. Template rule revision `template_version` retains its existing semantics.

The GUI and structural-validation CLI now present malformed-template errors using the
document property location/problem rather than dumping JSON Schema internals. Schema
validation remains the single structural validator; core domain checks are unchanged.
The original strict gate in earlier verification checkpoints is explicitly superseded
by DEC-029 and the current requirements/configuration documentation.

## Checks actually run

Tests set `ISC_REQUIRE_RUNTIME_TESTS=1` and `QT_QPA_PLATFORM=offscreen`.

| Check | Command / evidence | Result |
| --- | --- | --- |
| Focused contracts/core/examples/Qt | `.venv/Scripts/python.exe -m pytest -q tests/test_contracts.py tests/test_core.py tests/test_examples.py tests/test_desktop.py --basetemp=.tools/template-annotation-focused --maxfail=4` | **171 passed**, 3 existing Qt drag-event constructor deprecation warnings |
| Full suite | `.venv/Scripts/python.exe -m pytest -q --basetemp=.tools/template-annotation-full --junitxml=.tools/template-annotation-full.xml` | **316 passed, 1 skipped**, same 3 warnings |
| Ruff | `.venv/Scripts/ruff.exe check .`; `.venv/Scripts/ruff.exe format --check .` | Passed |
| Current examples | All six TOMLs/five JSONs: structural/semantic validation, project round trips and authored/embedded equality | **11 passed** |
| Build | `.tools/uv.exe build --offline --cache-dir .tools/uv-cache` | Wheel and source distribution built |
| Packaged contracts | Inspected built wheel schemas: embedded equals standalone, annotation optional and has no const gate | Passed |
| Whitespace | `git diff --check` | Passed |

New checks exercise omission and annotations 1/2/3/999, exact annotation preservation,
standalone/embedded parity, malformed definitions still rejected independently of their
annotation, structural type validation for annotations, real Qt registration/add-set/
save/reopen with 2/999/omission, and useful GUI feedback without a schema dump.
Existing integrity/readiness, destination, assignment, folder-draft, failed-save,
missing-source and worker protections remain covered by the passing full suite.

The skip remains the host's missing Windows directory-symlink privilege, with separate
reparse/no-outside-write coverage retained. No Qt or required-codec checks skipped.
No dependencies changed. Build hardlink warnings fell back to copying. GUI evidence is
actual offscreen Qt testing; native control was not resumed and no new screenshots,
external-application compatibility or codec-support claim is made for this correction.
Restart ISC to use the updated schema and retry loading the unchanged valid template.
