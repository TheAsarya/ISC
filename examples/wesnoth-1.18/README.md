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
contain the `units/` and `portraits/` trees, without the sample's `Spearman` staging prefix.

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

Projects use `project_schema_version = 3`: display names are separate from template fields, and template
entries contain embedded templates plus optional informational provenance. Expand **Set settings**
for filename fields/counts, use the small Browse/Clear icons on each slot, and use
**View → Set details** for IDs. Project settings also start collapsed.

Authored templates use `template_schema_version = 2`, `template_id` and
`template_version`; project entries store that same definition under `template`.
See the [final ISC naming map](../../docs/configuration.md#final-naming-map) for current authoring keys.
