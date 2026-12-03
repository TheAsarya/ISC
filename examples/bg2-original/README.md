# BGII original: Lyra portrait pair

Target: **Baldur's Gate II: Shadows of Amn, original PC edition**, using the 2000
manual profile, not Enhanced Edition. No installed patch or in-game import was tested.
Use the separate [Enhanced Edition example](../bg2-enhanced/README.md) for its profile.

## Documentary evidence

Sources accessed **2026-12-02**:

| Primary document | What it establishes |
| --- | --- |
| [BioWare/Black Isle original manual, printed p.11, Appearance](https://www.dosdays.co.uk/media/games/baldur/BG2_Manual.pdf#page=12) (archival mirror of the primary manual, not a new guide) | Small 38×60, 8-bit BMP; large 110×170, 24-bit BMP; stem of 1–7 letters followed by S/L; custom portraits go in `Portraits` under the original installation directory. |
| [Beamdog EE Amn Survival Guide, printed p.33](https://files.beamdog.com/files/BGIIEE-AmnSurvivalGuide_en.pdf#page=34) | EE instead lists S 54×84, M 169×266 and L 210×330 with BMP suffixes. These are not the original pair's dimensions. |

The original template has two required singleton slots with those dimensions and
`{name}S.{ext}` / `{name}L.{ext}` patterns. Uppercase default `LYRA` and the staging
subfolder `Lyra` are author choices. Neither adds a numbering suffix. No invented
medium portrait is added to the original player-pair workflow.

## Try it in ISC

From the repository root:

```powershell
.\.venv\Scripts\isc.exe examples/bg2-original/lyra_portraits.json
```

Alternatively create your own project outside `examples/`, choose **Load template** →
`examples/bg2-original/bg2_original_player_portraits.toml`, then **Add set**. Enter a portrait stem such as
`LYRA`. Browse/drop your own prepared small and large images onto the labelled slots.
Check size feedback, required completion and previews `Lyra/LYRAS.{ext}` and
`Lyra/LYRAL.{ext}`. Change the stem and verify both names update; an eighth letter is
invalid. Slot counts are fixed at one. Use Save As to an ignored `projects/` directory
or outside the checkout before editing the committed sample.

## Limits

The empty sample has no assets or fake missing references. Its output root is an
ignored staging destination, not a game installation. Eventually the two files would
belong directly in the game's `Portraits` folder, without the `Lyra` staging subfolder.
ISC currently writes no exports. It checks representative dimensions but cannot
require BMP encoding, palette/bit depth, or convert an input. An assigned PNG produces
a `.png` preview, not a converted BMP; prepare the proper BMPs separately. No additional
transparency rule is imposed. Metadata remains `illustrative-unverified`: research is
documented, but the pack has not been tested in the game.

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

The current sample chooses BMP output per image type and crop-to-fill at the researched
dimensions, without upscaling. This processing recipe is an author choice, not a game rule.
Generated BMP is RGB/24-bit; source DPI is carried where practical, not set to a new value.
Original-edition small portraits require researched 8-bit BMP: prepare indexed BMP externally
and disable pixel processing to retain its bytes/palette. No bit-depth/DPI control or in-game
acceptance is claimed. Enhanced Edition remains a separate profile.
