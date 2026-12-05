# Processing contract and limits

This is the current processing supplement to configuration.md (DEC-037). It replaces
the earlier preserve-only/inactive-processing restrictions. Stage 4 is still pending.

## Settings and precedence

Image types may declare `output_format = "preserve" | "png" | "jpeg" | "webp" | "bmp"`
in TOML and embedded definitions. Omission means preserve. Filename patterns still use
`{ext}`; no game-specific encoder branches exist.

Effective format: template → active project `output.output_format` → active set
`overrides.output_format` → active `overrides.image_types.<id>.output_format`.
Each override uses `{ "active": true, "format": "png" }`. False means inherit;
active preserve explicitly overrides an upstream conversion. New project defaults are
inactive preserve, so they do not suppress template formats. The editor identifies the
effective format and its origin; Restore inheritance clears the selected scope.

Processing uses the existing `output.processing` object and matching set/image-type
`processing` overrides. Active groups overlay their supplied fields in the same order;
inactive groups inherit. Optional fields/defaults:

| Field | Default / meaning |
| --- | --- |
| `active` | false, inherit/no project processing request |
| `resize` | `none`, or `fit`, `crop`, `pad` |
| `width`, `height` | inherit, then image-type recommendations; no implicit resize |
| `allow_upscale` | false; conventional output resize only |
| `ai_upscale` | false overall; optional Boolean at each active scope and slot, omission inherits |
| `crop_order` | `after` by default, or `before`; optional inherited setting including individual slots |
| `upscale_model` | `realesrgan-x4plus`; optional inherited stable ID, selection does not enable AI |
| `background` | `#ffffff`; `#RRGGBB` or `#RRGGBBAA` |
| `jpeg_quality` | 90, range 1–100 |
| `webp_quality` | 90, range 1–100 |
| `webp_lossless` | false |
| `remove_background` | false overall; optional Boolean at each active scope and slot, omission inherits |
| `background_model` | `inspyrenet-base`; optional inherited selection, or `u2netp`; does not enable removal |
| `representative` | false; explicit consent to single-representative processing |

Use **Project settings → Project processing defaults** even before adding sets. The labelled
compact button edits project-wide format, resizing, encoding, removal enablement and default
model. **Set settings → Set processing defaults** edits only the selected set. The workspace
**Image-type defaults** button / **View → Image-type processing defaults…** targets the selected
type, even with zero active slots. These dialogs do not load images, crops or previews, or run inference. Explicit AI model
preparation uses an application-owned background worker.

Controls show the scope's own overrides: inherit choices, mixed Boolean states, blank background
and zero dimension/quality values use parent/default values. The summary shows effective values
for this scope; template-specific format/target fallback is applied when used by an image type.
Editing another field preserves inheritance. Restore inheritance clears the scope's format and
processing fields. OK commits just that scope; Cancel leaves it untouched.

The card's processing icon opens **Individual image processing**: crop/order, original/output
comparison and per-image removal/model overrides. Its settings are not a shared-defaults editor.
All dropdowns have persistent adjacent labels. Short option tooltips explain choices; the former
Processing help description box and scope dropdown are removed (DEC-043). Image-type authored
descriptions still use their own existing information controls.

Per-slot choices are independent of shared assets and defaults:

```json
"slot_processing": [
  {"image_type_id": "portrait", "index": 1,
   "crop": {"x": 0.1, "y": 0.0, "width": 0.8, "height": 1.0},
   "remove_background": false, "background_model": "inspyrenet-base"}
]
```

Omitted slot `background_model` inherits active project/set/image-type-in-set settings,
then the InSPyReNet default. Scope/slot selectors restore inheritance independently of
removal. Model changes preserve crop, assignments and unrelated choices. See
[model lifecycle and terms](background-removal.md).

Crop coordinates are normalized to the EXIF-oriented original. Width/height are positive;
the complete rectangle must be inside [0,1]². Omitted crop means no manual crop. The
canvas initially shows the largest centred rectangle matching the target aspect, or
the full image without a target. Drag inside to move and edges/corners to resize;
Reset uses the largest rectangle again. Canvas resizing never changes coordinates.
Changing shared defaults never rewrites an existing crop. In the individual editor, crop
handles respect the current target aspect; Reset chooses the largest rectangle for that target. Changing/clearing an assignment resets its crop only,
retaining inherited processing and explicit slot choices. Count reduction reviews configured
removed slots for confirmation; untouched generated defaults alone need none. No retained-slot
reindexing or image reassignment occurs.

