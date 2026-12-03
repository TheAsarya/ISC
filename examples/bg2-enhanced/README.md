# BGII Enhanced Edition: Lyra portrait pack

Target: **Baldur's Gate II: Enhanced Edition desktop**, the publisher's Amn Survival
Guide profile. The manual does not identify a patch; this is not a claim about a
particular current engine build. The [original-edition example](../bg2-original/README.md)
is separate.

## Documentary evidence

Accessed **2026-12-02**: [Beamdog's Amn Survival Guide, printed p.33, Portrait](https://files.beamdog.com/files/BGIIEE-AmnSurvivalGuide_en.pdf#page=34).
The primary manual establishes these player-portrait dimensions/naming patterns:

| Variant | Dimensions | Manual name |
| --- | --- | --- |
| Large | 210×330 | `XXXXXXXL.bmp` |
| Medium | 169×266 | `XXXXXXXM.bmp` |
| Small | 54×84 | `XXXXXXXS.bmp` |

It also lists 200 DPI and a custom-portrait menu/folder workflow. Its path text says
`Documents\Baldur's Gate - Enhanced Edition` despite being the BGII guide; that
ambiguous path is not copied into the sample as a verified BGII installation path.
Confirm the actual user-data location in the installed game before deployment.

## Selected recipe and uncertainties

The template uses these exact manual sizes and suffixes. One L slot is required for
this ISC pack; M and S are optional, initially visible. These **completion defaults
are author choices**: the manual's list does not establish a minimum necessary set or
verify modern automatic scaling. Turn M/S counts to 0 if preparing only an L image;
this does not certify that the installed game will accept that selection.

The 1–7-letter stem restriction and uppercase `LYRA` default are conservative author
choices matching the illustrated seven-X stems. They do not claim that all other
EE filenames fail. The original game's 38×60/110×170 pair must not be substituted for
these dimensions. Original bit-depth rules are not silently imposed on EE: the cited
EE section names BMP/DPI but does not establish bit depth. Encoding, depth, metadata,
patch-specific selection and scaling require target-game checks.

## Try it in ISC

```powershell
.\.venv\Scripts\isc.exe examples/bg2-enhanced/lyra_portraits.json
```

Or create a personal project, **Load template** →
`examples/bg2-enhanced/bg2_enhanced_player_portraits.toml`, **Add set**, and enter `LYRA` in `portrait_stem`. Assign your own
prepared images to L/M/S. Review size feedback and destination previews such as
`Lyra/LYRAL.{ext}`. Try hiding an empty optional M/S slot by setting its count to 0.
The `Lyra` subfolder is a staging convenience, not a required in-game directory.
Save As outside `examples/` before making personal edits.

The project is empty of assignments/assets, inherits explicit BMP image-type formats,
uses crop-to-fill without upscaling (author-selected), and stages outputs in an ignored root.
ISC cannot enforce BMP, bit depth or 200 DPI, and a PNG preview stays `.png`.
Exact dimensions are a manual-profile recipe, not proof that other sizes are rejected
by EE. Metadata stays `illustrative-unverified`; documentary verification is separate
from an unperformed in-game test.

The set display name is independent: **Rename** changes only its navigator label.
Open **Set settings** to edit `portrait_stem`; this changes output stems without
renaming the set. This authored template is version 2.0.0 because its field ID changed.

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
