# SillyTavern: Elara expression starter

Target: **SillyTavern 1.19.1**, release source pinned to
`82b64a45c34facbc98ff4b9f33c067d3ccab6a17`. Seven baseline expressions make a modest
GUI trial. They are a subset, not a complete or mandatory set. No SillyTavern import,
classification or browser rendering was tested.

## Evidence (accessed 2026-12-02)

| Primary source | What it establishes |
| --- | --- |
| [Character Expressions documentation](https://docs.sillytavern.app/extensions/expression-images/) | Per-expression uploads; character display-name folders under `data/<user-handle>/characters/`; flat ZIP imports; optional fallback choices; multiple sprites named with a dot/dash suffix; custom expressions. Documents image formats broadly, explicitly WebP and animated GIF, and recommends transparent PNG. |
| [Visual Novel mode](https://docs.sillytavern.app/usage/user-settings/visual-novel/) | VN mode is a built-in User Settings layout toggle. Expressions are not a separate required VN asset format. |
| [Pinned expression frontend](https://github.com/SillyTavern/SillyTavern/blob/82b64a45c34facbc98ff4b9f33c067d3ccab6a17/public/scripts/extensions/expressions/index.js) | The 28-label default list below; fallback behaviour and classification-source handling. |
| [Pinned sprite endpoint](https://github.com/SillyTavern/SillyTavern/blob/82b64a45c34facbc98ff4b9f33c067d3ccab6a17/src/endpoints/sprites.js), [package version](https://github.com/SillyTavern/SillyTavern/blob/82b64a45c34facbc98ff4b9f33c067d3ccab6a17/package.json) | Server selects files with image MIME types and derives the expression label before a dash/dot suffix; version is 1.19.1. MIME acceptance does not prove a browser can decode every image format. |

Baseline labels from that version:

```text
admiration amusement anger annoyance approval caring confusion curiosity desire
disappointment disapproval disgust embarrassment excitement fear gratitude grief
joy love nervousness optimism pride realization relief remorse sadness surprise neutral
```

The template selects **neutral, joy, anger, fear, love, sadness, surprise**. Every
image is optional (minimum 0). Missing expressions can use the configured fallback,
emoji defaults or no image. Classification models can expose different label sets;
do not equate this default list with all models. No universal dimensions or mandatory
transparency were established, so neither is enforced. Transparent PNG is a useful
authoring recommendation. JPEG/PNG/WebP/GIF decoding in a target browser is separate
from server MIME acceptance and ISC's documented development decoder tests.

## Selected preparation workflow

`Elara` is an invented display name and suggested staging folder. Its spelling must
match the intended character display name or explicit Sprite Folder Override in ST;
it is not prefixed to filenames. `joy-1.{ext}` and `joy-2.{ext}` follow the documented
multi-sprite convention. Enable **Allow multiple sprites per expression** in ST.
Eight variants per expression is an author-selected small evaluation cap, not an ST
limit. The sample begins with two joy slots and one for each other selected expression.

After eventual export, individual images could be uploaded in ST's Character
Expressions panel. A sprite ZIP must contain the images at its top level, **without
an enclosing `Elara/` folder**. ISC currently creates neither exports nor ZIPs and does
not install files in ST. The sample's `Elara` folder groups a preparation set only.
Enable VN mode separately in ST User Settings when testing there later.

Custom labels are intentionally excluded from this baseline template. ST supports
configuring them separately; automatic use depends on the classifier (the docs
distinguish Local/Extras label limits from LLM/WebLLM). Renaming a file to an arbitrary
label alone does not configure a custom expression or classifier.

## Try it in ISC

```powershell
.\.venv\Scripts\isc.exe examples/sillytavern-1.19/elara_expressions.json
```

Or create a personal project, load `examples/sillytavern-1.19/sillytavern_starter_expressions.toml` and add a
set. Enter a character name, assign your own expressions, increase Joy from 2 to 3,
or set an unused emotion's count to 0. Check distinct `joy-1`/`joy-2` destination
previews and that changing the character name changes the inherited staging folder,
not the expression stem. Size/transparency differences have no invented validation
rule here. Animations get only ISC's representative preview; original files stay intact.
Save a personal copy outside `examples/`. All initial assets/assignments are empty;
format is preserve and processing is inactive. Metadata stays
`illustrative-unverified` because source review is not an end-to-end target-app test.

Projects use `project_schema_version = 6`: display names are separate from template fields, and template
entries contain embedded templates plus optional informational provenance. Expand **Set settings**
for filename fields/counts, use the small Browse/Clear icons on each slot, and use
**View → Set details** for IDs. Project settings also start collapsed.

Authored templates use `template_schema_version = 4`, `template_id` and
`template_version`; project entries store that same definition under `template`.
See the [final ISC naming map](../../docs/configuration.md#final-naming-map) for current authoring keys.

`template_schema_version = 4` in these examples is an informational authoring annotation,
not a loading requirement. Omit it or use another positive integer without changing
content validation. Standalone and saved embedded definitions preserve that value/omission;
actual invalid definitions still fail. Project/application schema gates are unchanged.

The current browser-import/export scope can prepare a fresh-source review from File →
Export selected set / Export project. Save a personal copy first. Outputs preserve actual
bytes when untouched; explicit effective PNG/JPEG/WebP/BMP formats now use actual encoders.
Review omissions/conflicts explicitly. Project/set web-original retention is described in
[the configuration contract](../../docs/configuration.md); original files are never renamed. See the
[inspection walkthrough](../../docs/verification/browser-export.md) for actual evidence and limits.

Sample projects now demonstrate the new-project archive policy for managed web originals;
sets inherit unless explicitly overridden. Existing personal projects preserve their saved
policy. Each export review starts with Export available entries enabled. Select a row to
copy full paths from its details panel; unresolved conflicts still need an explicit choice.

Current processing support and metadata/retention limits are defined in
[processing.md](../../docs/processing.md). Template outputs are default recommendations for ISC encoding,
not evidence of successful game integration. Original and processed references remain distinct.