## Geometry, previews and encoding

One Qt-independent service pipeline is used for preview and export:
Default: orientation → optional AI 4× upscale → optional automatic removal → manual crop → resize/padding → alpha flattening
when required → encoding. No source pixels or files are modified. LANCZOS resampling
preserves aspect; crop-to-fill uses fractional crop geometry rather than stretching.

- none: no resize. A separate manual crop/removal/format change can still process pixels.
- fit: contain within target width/height, without padding.
- crop: fill target exactly when the source is large enough or upscaling is enabled.
  With upscaling off, return the largest smaller result of that aspect (integer rounding).
- pad: contain then centre on the exact target canvas. No upscaling still permits a larger
  canvas. Padding can be transparent (`#00000000`); existing image alpha remains intact.

Missing target dimensions block only an explicitly requested resize. Output canvases are
limited to 64 megapixels, and Pillow source-size protections remain. The output preview
states actual dimensions, encoding, representative and planned filename; the oriented
original remains available for comparison. Missing sources retain recipes/crops on save.

No-op recipes, including oversized fit without upscaling, retain byte copying. Matching
format alone does not force re-encoding. Actual conversion selects canonical extensions
(`jpeg` → `.jpg`); preserve mode uses inspected aliases, including `.jfif`. Encoders are
checked at runtime. JPEG/BMP flatten against background RGB (ignore its alpha); PNG/WebP
preserve alpha. Generated BMP uses RGB/24-bit: the original BGII small portrait's researched
8-bit requirement is not implemented. An externally prepared indexed BMP can be copied
unchanged with pixel processing disabled. No universal game-ready claim follows.

Animated/multipage/multiresolution inputs copy unchanged as complete containers by default.
Processing requires explicit representative consent: first displayed animation frame
(APNG skips a separate default poster), first TIFF page, or largest ICO resolution, matching
inspection/crop preview. The resulting static output is identified in preview/review;
other frames/pages/resolutions are not exported by pixel processing. No animation editor.

## Review, publication and originals

Core owns recipe resolution and slot-specific naming. Services obtain signature-current original inspection metadata
and resolve recipes/final suffixes without generating pixels during review.
Review includes format origin, requested recipe, source properties, absolute destinations and keep/
archive/discard actions. Archive/discard refers to the untouched managed original, not
the derivative. Export available entries remains enabled; warnings do not require overrides.

Processed existing content is identity unknown at review; authorize potential replacement
or skip. After confirmation generate once, hash/compare actual bytes, skip identical, then
publish that same verified payload through a sibling temporary. A differing existing file
requires authorization; changed source/target states require review again. Unchanged paths retain the previous copy2 route. Existing
containment/link/alias, duplicate-claim, explicit replacement, cancellation and partial-result
safeguards remain. Outputs from a failed/cancelled entry do not authorize original removal.

Processed assets use `reference` for the derivative and `original_reference` for an untouched
local/managed/archive source, with `is_derivative: true`. Reprocessing reads the original.
Local originals are never removed. Managed keep retains the working original; archive
retains its complete encoded bytes under `_originals` and rebinds the original reference;
explicit discard omits that reference only after successful processed output and project
save. A derivative with no original reference cannot be processed again silently. Its
unchanged bytes may still be copied after processing is disabled; the editor explains the
missing original. Shared/retained references protect managed bytes. Saving failure keeps
working originals. Identical re-export does not churn already-correct references.

Review's Open target folder and the post-result status-bar action open an existing target
directory/ancestor in the system file manager; they never create directories just to view them.

## Metadata and performance boundaries

Untouched copies and archived originals retain all encoded bytes. Processed PNG retains
plain text keys, including generated prompt/workflow information; no custom prompt mapping
or companion files are added. Supported EXIF (tested Artist) and RGB/RGBA ICC data are carried
where supported. Orientation and stale pixel dimensions are removed; the oriented pixels
are encoded once. Non-RGB-source profiles are dropped after RGB conversion. This is not a
colour-managed CMYK workflow. XMP is retained only for unchanged geometry/orientation and
the same encoding, avoiding stale cross-format/technical fields. PNG EXIF/XMP technical
text blocks are excluded from generic text copying. Private metadata, MakerNotes,
IPTC/Photoshop blocks and cross-format metadata equivalence are not guaranteed. Encoder-
rejected metadata is omitted with an advisory warning rather than blocking output. DPI is
source-derived where supported; no new DPI/bit-depth controls or metadata UI are introduced.

