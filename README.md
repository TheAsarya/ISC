# Image Set Creator (ISC)

ISC will be a Python desktop application for preparing consistently named sets of
existing images. A project is an ongoing user-defined collection, normally for a
game or mod; it may hold one character or many sets using different templates.

Stages 1 and 2 are accepted following architecture review of `5f5ec92` and `db70b6d`.
Revised Stage 3 adds the first usable Qt desktop: create/open projects, register templates,
edit sets and naming fields, assign local images, inspect previews/requirements and
save/reopen, including missing sources. Export is not implemented. Review status and
evidence are in [the stage register](docs/stages.md).

The repository reference for implementation is:

- [Requirements](docs/requirements.md): agreed behaviour and stable requirement IDs.
- [Architecture](docs/architecture.md): boundaries and selected design.
- [Configuration](docs/configuration.md): data contracts, identities, paths, examples.
- [Stages](docs/stages.md): fixed scope and acceptance criteria.
- [Decisions](docs/decisions.md): choices, superseded proposals, open questions.
- [AGENTS.md](AGENTS.md): implementation instructions.

## Launch the desktop

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run from the
repository root:

```text
uv sync --locked --extra desktop --extra imaging
uv run isc
```

The File menu and toolbar provide New/Open, Load template, Add set, Save/Save As and
Refresh sources. Project output settings are under the collapsed **Project settings** control; fields,
counts and per-set folders are under **Set settings**. Export is
explicitly unavailable; generated destinations are previews only.

Projects require **project_schema_version 5** and application settings require version **2**.
Template validity is determined by its actual structure and rules. Optional
`template_schema_version` is informational: a template declaring `2`, `3`, another positive
integer, or no declaration is checked identically, without rewriting its annotation.
Repository examples conventionally declare `4`; no version-number match is required. Set **Rename** edits only an independent
display name (duplicates allowed); new sets use the first unused `Set N`. New-project folders
use `{set_name}`; renaming changes folders only under that explicit pattern. Filename fields
remain under **Set settings**, including `portrait_stem` in the BGII EE pack. IDs and
embedded template/provenance details are available on demand through **View → Set details**.
Slot Browse/Clear actions are small accessible icons. See the [current screenshot
walkthrough](docs/verification/stage3-refinements.md). Stage 4 is not started.

In VS Code, select `.venv` as the Python interpreter, choose **ISC desktop** in Run
and Debug, then press **F5**. With the project environment activated, `isc` also works
directly. On Windows, this works even without activation or uv on PATH:

```powershell
.\.venv\Scripts\isc.exe
```

Make synthetic artwork locally and use the existing unverified demonstration template:

```text
uv run isc-sample-images imports/demo-images
```

Load `examples/synthetic_pack.toml` from the GUI, add two sets, and browse/drop those PNG,
JPEG and WebP files onto slots. See the [walkthrough and screenshots](docs/verification/stage3.md)
for the complete acceptance sequence and actual decoder evidence. No artwork is downloaded.

Four [researched GUI examples](examples/README.md) are also available: BGII Enhanced
Edition and original-edition portraits, a Wesnoth 1.18.0 Spearman artwork subset, and
SillyTavern 1.19.1 expressions. For example:

```powershell
.\.venv\Scripts\isc.exe examples/bg2-enhanced/lyra_portraits.json
```

Each folder provides a template, an empty-assignment sample project and a source guide.
Save a personal copy outside `examples/`, then assign your own images. These are
documentary-researched preparation recipes, not game-ready export or compatibility
claims. This limited early delivery of Stage 7 template authoring does not start Stage 4
or complete Stage 7. Stage 3 remains implemented / pending owner inspection.

## Development and validation

