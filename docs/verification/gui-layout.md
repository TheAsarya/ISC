# GUI layout supplement verification — 2026-12-04

DEC-041 is implemented / pending owner review. This is presentation only: no schema,
core, service, dependency, processing recipe or project-data-format changes. Full Stage 4
remains pending. No screenshots or walkthroughs requested or produced.

## Changes and evidence

- Fixed Image layout / Grouped / Compact control is a sibling of the editor scroll area.
  Grouped preserves type rows; Compact places the same SlotCard objects in one continuous
  width-responsive grid, in template/slot order. Tests compare card identities, displayed
  pixmap cache keys, focus, feasible scroll restoration and serialized project data.
- Both modes reflow with width (wide/narrow columns checked). Layout changes are tested with
  inspection, render, inference and preview entry points replaced by failure traps: none
  are requested. Existing source watching remains independent, not triggered by layout.
- Preference `workspace/image_layout` survives a new window through a temporary QSettings
  INI store; it is absent from project serialization. Owner preferences were not used.
- Type descriptions and + remain available through the fixed toolbar, including zero-active-
  slot types. Grouped descriptions retain their widgets/expanded state. Tests exercise
  description text, slot addition, limit disablement and keyboard focus.
- The removed type-heading button invoked the same image-type-in-set scope as a card.
  Project/set controls, card processing, scope selector and View → Selected image type
  processing retain access; the View action covers the selected zero-slot type too.
- Processing controls are retained above comparable Original/crop and Processed output
  panels. Settings scroll content is explicitly visible within the region; hiding the
  whole region removes its allocation. Tests measure both viewports growing on collapse,
  retaining controls/current values, recipe, normalized crop, buffers, serial and output state.
- Long help including unbroken strings wraps and internally scrolls without widening a
  500-pixel dialog. Actual Ctrl+C copies selected Qt label text. Form labels/information
  are plain selectable/copyable text; long-row wrapping and bounded field hints constrain width.
- Portrait (240x720), landscape (720x240), square (400x400) and cropped output preserve
  displayed aspect and fit viewport bounds across window resizing/collapse/reflow.
  Crop corner hit testing still works after reflow; no coordinates change on geometry alone.
  All existing interaction, cancellation/cache, assignment/drop, export and persistence tests
  remain in the full suite. Column calculation reserves existing thumbnail width plus card
  padding; a landscape-preview regression sweeps 1000–1560 logical window widths without
  clipping or replacing the cached pixmap.

## Native Windows scaling probes

Automated Qt Windows-platform probes with ISC's actual inherited window stylesheet,
generated 400x1600 RGBA input and saved normalized crop. Source/recipe/crop and processed
pixmap identities were compared before/after geometry changes. No manual visual-review,
new codec/game compatibility or inference-quality claim is inferred from these probes.
Windows display scaling was supplied per test process; system settings were not changed.

| DPR / scale | Available work area | Processing dialog | Original / output, settings collapsed | Original / output, expanded |
| --- | --- | --- | --- | --- |
| 1.0 / 100% | 1920x1032 logical | 1280x900 | 627x663 / 626x663 | 627x357 / 626x357 |
| 1.5 / 150% | 1280x688 logical | 1203x647 | 588x410 / 588x410 | 588x189 / 588x189 |

Collapse restored the original sizes exactly. Long unbroken help did not enlarge either
dialog. At width 480, native panes remained side-by-side at 227/226 pixels wide and expanded
to the available height; the offscreen style chose a vertical stack at its narrower minimum
hint. Both arrangements fit their images. OK/Cancel remained inside the available work area.
Native workspace probes used 1600x850 at 100% (five columns) and 1203x650 at 150% (three
columns), exercising Grouped and Compact with identical card instances and isolated INI stores.
Other font/theme/multi-monitor or smaller-than-minimum combinations are not verified.

## Commands and outcomes

```powershell
$env:QT_QPA_PLATFORM='offscreen'
python -m pytest tests/test_gui_layout.py -q --basetemp=.tools/layout-focused2
$env:ISC_REQUIRE_RUNTIME_TESTS='1'
python -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/layout-full --junitxml=.tools/layout-full.xml
python -m ruff check .
python -m ruff format --check .
uv build --offline
```

Used repository `.venv` and local `.tools/uv.exe` (documented commands assume activated
environment / uv on PATH). Eight focused layout cases passed, plus 21 existing focused
processing/refinement cases. Full suite: **486 passed, 3 skipped, 4 warnings in 65.03 s**.
Skips are one unavailable Windows directory-symlink privilege and two deliberate real-model
opt-ins. Warnings are the existing Qt drag-event constructor deprecations. Ruff passed.
All 11 current example structures, semantic integrity, round trips and template parity passed.
Source/wheel builds passed offline. The isolated installed wheel (desktop/imaging only,
without optional removal dependencies) passed imports, packaged schemas, actual encoders,
BMP export, original preservation, explicit GUI preview, unavailable-removal/disable recovery
and current-format reopen. Archive inspection excludes local data/tools/models/environments.
No dependency or lock updates were needed.

## Remaining limits

This retains a widget grid rather than implementing lazy/virtualized large-set rendering.
Scroll restoration keeps the numeric position where possible and clamps when content becomes
shorter; it is not a new persistent per-slot selection/anchor system. UI fit uses natural
minimum hints, current screen work area and existing Qt display scaling; unusual font/theme
or multi-monitor cases need later owner/release inspection. No processing, cancellation,
export or model behavior changes were made. Normal tests remain independent of model/network
downloads; no new real inference evaluation was needed for this layout-only pass.