Processing, download and inference run outside the GUI thread. Previews use generation/
recipe/source-signature checks; cancellation invalidates old results immediately. Thumbnail
buffers are bounded; derived encoded results cache at most four entries/32 MiB. Removal
has a separate eight-entry/32 MiB compressed cache and one reusable CPU session. A removal
operation rechecks dependencies/model instead of hiding unavailability behind a render cache.
Full-resolution pixel buffers exist only during processing, not in project data or the grid.
Cancellation is cooperative between phases/files/chunks: a running decoder, encoder, OS
copy or ONNX kernel may finish before it is observed. Closing the processing editor immediately
commits/discards its draft and cancels that consumer, without joining application-owned jobs.
Late delivery is ignored; any pending ONNX cancellation is explained in the host status bar.

See [background-removal terms/setup](background-removal.md) and
[actual verification](verification/processing.md). Processing remains pending owner inspection.

## Explicit previews and compact workflow (DEC-040)

Opening the editor prepares only Original/crop controls, never removal inference. Edits mark
output Stale; press the accessible Refresh output preview icon to process. States explicitly
identify Original, Current output, Stale output, Processing or Unavailable/failed output.
A cached exact-recipe output can display immediately. Failed previews do not prevent saving
settings. Settings start collapsed; compact model/refresh/reset/processing controls leave
larger side-by-side previews. The complete cropped output fits its current pane on resize;
there is no fixed 450x360 pixmap or clipped edge. Crop coordinates/application are unchanged.

Application-owned preview jobs use one original-load worker and one output/preparation worker;
one heavyweight removal inference runs at a time. Original decoding does not queue behind inference. Full-oriented-image removal caches ignore downstream crop/dimensions/encoding,
so derivatives reuse the same result. Once begun, shared inference may finish/cache after one
consumer cancels; that consumer cannot apply/export it, while another can reuse it. Model
preparation verifies existing weights first and reports Already installed and ready without
network; explicit repair/download is still disclosed and atomic (`force=True` for re-download
through the service API). No initial assignment inference is implemented.

Export review's selected Action can apply to all eligible scope entries; incompatible/blocked
entries and duplicate writers stay visible for individual resolution. Selected guidance and
full paths are wrapped, scrollable and copyable; partial is initially enabled. Execution
reports Image X/Y across every reviewed image, with actual activities rather than invented
inference percentages. Results separate primary image reports from archives/retention errors
and keep Close/Open folder outside the full copyable report.

## Current presentation supplement (DEC-041)

The processing settings toggle controls one bounded scrollable region above two comparable
preview panels. Its content and entered values remain intact while hidden. Collapsing removes
the entire region from layout and gives both viewports the released space. Slot removal/model
controls are settings, not space taken from Processed output. Read-only result/status details
are below both panels. Long labels/help wrap and scroll without increasing the dialog width;
help remains selectable/copyable. Default side-by-side panels can stack where natural minimum
widths require it. Original/crop painting and processed-pixmap fit update on geometry changes
without image work, cache invalidation or normalized crop changes.

The workspace Grouped/Compact selector is outside the scrolling image area and persists as
application state. Type labels stay on cards; a shared Type/info/+ toolbar keeps compact or
zero-slot types usable. The removed type-heading processing control duplicated each card's
default scope. View → Selected image type processing retains direct type-scope access alongside
fixed project/set/type defaults entries and the separate individual-image editor (DEC-043). Operational
behavior, explicit preview refresh and all processing/export safeguards are unchanged.


## Dropdown guidance and safe scrolling (DEC-042, corrected by DEC-043)

Persistent adjacent labels, short per-option tooltips, bounded closed controls and full-text
scrollable popups replace the former Processing help box. Wheel input over closed configuration
dropdowns scrolls settings, even if focused, without changing choices. Deliberate keyboard/mouse
selection and scrolling inside an opened popup remain available. The shared implementation also
covers project/set folders, retention, naming choices, layout preference and export review
policy/actions; it is not applied globally to unrelated widgets or image-type navigation.

Shared processing scope is chosen by its entry point, not through an image's first slot.
Resolution still uses built-in processing values, then project → set → image type in set;
slot removal/model/crop apply afterward. Format starts at the template choice (or preserve),
then active project/set/type format overrides. Selecting a model never enables removal.

Resize explanations reflect the existing engine, without changing its semantics:

