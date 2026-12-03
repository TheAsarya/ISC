# Stage 3: optional literal defaults for manual identifiers

Historical checkpoint: the [current independent-placeholder contract and verification](independent-identifiers.md)
supersede any exclusive-placeholder, numeric project-format or constraint-preview instructions below.
The recorded checks still describe their original checkpoint.


Verified 2026-12-03 on Windows x64, CPython 3.13.18, PySide6-Essentials/Qt 6.12.1
and Pillow 12.3.0 in the existing repository `.venv`. Stage 3 remains **implemented /
pending owner review**. No later stage is started or accepted by this refinement.

## Implementation

Manual `type_variable` supports optional literal `default` for both existing kinds:
text/string and integer. Schema checks its declared type; `TypeVariable.as_field`
passes it to the existing ordinary field-definition checks (regex full match, lengths,
required nonempty text and integer bounds). No structural rules are duplicated.
Generic codecs preserve optional defaults and saved values without initialising them.

Only core set creation and newly added internal indices during count increases apply
defaults. Every newly created slot independently receives the exact literal: integer
3 means 3/3/3, and text `"007"` keeps all zeros. Integer zero is not mistaken for omission.
Omitted defaults leave values unfilled. Existing/edited/cleared values never refill on
load, form rebuild, navigation, source refresh or a count increase affecting other slots.
Removed empty slots, if recreated, are new creations; no inactive-slot retention is added.
Stable slot/assignment identities, automatic numbering, reduction protections and collision
reporting remain. Repeated defaults never silently rename/increment to avoid collisions.
The GUI reads the stored core values; no separate GUI defaulting path was needed.

The synthetic template's optional Badge demonstrates `default = "01"`, with initial
count zero. Its authored rule revision is 2.0.0 and the matching saved example embeds
that same definition/provenance revision. Active portrait/expression fixtures keep their
existing automatic names and identities. Wesnoth intentionally omits defaults because
its researched 1/2/3 frame names must differ. No art was downloaded or bundled.

Project schema stays 4 and application schema 2; template revision annotation remains
optional/informational, with examples declaring 3. The current schema is updated in place,
standalone and embedded. No aliases, old representations, migrations or readers added.

## Checks actually run

Tests use `ISC_REQUIRE_RUNTIME_TESTS=1` and `QT_QPA_PLATFORM=offscreen` for GUI/runtime checks.

| Check | Command / evidence | Result |
| --- | --- | --- |
| Focused manual defaults | `.venv/Scripts/python.exe -m pytest -q tests/test_manual_defaults.py --basetemp=.tools/default-core --maxfail=4` | **20 passed** |
| Focused Qt | `.venv/Scripts/python.exe -m pytest -q tests/test_desktop.py -k "default or manual_controls" --basetemp=.tools/default-gui --maxfail=4` | **5 passed**, 50 deselected |
| Existing core/contracts/manual behaviour | `.venv/Scripts/python.exe -m pytest -q tests/test_core.py tests/test_contracts.py tests/test_stage3_final.py --basetemp=.tools/default-initial --maxfail=4` | **131 passed** |
| Full suite | `.venv/Scripts/python.exe -m pytest -q --basetemp=.tools/manual-default-full --junitxml=.tools/manual-default-full.xml` | **340 passed, 1 skipped**, 3 existing Qt drag-event constructor deprecation warnings |
| Ruff | `.venv/Scripts/ruff.exe check .`; `.venv/Scripts/ruff.exe format --check .` | Passed |
| Fixtures | All six authored TOMLs and five project JSONs: structural/semantic validation, project round trips and authored/embedded equality | **11 passed** |
| Build | `.tools/uv.exe build --offline --cache-dir .tools/uv-cache` | Wheel and source distribution built |
| Built artifacts | Standalone/embedded schema parity, both kind-specific default types, `.tools`/`.venv`/personal editor-setting exclusions | Passed |
| Whitespace | `git diff --check` | Passed |

Tests cover literal text/integer/zero defaults, multiple initial slots with non-one origins,
count growth, omitted defaults, definition/type errors, unsupported kinds, cleared/edited
values, round trips, saved missing-value omission, assigned-image stability, protected counts,
duplicate destination reporting, automatic numbering and real Qt creation/count/navigation/
source-refresh/save/reopen. The skip is the existing Windows directory-symlink privilege
case; separate reparse/no-outside-write coverage remains. No required codec/Qt test skipped.
No dependencies changed. Build hardlink warnings fell back to copying. GUI evidence is
offscreen testing of the actual widgets; no new native, packaged-runtime, external-application
or codec-support claim is made. Existing user data/editor settings were not changed.

## Stage 6 non-regression requirement and limits

REQ-EXP-05 records that manual constraint violations remain advisory: an entered integer
15 outside recommended bounds 1–12 must still produce `frame-15.{ext}` and must not alone
block export. Unsafe components, traversal/unsafe paths and collisions remain protected.
This task does not implement export or change advisory validation/current preview handling.
Current Stage 3 invalid-value preview behaviour is unchanged; Stage 6 must explicitly verify
the required naming/export distinction. This is a documented future acceptance requirement,
not a claim that the current application exports or renders out-of-bounds values that way.

To try the default now, restart ISC, create a set from `examples/synthetic_pack.toml`,
expand Set settings and increase Badge count from 0 to 1. Its editable Badge code starts
at `01`. Clear it before reducing the count. Editing an external template never silently
updates an existing project's saved definition; no template-update workflow was added.
