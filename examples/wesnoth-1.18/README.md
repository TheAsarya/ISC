# Wesnoth 1.18: Spearman javelin artwork subset

Target: **Wesnoth 1.18.0**, pinned source tag. Prepare a base sprite, three distinct
javelin animation images and an optional dialogue portrait. This is a redraw subset,
not all of the Spearman's animations or a complete unit/add-on exporter.

## Sources and their scope

All accessed **2026-12-02**:

| Primary source | What it establishes |
| --- | --- |
| [1.18.0 Spearman WML](https://github.com/wesnoth/wesnoth/blob/1.18.0/data/core/units/humans/Loyalist_Spearman.cfg) | Base `units/human-loyalists/spearman.png`, profile `portraits/humans/spearman.webp`, and javelin sprite files `spearman-attack-ranged1.png` through `3.png`. The sequence reuses frame 2; three files are not three equal-duration playback frames. |
| [UnitTypeWML](https://wiki.wesnoth.org/UnitTypeWML) | `image=` selects a unit's base image; `profile=` selects its portrait. Wiki is live and includes later-version annotations; the pinned source controls this example. |
| [AnimationWML](https://wiki.wesnoth.org/AnimationWML) | Animation `[frame]` blocks reference images and timing; progressive ranges expand image names. No universal frame count is prescribed. |
| [Create Art](https://wiki.wesnoth.org/Create_Art), [Creating Unit Art](https://wiki.wesnoth.org/Creating_Unit_Art) | Separate PNG files for unit frames; usual 72×72 canvas and transparent RGBA art guidance. Larger units exist: 72×72 is not an engine-wide size limit. The older page's PNG/JPEG-only statement is not treated as current codec evidence; the pinned unit itself references a WebP portrait. |
| [BinaryPathWML](https://wiki.wesnoth.org/BinaryPathWML) | An add-on's binary path supplies an image search root; WML image references are relative to its `images/` directory. |

## Template choices and WML relationship

The pack requires one base plus three ranged image files to prepare this particular
source sequence. The repeat control is deliberately fixed at 3; changing the sequence
requires editing a template and matching WML, not pretending the game discovers extra
frames by filename. The portrait is optional for this redraw subset, initially visible;
an unchanged game portrait can remain in use. No portrait dimensions are invented.

`spearman` produces the source's exact base/ranged stems. A different stem requires
matching WML changes. The lowercase slug restriction is an author convention, not a
restriction on WML unit IDs. Sprite checks select 72×72 with at least one nonopaque
pixel as the example's art recipe, stricter than general engine acceptance. Source
PNG sprites and WebP portrait formats are **documented but not enforced** by ISC.

For example, corresponding WML image values with this stem include:

```text
[unit_type] image="units/human-loyalists/spearman.png"
            profile="portraits/humans/spearman.webp"
[attack_anim] [filter_attack] name=javelin
[frame] image="units/human-loyalists/spearman-attack-ranged1.png:100"
[frame] image="units/human-loyalists/spearman-attack-ranged2.png:50"
[frame] image="units/human-loyalists/spearman-attack-[ranged2,ranged3].png:[50,100]"
```

This is an explanatory excerpt, **not complete/importable WML**. Use the linked source
for nesting, missile frames, sounds and other timings. ISC generates neither WML nor
projectile images, timing, team colours or the remaining attack/defence/idle animations.
Changing only these files leaves all other source references unchanged. A future UMC
add-on must supply valid WML and a binary path itself; its `images/` folder would
contain the `units/` and `portraits/` trees, without the sample's set-name staging prefix.

## Try it

```powershell
.\.venv\Scripts\isc.exe examples/wesnoth-1.18/spearman_artwork.json
```

Or load `examples/wesnoth-1.18/wesnoth_spearman_javelin.toml` into a personal new project and add a set.
Assign your own sprites to Base and Javelin 1–3; set portrait count 0 or 1. Check
required completion, ordered unpadded filenames, dimension and transparency feedback.
An opaque or incorrectly sized sprite should show a readiness issue. There is no
animation playback preview: each slot previews its own image. Preserve mode does not
convert JPEG to PNG or PNG to WebP. Save a personal copy outside `examples/`.

All assignments/assets start empty. Output is an ignored staging root; no game data is
touched. Metadata remains `illustrative-unverified`: source research is established,
but no Wesnoth load, rendering or WML integration test was performed.

Projects use `project_schema_version = 6`: display names are separate from template fields, and template
entries contain embedded templates plus optional informational provenance. Expand **Set settings**
for filename fields/counts, use the small Browse/Clear icons on each slot, and use
**View → Set details** for IDs. Project settings also start collapsed.

Authored templates use `template_schema_version = 4`, `template_id` and
`template_version`; project entries store that same definition under `template`.
See the [final ISC naming map](../../docs/configuration.md#final-naming-map) for current authoring keys.

## Manual identifiers and descriptions (Stage 3 refinement)

Template revision 2.1.0 changes the ranged filenames to `{name}-attack-ranged{type_variable}.{ext}`.
Each card has a **Frame identifier** text control; the sample explicitly supplies `1`,
`2`, `3`, matching the pinned WML filenames. Newly added sets leave these blank: enter
values yourself, with no automatic sequence. The author-selected numeric-text rule
allows 1–3 digits to demonstrate manual values, including significant leading zeros;
`01` produces a different filename than upstream `1` and requires matching WML edits.
This does not establish a new game requirement or integration test.

Slots display Base, Ranged 1–3, Portrait in declaration order. Identifiers never change
internal slot identity/order or image assignments. Open the information button next to Browse/Clear in each image preview box to read/copy
its wrapped descriptions while editing; descriptions start hidden, outside Set settings. Try an out-of-constraint value to see labelled advisory feedback with its filename retained,
then correct it; unfilled/invalid identifiers can still save. Slot quantity remains the
existing count control (the source-specific ranged count is fixed at three).

The sample now inherits project pattern `{set_name}`. Its display name supplies a readable
staging folder, separate from WML paths. Rename updates that folder; choosing a custom
folder or `{set_id}` keeps it independent. A slash or Windows-invalid display name shows
an unresolved folder rather than creating nested directories. No export/conversion occurs.

`template_schema_version = 4` in these examples is an informational authoring annotation,
not a loading requirement. Omit it or use another positive integer without changing
content validation. Standalone and saved embedded definitions preserve that value/omission;
actual invalid definitions still fail. Project/application schema gates are unchanged.

Manual-variable defaults are supported, but deliberately omitted here: a literal applies
unchanged to every new frame slot and would duplicate names. The sample explicitly supplies
1/2/3, and newly created sets require entered frame values. For a default demonstration use
the synthetic pack's optional Badge. Defaults never refill loaded or explicitly cleared values.

The ranged image type has its own multiline `description`. Open the information button
in its shared heading above the frames to read/select/copy it once while assigning images.
It is informational and is not repeated in each frame's help. Other per-slot help remains
beside Browse/Clear. `{index}` can be combined with `{type_variable}` for other authored
recipes; this researched recipe keeps upstream frame names without inventing extra suffixes.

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

The current template explicitly encodes PNG. The sample's base/ranged image-type overrides
use fit-and-pad to their researched 72×72 recommendations, no upscaling and transparent
padding (#00000000). This is an author-selected preparation recipe; WML path definitions
and animation timing remain separate and no WML is generated.