- **None**: no resizing; a selected crop, removal or encoding can still apply.
- **Fit**: preserve aspect ratio within target dimensions, with no added canvas.
- **Crop**: resize/crop the selected crop to target aspect; rounding can affect exact ratio.
- **Pad**: fit and center on an exact target-size canvas with the configured background.

With upscaling disabled, Fit and Crop can remain smaller than requested; Pad still creates
the entire canvas, while its placed image is not enlarged. Example: a 100 × 200 image targeting
300 × 300 with no manual crop becomes 100 × 200 (Fit), 100 × 100 (Crop), or 300 × 300 (Pad).
Allowing upscaling gives 150 × 300 (Fit), 300 × 300 (Crop), and a 300 × 300 canvas containing
150 × 300 (Pad). None remains 100 × 200. Targets may inherit template recommendations;
unset targets alone do not request resizing. JPEG/BMP flatten onto the configured background.

Compact workspace cards now include **+** beside image actions for their own type. It uses
Grouped's existing count operation, disables at the maximum and preserves all existing slot
data. Toolbar + still covers types with no active card. The refinement remains pending owner
review and does not complete Stage 4.


## Processing-aware cards (DEC-044)

Cards show a crop badge for saved manual crops in either layout, even with no cached preview;
automatic Crop resize alone does not imply a manual crop. Neutral text identifies planned crop,
Fit or Pad operations. Fit with no geometry change says so. Advisory feedback compares predicted
output dimensions/aspect to recommendations, using the same rounded geometry as the renderer.
Insufficient resolution and disabled upscaling remain visible. Padding creates a target canvas;
it does not imply the image fills that canvas. Source mismatches remain in the card's expandable
source/output details when planned geometry addresses them, rather than redundant output alarms.

Source inspection is not inference or output inspection. Removal does not guarantee transparent
pixels, and JPEG/BMP flatten them. Unchanged selection/size preserves known source transparency;
where crop/resampling/removal makes the result uncertain, say unknown. Transparent unused canvas
can establish transparent output when its format preserves alpha. No extra inference/encoding/
render is run for these cards, and no display prediction authorizes export or changes blockers.

Clear on an occupied card retains the slot. On an empty card it becomes Remove slot only for a
trailing index above minimum count; edited identifier/processing data uses the existing reviewed
reduction confirmation. Removing an untouched generated default needs no extra confirmation.
Cancel retains all data and source files are never deleted.

Results count successful written/verified-identical images separately from unsuccessful entries
and archives/retention. Successful nonfatal-warning images count toward without-errors totals
with explicit warning counts. Green status is clean success, amber is a nonfatal warning, red
is actual failure, and skipped/omitted/cancelled or routine information stays neutral. Full
literal paths/messages and processing details remain copyable in the scrollable result viewer.

DEC-045: saved manual crops show their rectangle on main-card thumbnails by default. Click the
crop icon to hide/show this outline. It is a visual guide only: editing remains in the individual
image editor. The outline follows thumbnail positioning/device scaling, shows no box without a
preview and runs no processing. Temporary hiding survives same-card refresh and layout switching.


## AI preprocessing supplement (DEC-046)

Optional ai_upscale / upscale_model now inherit through all existing scopes, including slot
false to disable. Default sequence: oriented original → AI 4× → removal → manual crop → output resize
→ encoding. Original comparison disables both neural operations. Crop/final-size/encoding
edits reuse independent upstream caches in crop-after mode; crop-before changes their inputs
(DEC-050). Native 4× working dimensions persist unless later
explicit operations change them. Model/resource errors cannot silently export raw substitutes.
See super-resolution.md for setup/provenance, fixed limits, alpha policy and verification.

## Official Vulkan and strictly explicit output (DEC-048–049)

See [Vulkan setup and precise contracts](vulkan.md). Same x4plus model, optional official
Windows executable alongside existing ONNX CPU; machine preference Auto/Vulkan/CPU.
Effective backend and fallback reason appear in progress/copyable output/export diagnostics.
Auto uses available CPU nonmodally; explicit Vulkan requires CPU consent. Cancellation never
retries CPU; no silent raw-image or conventional-resize substitute. ISC handles alpha/encoding.

Only Refresh output preview schedules processed previews. Assignment, original loading,
settings/model/crop edits, card refresh, navigation/layout and review open/cancel do not.
Exact valid cached results may display. Original thumbnails use a separate source-only cache
and workers, not the output renderer. This supersedes any automatic initial-preview permission.

