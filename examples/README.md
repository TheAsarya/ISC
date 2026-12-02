# ISC examples

## Practical GUI trials (limited early example delivery)

These researched examples use the existing template/project contracts. Each folder
contains `template.toml`, one self-contained project JSON with a matching snapshot,
and a guide recording primary sources, access dates, author choices and limitations.
No images are bundled or downloaded; all assignments/assets start empty. Source review
does not establish an in-game/import test. All four keep `illustrative-unverified`
metadata with explicit documentary evidence in `verification_notes` and the guides.

| Target / guide | Open this project | What to inspect |
| --- | --- | --- |
| [BGII Enhanced Edition](bg2-enhanced/README.md) | `examples/bg2-enhanced/lyra_portraits.json` | Manual L/M/S sizes, stem and suffixes, optional M/S counts |
| [BGII original: Shadows of Amn](bg2-original/README.md) | `examples/bg2-original/lyra_portraits.json` | Distinct original S/L pair, size feedback, 1–7-letter stem |
| [Wesnoth 1.18.0 Spearman subset](wesnoth-1.18/README.md) | `examples/wesnoth-1.18/spearman_artwork.json` | Base sprite, three ordered ranged files, optional portrait, transparency checks |
| [SillyTavern 1.19.1 expression starter](sillytavern-1.19/README.md) | `examples/sillytavern-1.19/elara_expressions.json` | Seven optional baseline emotions, two joy variants, character folder vs expression filenames |

From the repository root, launch `.\.venv\Scripts\isc.exe` and choose **Open project**,
or supply a project path as a command argument. `uv run isc <project-path>` is equivalent.
To start from a template instead: **New project** → choose a personal JSON outside
`examples/` → **Load template** → select the folder's `template.toml` → **Add set**.
Browse/drop your own images one per slot. Templates require no manual JSON edits.
Use **Save As** to `projects/` or outside the checkout before editing a sample;
JSON inside `examples/` is deliberately eligible for Git. Committed output roots
are ignored staging folders under `exports/`, not live application directories.

Unassigned slots intentionally show `{ext}`. Assigning an inspected image supplies
its real suffix; PNG remains PNG even when the target workflow needs BMP. Formats,
bit depths and DPI cannot be enforced by these templates. ISC exports/converts
nothing yet. No runtime, schema or game integration was added for these examples.

Check all new packs and snapshots with `uv run pytest -q tests/test_examples.py`;
`uv run pytest -q tests/test_desktop.py` exercises GUI opening, personal saving and
new-project template loading when desktop/imaging extras are installed. Actual local
evidence is in [the example verification record](../docs/verification/practical-examples.md).
Stage 3 remains implemented / pending owner GUI review. Stage 7's broader compatibility,
Dwarf Fortress and large-set UI work remain undelivered; Stage 4 is not started.

## Preserved synthetic regression fixtures

The root `template.toml`, `application.toml` and `example_project_01.json` are synthetic
contract fixtures. None is game-ready. `template.toml` and the project's embedded snapshot
describe the same definition. TOML comments annotate authored settings; this section annotates JSON.

`example_project_01.json` contains two sets using one snapshot. Alpha inherits the project's
`{set_id}` subfolder policy; beta uses `characters/beta`. The alternative
`{"mode":"root"}` uses the shared output root directly (covered by tests).
Inactive output format settings reserve future conversion preferences; preserve is
the default. No format setting performs conversion.

Both sets share assets. Two unrelated assets have the original name `image.png`.
`local-a` references an external original relative to the project file's directory.
`browser-a` demonstrates durable project-managed, content-addressed storage and URL
provenance. Its digest is illustrative, not a claim about real bytes.
`missing-a` deliberately points to `missing/lost.png`. All paths are intentionally
unresolved; these files must validate without image existence checks.

`known_metadata` is retained knowledge, not verified current file state. A missing
state is derived when resolving references later, rather than persisting a stale
boolean. No examples are downloaded, decoded, exported, or cleaned up in Stage 1.
