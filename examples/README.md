# ISC examples

## Practical GUI trials (limited early example delivery)

These researched examples use the existing template/project contracts. Each folder
contains a descriptively named TOML template, one self-contained project JSON with a matching embedded template,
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
`examples/` → **Load template** → select the folder's named TOML template (listed below) → **Add set**.
Browse/drop your own images one per slot. Templates require no manual JSON edits.
Use **Save As** to `projects/` or outside the checkout before editing a sample;
JSON inside `examples/` is deliberately eligible for Git. Committed output roots
are ignored staging folders under `exports/`, not live application directories.

Unassigned slots intentionally show `{ext}`. Assigning an inspected image supplies
its real suffix; PNG remains PNG even when the target workflow needs BMP. Formats,
bit depths and DPI cannot be enforced by these templates. ISC exports/converts
nothing yet. No runtime, schema or game integration was added for these examples.

Check all new packs and embedded templates with `uv run pytest -q tests/test_examples.py`;
`uv run pytest -q tests/test_desktop.py` exercises GUI opening, personal saving and
new-project template loading when desktop/imaging extras are installed. Actual local
evidence is in [the example verification record](../docs/verification/practical-examples.md).
Stage 3 remains implemented / pending owner inspection. Stage 7's broader compatibility,
Dwarf Fortress and large-set UI work remain undelivered; Stage 4 is not started.

## Preserved synthetic regression fixtures

The root `synthetic_pack.toml`, `application.toml` and `example_project_01.json` are synthetic
contract fixtures. None is game-ready. `synthetic_pack.toml` and the project's embedded embedded template
describe the same definition. TOML comments annotate authored settings; this section annotates JSON.

`example_project_01.json` contains two sets using one embedded template. Alpha inherits the project's
`{set_id}` subfolder policy; beta uses `characters/beta`. The alternative
`{"mode":"root"}` uses the shared output root directly (covered by tests).
Inactive project format settings inherit the template; active overrides and image-type
formats now drive real conversion. Omitted template formats preserve inspected encoding.

Both sets share assets. Two unrelated assets have the original name `image.png`.
`local-a` references an external original relative to the project file's directory.
`browser-a` demonstrates durable project-managed, content-addressed storage and URL
provenance. Its digest is illustrative, not a claim about real bytes.
`missing-a` deliberately points to `missing/lost.png`. All paths are intentionally
unresolved; these files must validate without image existence checks.

`known_metadata` is retained knowledge, not verified current file state. A missing
state is derived when resolving references later, rather than persisting a stale
boolean. No examples are downloaded, decoded, exported, or cleaned up in Stage 1.

## Current project and preview workflow

Projects use **project_schema_version 6 only**. All committed projects have required set display names
independent of filename fields; templates are embedded as embedded templates with optional
informational provenance. Earlier project formats are rejected; there is no migration.

| Pack | Authored template |
| --- | --- |
| BGII EE | `bg2-enhanced/bg2_enhanced_player_portraits.toml` |
| BGII original | `bg2-original/bg2_original_player_portraits.toml` |
| Wesnoth | `wesnoth-1.18/wesnoth_spearman_javelin.toml` |
| SillyTavern | `sillytavern-1.19/sillytavern_starter_expressions.toml` |
| Synthetic regression | `synthetic_pack.toml` |

Use **Rename** or double-click a set to change its display name. Names can duplicate;
new sets receive the first unused `Set N`. The label never changes filename fields,
IDs or assignments. Open **Set settings** for fields/counts/folders, and **Project
settings** for output configuration; both start collapsed. The EE example uses
`portrait_stem` for filenames, independent of its display name. Slot Browse/Clear
icons have tooltips and accessible names. IDs/provenance are under **View → Set details**.
The real-example [refinement walkthrough and screenshots](../docs/verification/stage3-refinements.md)
show the current GUI; earlier screenshots/verification are historical evidence.