Save/review retain current inspections and pending deliveries; metadata is signature-checked
and independent of disposable pixels. Export independently hashes/verifies states and only
confirmed execution renders. Backend/build/precision/parameters separate CPU/GPU caches;
unchanged upstream inputs survive crop/final-size/encoding edits. Cancellation/stale result,
original preservation, retention and publication safeguards remain in force.

## Manual crop order and 40 MP eligibility (DEC-050)

`crop_order = "after"` (omitted default): orient source → optional AI upscale → optional
background removal → manual crop → final resize/pad → encoding. `"before"`: orient source
→ manual crop → optional AI upscale → optional removal → final resize/pad → encoding.
Both AI operations remain independently optional. No crop means identical stage inputs
regardless of order. There is no automatic order change, margin, expanded crop or extra mode.

Persist crop_order in existing active project/set/type processing preferences and optional
slot_processing overrides. Omission inherits, ultimately after. The compact **Crop order**
dropdown shows inherit/explicit choices at each existing scope, with adjacent label and
short option tooltips; closed-wheel protection remains. Source coordinates/crop editor do
not change when selecting order. Settings edits mark output stale; only Refresh output preview
processes it. Valid exact cached output may display without work.

Round normalized edges once against the EXIF-oriented original using Python round (ties to
even), clamp inside the source and keep at least one pixel per dimension. Before uses that
integer source rectangle; after maps those same integer edges by the actual model scale.
This deliberately replaces independent rounding against an enlarged working image, which
could select different source regions for fractional crops. Crop is applied exactly once;
geometry prediction, renderer and eligibility share those bounds. A 101×67 crop at
(0.1,0.2,0.3,0.4) selects (10,13)–(40,40), 30×27 source pixels, or 120×108 with x4plus.

AI-upscaled intermediate limit is **40,000,000 pixels inclusive**, separate from final
export dimensions/its existing 64-MP canvas guard. x4plus scale4 gives input pixels ×16.
No blanket 4096 input-side cap remains on CPU or Vulkan; existing bounded tiles/context,
model-path, time/disk/host-memory checks and decoder safeguards remain. Memory includes
oriented original buffers even for crop-before and is rechecked at execution, not assumed
from dimensional eligibility. Actual VRAM/driver/allocation failures remain possible.

| Oriented source | Manual selected size | Order | AI intermediate | Dimensional result |
| --- | --- | --- | --- | --- |
| 2000×2000 | 1000×1000 | after | 8000×8000 = 64,000,000 | blocked |
| 2000×2000 | 1000×1000 | before | 4000×4000 = 16,000,000 | within limit |
| 1500×1500 | none | after | 6000×6000 = 36,000,000 | within limit |
| 2000×1500 | none | after | 8000×6000 = 48,000,000 | blocked |

Review computes known limits from inspected dimensions before inference/rendering. Exceeding
entries show dimensions/pixel count/limit and remain excluded under the existing reviewed
partial policy; unrelated eligible entries can proceed when partial is enabled. No silent AI
disabling/order changes/substitute results. Saving incomplete or dimensionally blocked work
remains allowed. AI-off operations do not acquire an AI limit merely by setting crop order.

Final preview keys include recipe/order. AI/removal stage keys already include their actual
input pixels/size plus model/backend/parameters: crop-before edits change those inputs;
crop-after edits preserve reusable full-image stages. Changes selecting identical actual
pixels may reuse a valid result. Crop/size/encoding edits after those stages do not invalidate
them. See verification/crop-order.md for deterministic, GUI and real-model evidence.

## Review and output findings (DEC-051)

Export review uses effective image_status/shared geometry without rendering, including AI scale,
manual crop/order, Fit/Crop/Pad, upscaling permission and encoding. Original dimensions/transparency
and their recommendation mismatches are neutral source observations. Predictions are advisory;
alpha stays unknown where processing may change it. The existing encode/decode verification reads
actual encoded dimensions, format and alpha (including opaque flattening), rather than assuming
transparency from removal or format capability. Untouched output uses content/state-verified
source inspection. Replace predicted findings with actual output findings after successful writing
or identical verification. Corrected source dimensions do not count as final warnings; genuine
remaining aspect/size/alpha, unknown required alpha, unexpected geometry and effective-resolution
enlargement concerns remain advisory. Unrelated encoder/domain warnings are preserved. No pipeline
change or new conformance blocker. See export.md for result classification and safety guarantees.