Use [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.13.
The supported range is 3.13.x, selected for modern standard-library TOML support
and a bounded interpreter target. `.python-version` selects that minor release;
`uv.lock` pins resolved packages. Qt and Pillow remain optional so core-only checks
need neither a display nor those libraries. The desktop extra uses PySide6-Essentials
(Qt Widgets), avoiding unused WebEngine/add-on downloads. Codec support is limited to
the actual environment/results recorded in the verification report; packaged support
has not been verified.

From the repository root, in PowerShell or a POSIX shell:

```text
uv python install 3.13
uv sync --locked --extra desktop --extra imaging
uv run python -c "import isc; print(isc.__file__)"
uv run isc --help
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run isc-validate application examples/application.toml
uv run isc-validate template examples/synthetic_pack.toml
uv run isc-validate project examples/example_project_01.json
uv run isc-preview examples/example_project_01.json
uv build
```

`uv sync` creates the repository-local `.venv` and installs the package editably.
For all image/GUI tests, install both extras as above and run `uv run pytest`.
The runtime CI job sets `ISC_REQUIRE_RUNTIME_TESTS=1` so missing runtime dependencies
fail rather than skip; required PNG/JPEG/WebP codec tests never skip missing codecs.
For explicitly core/storage-only validation without extras:

```text
uv sync --locked
uv run pytest tests/test_contracts.py tests/test_core.py tests/test_planning.py tests/test_preview.py tests/test_persistence.py tests/test_assets.py
```

An ordinary test run without optional extras reports their runtime modules as skipped
with an install reason. CI has a core job and an imaging/offscreen-Qt job, both on Linux.
Native Windows desktop verification is documented separately.

`isc-preview` distinguishes structural validity from semantic integrity and readiness.
It lists assignment completion and destination previews, leaving `{ext}` unresolved
because no image inspection has occurred. Exit codes: 0 for structurally valid projects
without integrity errors (readiness may be incomplete), 1 for loading/structure errors,
2 for semantic integrity errors. It performs no export or source-file checks. `isc`
now launches the GUI; `isc-preview` keeps its existing lexical-only behaviour.

For core APIs and an in-memory editing example, see [architecture](docs/architecture.md).
For naming, text constraints and planning limits, see [configuration](docs/configuration.md).
`src/isc/core`, `services`, and `desktop` preserve the intended boundaries.
Schemas ship inside `src/isc/schemas`; `examples/` contains synthetic regression data
and researched preparation templates with empty sample projects, without third-party artwork.
Keep real projects, imports, and exports in ignored `projects/`, `imports/`,
`assets/`, and `exports/` directories or outside the checkout. JSON files (`*.json`)
are ignored throughout the checkout except under `src/isc/` and `examples/`, where
package contracts and synthetic examples are versioned. Personal project filenames
can end in ordinary `.json`; no `.isc.json` suffix is required. Keep personal data
out of those two exception folders. Other data files elsewhere are not automatically
ignored, and already tracked JSON stays tracked; inspect `git status` before commit.

No licence existed at bootstrap. Choosing a project licence remains an owner
decision; no permission grant is implied by this repository bootstrap.

## Final Stage 3 controls

The [Wesnoth example](examples/wesnoth-1.18/README.md) demonstrates manual frame
identifiers, copyable field descriptions and set-name folders. Its saved sample supplies
frame values 1/2/3; a newly added set deliberately leaves them unfilled. Edit each frame's
identifier on its card; Active slot counts still determines quantity. Representable identifiers outside constraints
retain filename previews and advisory warnings. Missing/unusable identifiers remain unresolved. Adjacent feedback explains
constraints. Slots stay in template order and do not reorder when identifiers change.

Project and template file dialogs remember separate directories across restarts. New
and Save As offer Overwrite/Rename/Cancel for existing files; Rename reopens selection
with the attempted filename. Failed/cancelled operations keep current edits. Ordinary
Save updates its file directly. See the [walkthrough/screenshots and checks](docs/verification/stage3-final.md).

Descriptions start hidden. Use the information button next to Browse and Clear in each
image preview box to show/hide labelled field help. Expanded descriptions stay selectable
and copyable. Set settings retains its inputs and validation feedback, without description
buttons or panels.

Manual text/integer definitions can optionally provide a literal `default`. Each newly
created slot receives that same value, including after increasing Active slot counts;
it is never incremented or reapplied on load/refresh. Existing/cleared values remain.
In a new synthetic-template set, increase the optional Badge count to 1 to try default
text `"01"`. Clear its identifier before reducing the count again. Repeated defaults can
produce collisions, which remain explicit. Wesnoth intentionally omits defaults because
its frames require distinct 1/2/3 values. See [contract](docs/configuration.md#manual-identifier-defaults-stage-3)
and [verification](docs/verification/manual-defaults.md). Export/advisory-validation behaviour
is unchanged; the Stage 6 advisory-constraint requirement is recorded for later work.

Image types can define an editable `type_variable` without an extra selector. `{index}`
still numbers slots, and filenames may use both placeholders. Representable unusual values
produce names and advisory warnings; missing/unusable values and unsafe paths stay separate.
Wesnoth now demonstrates a shared image-type description above its ranged-frame previews,
opened with its information button. See [current walkthrough](docs/verification/independent-identifiers.md).
