# Processing controls and compact-card addition — 2026-12-04

DEC-042 is a targeted presentation supplement, pending owner review. Stage 4 is not started
by this work or marked complete. No schemas, core/services, dependencies, processing semantics,
project records or compatibility machinery changed. The tree was clean before this pass;
personal settings/data and existing fixtures were preserved.

## Focused evidence

All six processing dropdowns use one reusable ProcessingComboBox. Associated visible labels
and accessible names identify scope, format, resize, scope removal and scope/slot model.
Resize marks inherited/override state; optional Processing help names the scope's stored mode
and the selected slot's effective mode, explains choices and includes complete current strings.
Wrapped plain text can be selected and actually copied with Ctrl+C. Help uses existing settings
scrolling, remains hidden until requested and does not consume permanent preview space.

Tests exercise long option strings in a 510-pixel dialog, compact closed widths, wider full-text
popups, deliberate keyboard selection and mouse selection in an opened popup. Closed-wheel
checks deliver Qt wheel events over all six controls both focused and unfocused: selection
signals, serialized draft and preview serial remain unchanged while the settings scrollbar
moves. A long opened popup still scrolls its options normally. Presentation tests trap image
inspection, preview rendering and removal calls to detect unintended work.

Compact card + uses the same _add_slot / count-change operation as Grouped. Tests add Expression
slots through counts 6–8, compare grid/type/index order, assert maximum disablement and check
Portrait/Badge limits. Existing assignments in the target type, other assignments, an edited
manual identifier, crops, explicit slot removal/model choices and all other serialized data
remain unchanged apart from the intended count. Switching layouts preserves data and hides +
on Grouped cards. Existing toolbar zero-slot addition and Grouped actions remain available.

Resize guidance was checked against services/processing.py, not used to change the engine.
Fit caps its scale at one without upscaling; Crop scales its output target down where needed
before ImageOps.fit; Pad always creates the requested canvas around the fitted image. Manual
crop precedes these modes. Existing actual-pixel processing tests and crop/cancellation/cache/
inheritance/refresh/export regressions remain in the full suite. No model download or new
real inference claim is involved.

## Commands and outcomes

Used the repository .venv, Python 3.13.18 and PySide6 6.12.1 on Windows 11 (build 26200). Local uv is .tools/uv.exe;
commands below use the activated environment equivalents:

```powershell
$env:PYTHONUTF8='1'
$env:QT_QPA_PLATFORM='offscreen'
$env:ISC_REQUIRE_RUNTIME_TESTS='1'
python -m pytest tests/test_gui_layout.py tests/test_processing_desktop.py tests/test_refinement_workflow.py -q --basetemp=.tools/controls-qt-final
python -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/controls-full-final --junitxml=.tools/controls-full-final.xml
python -m ruff check .
python -m ruff format --check .
uv build --offline
```

The final focused run passed **35 tests**, including 14 layout/control cases. Earlier iterations
caught two new-test assertion mistakes, an incomplete helper edit and an incorrect expectation
about existing effective-scope behavior; corrected before final checks. The final full suite passed **492 tests, 3 skipped, 4 warnings in 60.14 s**. Expected skips concern one unavailable Windows directory-
symlink privilege and two explicit real-model opt-ins; existing warnings are Qt drag-event
constructor deprecations. Ordinary checks use no network/model downloads.

All 11 current examples passed structural validation, semantic integrity, project round trips
and authored-template/embedded-template parity. README's import, --help, application/template/
project validation and lexical preview commands passed. The preview correctly reports unresolved
extensions without inspection. Ruff and formatting passed. Offline source/wheel builds passed;
uv warned about its in-tree cache and fell back from hardlinks to copies. Archive inspection
confirmed no .tools, environments, personal projects, imports or exports were included.

Separate hidden native Windows Qt probes at 100% and 150% scaling used inherited ISC styling,
synthetic empty slots, no image processing and isolated INI preferences. At both scales,
1100 × 760 and 510 × 650 logical-pixel dialogs stayed at the requested width, with closed combos
at most 275 logical pixels. Focused wheel input on all six controls scrolled settings and
preserved the draft/serial. These were programmatic Qt checks, not owner interaction or a
new external-application compatibility test. Owner settings were not changed.

## Limitations

Owner GUI acceptance is pending. No screenshots or walkthroughs were requested or produced.
Native probes cover geometry and closed-wheel handling; popup/clipboard/keyboard interactions
were exercised by Qt regression tests offscreen. Unusual system themes, font sizes, mixed-DPI
monitor transitions and physical trackpad behavior remain owner/release inspection items.
These changes retain the current widget grid and explicit refresh policy. No broader stage
scope, processing algorithm or optional-model compatibility claim was added.
