# Image Set Creator (ISC)

ISC is a pre-release Python desktop application for preparing consistently named sets of
existing images. A project is an ongoing user-defined collection, normally for a
game or mod; it may hold one character or many sets using different templates.

Stages 1 and 2 are accepted following architecture review of `5f5ec92` and `db70b6d`.
Revised Stage 3 adds the first usable Qt desktop: create/open projects, register templates,
edit sets and naming fields, assign local images, inspect previews/requirements and
save/reopen, including missing sources. Browser import and reviewed named export are now
implemented under the execution-order amendment recorded below. Review status and
evidence are in [the stage register](docs/stages.md).

The repository reference for implementation is:

- [Requirements](docs/requirements.md): agreed behaviour and stable requirement IDs.
- [Architecture](docs/architecture.md): boundaries and selected design.
- [Configuration](docs/configuration.md): data contracts, identities, paths, examples.
- [Reviewed export](docs/export.md): destination protection, actions and output findings.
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
Refresh sources. The fixed image-workspace toolbar selects **Grouped / Compact**. Grouped
starts each image type on its own row; Compact fills a continuous grid in the same slot
order. Both reflow with available width and retain existing cards/previews. The preference
is application-level. Compact cards also have **+** beside image actions, adding their own type
up to its limit. The toolbar's **Type**, information and **+** controls keep descriptions
and slot addition accessible even with no type headers or active slots. Image-type defaults
use the labelled workspace settings button or **View → Image-type processing defaults…**
(using the toolbar's type), including types with zero active slots. **Project settings →
Project processing defaults** works even in an empty project. **Set settings → Set processing
defaults** edits only that set. Card processing opens individual crop/preview/removal/model
controls. Project output settings are under the collapsed **Project settings** control; fields,
counts, per-set folders and retention overrides are under **Set settings**. Use **File →
Export selected set / Export project** to review current sources before copying.

Project and template validity is determined by actual structure and rules. Optional
`project_schema_version` and `template_schema_version` are informational positive integers:
declaring `3`, `6`, another positive integer, or no annotation uses the same current
structural contract, preserving the declaration or omission on save. New projects
conventionally annotate `6`. Application settings still require version **2**.
Repository examples conventionally declare `4`; no version-number match is required. Set **Rename** edits only an independent
display name (duplicates allowed); new sets use the first unused `Set N`. New-project folders
use `{set_name}`; renaming changes folders only under that explicit pattern. Filename fields
remain under **Set settings**, including `portrait_stem` in the BGII EE pack. IDs and
embedded template/provenance details are available on demand through **View → Set details**.
Slot Browse/Clear actions are small accessible icons. Saved manual crops show a crop badge
in both layouts, with the saved crop rectangle shown by default. Click the crop badge to hide
or show that visual guide; edit the crop in the individual-image editor. Neutral processing plans and advisory predicted-output mismatches are separate;
use the card details button for source/output specifics. Clear keeps occupied slots; empty
trailing slots above minimum offer Remove slot with existing edited-data confirmation. See the [current screenshot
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
or complete Stage 7. Stage 3 is accepted by the owner at `0f8b49c`; the delivered Stage 5 subset/Stage 6 workflow
remains pending owner review. Stage 4 is whole and pending.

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
launches the GUI including reviewed export; `isc-preview` remains lexical-only.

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

ISC-owned code is licensed under [MIT](LICENSE), Copyright (c) 2026 TheAsarya.
[Third-party notices](THIRD_PARTY_NOTICES.md) cover incorporated procedures and optional
model/software sources; user images and model weights retain their own terms.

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
text `"01"`. Untouched generated defaults can be removed immediately; edited identifiers,
images or customised processing require a detailed reduction confirmation. Repeated defaults can
produce collisions, which remain explicit. Wesnoth intentionally omits defaults because
its frames require distinct 1/2/3 values. See [contract](docs/configuration.md#manual-identifier-defaults-stage-3)
and [verification](docs/verification/manual-defaults.md). Literal-default semantics remain unchanged in the reviewed export workflow.

Image types can define an editable `type_variable` without an extra selector. `{index}`
still numbers slots, and filenames may use both placeholders. Representable unusual values
produce names and advisory warnings; missing/unusable values and unsafe paths stay separate.
Wesnoth now demonstrates a shared image-type description above its ranged-frame previews,
opened with its information button. See [current walkthrough](docs/verification/independent-identifiers.md).

## Browser import and named export

Drop one browser image onto a slot. Browser encoded bytes/file promises or an accessible
image URL are inspected in the background and retained in project `assets/sha256/` storage.
Local file drops still reference the original path. Progress offers Cancel; a failed,
cancelled or stale import never replaces the current assignment. No browser credentials
or session integration is used. Size limit is 64 MiB, with bounded network timeouts.

Use **File → Export selected set…** or **Export project…**. ISC saves accepted edits,
reuses signature-current inspection metadata, independently checks full source/output byte states,
and shows every source, destination, warning, conflict and omission
before output writes. Dimension/transparency recommendations and representable identifier
constraints are advisory. Resolve conflicting claims by choosing one writer and skipping
others; different existing content requires review/skip/explicit replacement. Identical
outputs are skipped without rewriting. **Export available entries** starts checked in each
review; disable it to require the whole scope to be available. Unresolved collisions still
need a choice. Select a row to read and copy complete absolute source/destination paths
from the wrapped, scrollable details panel; unresolved paths explain the missing information.
Inspect the complete result report for every omission/skip.

Project settings select web-original retention: **keep**, **archive**, or **discard after
successful export**; sets inherit unless overridden. New projects default to **archive**;
opening a project preserves its saved policy. An omitted preference uses archive, which
is written explicitly on the next save. Archive
uses a separate `_originals` folder; discard rebinds successful assignments to verified
exported bytes. References are saved before unneeded managed bytes are removed. Failed,
skipped, omitted or cancelled assignments keep their working sources. Local originals
are never removed. Saving failure retains managed originals and reports incomplete retention.
Conversion, fit/crop/pad resizing and interactive per-slot cropping are now available in
Processing… on each card or the settings areas. Original/output comparison stays in that
editor. Open Processing via the compact processing icon; settings start collapsed. Compact
settings sit above comparable **Original / crop | Processed output** panels. Every processing
dropdown has a persistent adjacent label and short option tooltips. Shared defaults have
separate project/set/type forms without crops, previews or a first-slot dependency.
Closed dropdowns pass wheel input to settings scrolling, even with focus; open their popup
for deliberate option scrolling. Collapsing settings releases its space to both previews; expanding retains current controls without processing.
Both images fit their viewport with aspect preserved; narrow windows can stack the panels.
The output pane fits the whole cropped result. Opening loads only Original/crop controls; edits
mark output stale. Use **Refresh output preview** explicitly. OK/Cancel close immediately,
without waiting for inference, and preview failure does not block saving settings. Untouched files still copy byte-for-byte; source renaming is not implemented.
See [processing settings and limits](docs/processing.md), [optional local background removal](docs/background-removal.md)
and the [refinement register](docs/refinements.md). New pixel processing remains pending owner inspection.

The owner accepted Stage 3 and brought this single-image browser portion of Stage 5 forward
alongside Stage 6. Stage 4 remains whole/pending, and broader Stage 5 compatibility/bulk work
is not marked complete. See the [verification and inspection walkthrough](docs/verification/browser-export.md)
for actual Windows browser payloads, filesystem guarantees and remaining limitations.

Optional background removal defaults off overall and inherits project → set → type → slot.
The slot checkbox's mixed state inherits; checked enables and unchecked disables. Model
selection is independent. Newly assigned slots inherit unless explicitly overridden. Ordinary conversion/resize
does not require its packages. Install explicitly with:

```text
uv sync --locked --extra desktop --extra imaging --extra background-removal
```

InSPyReNet Base ONNX is the default selected model; U²-NetP remains available. Selection
never enables removal. The editor discloses the selected download (about 395 MB for
InSPyReNet, 4.7 MB for U²-NetP) and application-level storage before
offering Prepare model. Preview/export do not automatically download. Missing dependencies
or model block only requested removal; disable it to continue. No image upload/cloud backend.

The export review performs no output rendering. Existing processed-file identity stays
unknown until execution: authorize potential replacement or skip. Execution generates once,
compares actual bytes, skips identical and retains changed-file/atomic-publication safeguards.
Choose **Bulk action** then **Apply to eligible entries** for repeatable Copy/Replace/Skip;
feedback separates changed, already selected and excluded entries. Blocked or duplicate
writers remain visible for resolution. The resizable results report is fully
copyable and separates Image X/Y outcomes from archives/retention. Type-heading **+** and
Active slot counts share one count operation; retained slots are never renumbered or reassigned.
Model preparation checks existing weights first and reports **Already installed and ready**
without downloading. Current verification/status: [focused refinements](docs/verification/gui-processing-export.md).

Shared defaults use fixed project/set/type entries; individual-image controls retain crop,
comparison and slot overrides. This supersedes the first-slot scope selector and Processing
help box. No assigned images are required to edit defaults, and Cancel leaves them unchanged. Layout changes never request inspection,
inference or processed-preview regeneration. [Layout verification](docs/verification/gui-layout.md)
records Windows scaling probes and current pending-owner-review status.


Export results begin with successful images out of the reviewed image scope, distinguish new
writes/verified-identical and clean/warning successes, and keep skipped/omitted/failed/cancelled
images and archive/retention failures explicit. Status colours are restrained: green clean,
amber nonfatal warning, red failure, neutral routine information/non-success choices. The wide
scrollable report retains full literal text and Ctrl+A/Ctrl+C. Current verification and pending
review status: [card/results record](docs/verification/card-results.md).


Optional **AI preprocessing** enlarges the oriented original 4× with Real-ESRGAN x4plus
before removal and final resizing. Manual crop defaults after both AI stages, with an
explicit before alternative. AI is off by default, separate from Allow upscaling.
Install runtime support with `uv sync --extra desktop --extra imaging --extra super-resolution`
(add `--extra background-removal` for removal). No normal-runtime torch is installed.
Project/set/type defaults and individual-image settings expose inherited/enabled/disabled
controls. Edits do not run inference: use Refresh output preview explicitly.
**Prepare CPU model…** verifies an existing artifact or, after disclosure and confirmation, downloads the pinned
public FP32 ONNX artifact. No local conversion or implicit execution-time download is needed;
the prior local artifact remains a documented backup (DEC-052).
See [model setup, provenance and limits](docs/super-resolution.md) and
[actual verification](docs/verification/super-resolution.md). Extension pending owner inspection.

## Vulkan execution and incremental inspection

Optional official **Vulkan** execution now accompanies ONNX CPU for the same Real-ESRGAN
x4plus model. **Execution (this computer)** is an application preference: Auto defaults to
usable prepared Vulkan, otherwise CPU with a nonmodal reason; explicit Vulkan asks before
CPU retry. **Prepare Vulkan…** discloses ~47.63 MB and application-level storage before
confirmation. Preview/export never acquire components. See [setup, pins and prerequisites](docs/vulkan.md).

Only **Refresh output preview** generates processed previews. Assignment/opening/edits,
navigation and export review do not infer; exact valid cached output may display. Original
thumbnails remain automatic. Save and review cancellation preserve current inspections;
changed/shared sources are handled incrementally. Export retains independent content and
publication safeguards. [Windows hardware and GUI evidence](docs/verification/vulkan-inspection.md)
records measured CPU/GPU differences and limits. This focused refinement is pending owner
inspection; Stage 4 and the fixed stage register are unchanged.

AI intermediates now allow up to **40,000,000 pixels inclusive**, without a blanket 4096
input-side limit. **Crop order** at defaults/individual-image scopes optionally processes only
the manual crop before AI/removal; default remains after processing. Both retain source-space
crop coordinates and explicit preview refresh. Export review explains known over-limit entries
before inference; memory/VRAM checks still apply. See [processing contract](docs/processing.md)
and [verification](docs/verification/crop-order.md). This refinement is pending owner inspection.

Current [export contract](docs/export.md) protects actively assigned sources/retained originals
across all sets, including missing paths, while historical unused external records no longer
reserve outputs. Review preserves scrolling and provides copyable conflict details. Results
separate source facts from actual output findings: corrected source dimensions no longer inflate
warning totals. [Verification](docs/verification/export-reliability.md); pending owner review.