Authored templates use `template_schema_version = 4`, `template_id` and
`template_version`; project entries store that same definition under `template`.
See the [final ISC naming map](../docs/configuration.md#final-naming-map) for current authoring keys.

The Wesnoth pack now demonstrates authored field descriptions, independently editable
manual frame identifiers and `{set_name}` staging folders. See its guide before changing
frame values: the sample's explicit 1/2/3 values match the pinned WML, and other values
require corresponding WML edits. Newly added manual slots without a declared default start blank. Other packs retain
automatic numbering and their explicit folder policies. Native controls/recovery and
verification are covered in [the final Stage 3 walkthrough](../docs/verification/stage3-final.md).

`template_schema_version = 4` in these examples is an informational authoring annotation,
not a loading requirement. Omit it or use another positive integer without changing
content validation. Standalone and saved embedded definitions preserve that value/omission;
actual invalid definitions still fail. Project/application schema gates are unchanged.

The synthetic pack revision 2.0.0 changes its optional Badge to manual text with literal
`default = "01"`. Badge counts still start at zero: increase to 1 to see `01` without
editing JSON. Its saved synthetic project embeds the identical definition; no values are
backfilled on opening it. Portrait/expression types keep automatic numbering. The badge
untouched generated identifier can be removed immediately; edited identifiers, assigned images
and customised processing require a reviewed confirmation before reduction.
Text/integer defaults initialise only new slots; multiple new slots receive the same literal,
with no incrementing or collision fixes. The existing Wesnoth manual frames deliberately
omit defaults so the researched sequence is not populated with identical filenames.

The current browser-import/export scope can prepare a fresh-source review from File →
Export selected set / Export project. Save a personal copy first. Outputs preserve actual
bytes when untouched; explicit effective PNG/JPEG/WebP/BMP formats now use actual encoders.
Review omissions/conflicts explicitly. Project/set web-original retention is described in
[the configuration contract](../docs/configuration.md); original files are never renamed. See the
[inspection walkthrough](../docs/verification/browser-export.md) for actual evidence and limits.

Sample projects now demonstrate the new-project archive policy for managed web originals;
sets inherit unless explicitly overridden. Existing personal projects preserve their saved
policy. Each export review starts with Export available entries enabled. Select a row to
copy full paths from its details panel; unresolved conflicts still need an explicit choice.

Current processing support and metadata/retention limits are defined in
[processing.md](../docs/processing.md). Template outputs are default recommendations for ISC encoding,
not evidence of successful game integration. Original and processed references remain distinct.

## Optional removal model comparison

Current removal controls default to the selected InSPyReNet Base model but remain off.
These empty-assignment examples inherit that default without requiring model preparation.
U²-NetP is available through processing scope/slot model selectors; selection alone does
not enable removal or download anything. Prepare only after reviewing the selected model's
size/source/location disclosure. See ../docs/background-removal.md for setup and measured
resource costs. No example artwork or cutouts are bundled, and model quality is owner-reviewed.

Processing previews now refresh explicitly; opening the editor never runs removal. The larger
pane fits the whole cropped output, and settings/model/reset actions use compact accessible
controls. Existing explicit removal false stays disabled; omitted Booleans inherit scope
settings. The model preparation action reuses valid installed weights without downloading.
Export review resolves recipes/names without rendering; actual generation/identity comparison
occurs once after confirmation. No example assets or target-application compatibility claims
are added by these refinements. Stage numbers remain unchanged, pending owner inspection.


Shared defaults are edited independently of images: **Project settings → Project processing
defaults**, **Set settings → Set processing defaults**, or the workspace **Image-type defaults**
button (using the selected Type). These forms need no assigned image; project defaults work
before any sets are added. They show explicit/inherited settings with an effective summary.
The card's processing icon edits that image's crop/removal/model and original/output comparison.
Short option tooltips replace the former processing help box; authored template descriptions
remain available through their existing information controls. See [current processing guidance](../docs/processing.md).
