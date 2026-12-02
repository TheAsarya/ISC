# Image Set Creator (ISC)

ISC will be a Python desktop application for preparing consistently named sets of
existing images. A project is an ongoing user-defined collection, normally for a
game or mod; it may hold one character or many sets using different templates.

Stage 1 is accepted following architecture review of `5f5ec92`. Stage 2 adds typed
core models, editing operations, semantic validation, stable slots and lexical
destination plans. There is no GUI, image import/inspection, or export execution.
Review status and verification evidence are in [the stage register](docs/stages.md).

The repository reference for implementation is:

- [Requirements](docs/requirements.md): agreed behaviour and stable requirement IDs.
- [Architecture](docs/architecture.md): boundaries and selected design.
- [Configuration](docs/configuration.md): data contracts, identities, paths, examples.
- [Stages](docs/stages.md): fixed scope and acceptance criteria.
- [Decisions](docs/decisions.md): choices, superseded proposals, open questions.
- [AGENTS.md](AGENTS.md): implementation instructions.

## Development

Use [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.13.
The supported range is 3.13.x, selected for modern standard-library TOML support
and a bounded interpreter target. `.python-version` selects that minor release;
`uv.lock` pins resolved packages. Qt and Pillow are optional and unverified here.
No system Python activation or display is needed for bootstrap checks.

From the repository root, in PowerShell or a POSIX shell:

```text
uv python install 3.13
uv sync --locked
uv run python -c "import isc; print(isc.__file__)"
uv run python -m isc
uv run isc
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run isc-validate application examples/application.toml
uv run isc-validate template examples/template.toml
uv run isc-validate project examples/project.json
uv run isc-preview examples/project.json
uv build
```

`uv sync` creates the repository-local `.venv` and installs the package editably.
`uv sync --locked --extra desktop --extra imaging` is reserved for later runtime
work; dependency resolution alone proves no codec or external-app compatibility.
CI runs the implemented checks without these extras.

`isc-preview` distinguishes structural validity from semantic integrity and readiness.
It lists assignment completion and destination previews, leaving `{ext}` unresolved
because no image inspection has occurred. Exit codes: 0 for structurally valid projects
without integrity errors (readiness may be incomplete), 1 for loading/structure errors,
2 for semantic integrity errors. It performs no export or source-file checks.

For core APIs and an in-memory editing example, see [architecture](docs/architecture.md).
For naming, text constraints and planning limits, see [configuration](docs/configuration.md).
`src/isc/core`, `services`, and `desktop` preserve the intended boundaries.
Schemas ship inside `src/isc/schemas`; `examples/` contains only synthetic data.
Keep real projects, imports, and exports in ignored `projects/`, `imports/`,
`assets/`, and `exports/` directories or outside the checkout. Arbitrarily named
data elsewhere is not automatically ignored; inspect `git status` before commit.

No licence existed at bootstrap. Choosing a project licence remains an owner
decision; no permission grant is implied by this repository bootstrap.
