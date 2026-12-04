# Processing-configuration GUI correction — 2026-12-04

DEC-043 is implemented after the checks below / pending owner review. This supersedes
DEC-042's processing-description-box instruction and the earlier first-slot defaults UI.
No stage expansion, persisted schema/annotation changes, compatibility aliases or migrations.
The checkout was clean before work; owner editor configuration, personal data and the owner's
already-running ISC project were preserved.

## Behavior and regression evidence

- Processing form labels now have actual Preferred/minimum layout width rather than Ignored
  hints, in adjacent form columns. Wrap where needed. Tests inspect nonempty visible regions,
  whole-word width, wrapped height and label/control geometry under ISC's inherited styling,
  not only accessible names or isVisible. Dropdown widths remain bounded independently.
- Short control/option tooltips replace Processing help boxes and the scope selector. Authored
  image-type/field descriptions retain their separate existing presentation. Resize explanations
  preserve actual no-upscale Fit/Crop and exact Pad-canvas behavior; no pixel algorithms changed.
- One ProcessingComboBox handles configuration in the processing forms and project/set folders,
  retention, naming choices, layout preference and export policy/actions. Closed wheel events
  preserve selections/signals/settings/drafts/dirty state; the containing settings viewport
  scrolls. Focused and unfocused cases are covered. Intentional keyboard/popup mouse selection
  and open-popup option scrolling are tested. No global interception of unrelated controls;
  image-type navigation remains separate.
- Project processing defaults is labelled beside its compact button and works with no sets,
  templates, slots or images. Set/type defaults identify their fixed scope and need no source;
  the optional Badge type is exercised with zero active slots. Shared forms have no crop,
  original/output previews, slot controls or worker creation. Both project removal enablement
  and model selection are exposed beside the other existing defaults.
- The existing effective_recipe now supports omitted contexts: project only, project/set, or
  project/set/type without an index. The same precedence loop resolves these scopes and full
  image recipes; no first-slot lookup, fabricated model/slot or duplicate resolution engine.
- Widgets represent explicit stored fields or inheritance; an effective scope summary is separate.
  Inherit/mixed/blank/zero UI states map to already-supported omitted/None preferences. Editing
  another field does not materialize inherited removal/model settings or template dimensions.
  Restore inheritance and current-format round trips are tested.
- Detached drafts and validation are reused. OK applies only format/processing at the chosen
  scope after document-generation checks; Cancel applies none. Tests compare other sets,
  assignments, slot crops/removal/models and output policy before/after. Defaults editing is
  checked with worker/render/removal/preview entry points replaced by failure traps.
- Card processing now explicitly means individual-image crop, original/output comparison and
  slot removal/model overrides. Default changes never rewrite saved crops. Existing tests were
  updated to configure shared defaults through the new forms before exercising the same crop,
  persistence, late-result, cancellation, cached-output, explicit-refresh and export safeguards.

## Commands and results

Environment: Windows 11 build 26200, repository .venv, Python 3.13.18, PySide6 6.12.1.
Local uv was .tools/uv.exe; commands below use the activated-environment equivalents.

```powershell
$env:PYTHONUTF8='1'
$env:QT_QPA_PLATFORM='offscreen'
$env:ISC_REQUIRE_RUNTIME_TESTS='1'
python -m pytest tests/test_processing_configuration.py tests/test_gui_layout.py tests/test_processing_desktop.py tests/test_refinement_workflow.py -q --basetemp=.tools/configuration-focused-2
python -m pytest -q -o faulthandler_timeout=55 --basetemp=.tools/configuration-full --junitxml=.tools/configuration-full.xml
python -m ruff check .
python -m ruff format --check .
uv build --offline
```

Focused tests: **46 passed in 21.30 s**, including 17 new configuration cases. Full suite:
**503 passed, 3 skipped, 4 warnings in 60.61 s**. Skips are one unavailable Windows directory-
symlink privilege and two deliberate real-model opt-ins. Warnings are existing Qt drag-event
constructor deprecations. Initial focused runs caught an overstrict one-line label assertion
(wrapped text is valid) and a missing test import; corrected before passing runs.

Ruff and formatting passed. All 11 current fixtures/examples passed structural validation,
semantic integrity, current project round trips and template/saved-template parity. Both dialog
interfaces import. Offline source/wheel builds passed; uv warned about its in-tree cache and
fell back from hardlinks to copies. Distribution inspection excludes local tools/environments/
projects/imports/exports. No dependency or lock updates were needed. Normal checks download
no artwork/models and make no new real-inference or external application compatibility claim.

## Actual GUI inspection, separate from widget tests

Opened an isolated running ISC instance with a disposable empty project and independent INI
preferences. Activated that specific window; the owner's existing project was not operated.
Through native Windows input, expanded Project settings and opened its visibly labelled
Project processing defaults button. Confirmed actual rendered adjacent labels, inherited choices,
project removal/model controls and absence of crops/previews/slot controls. Opened the removal
popup and selected enabled; its effective summary changed to removal on without an image.
Narrowed the dialog to approximately 480 logical pixels; labels remained readable and wrapped.
A first border-drag attempt did not resize; a fresh edge-based drag narrowed it. Wheel input
left the selected value unchanged; parent-scroll movement is established by the automated
viewport tests, not claimed from this native observation. Escape cancelled the draft and the
main project remained Saved; the disposable inspection window was closed.

Separate hidden native Windows Qt geometry probes at 100% and 150% scaling checked project,
set and zero-slot image-type forms at 900 × 650 and 480 × 400 logical pixels. Labels retained
visible regions, whole words, wrapped heights and adjacency; closed controls were at most
275 logical pixels. Serialized drafts remained unchanged. These are native geometry checks,
not physical multi-monitor or complete owner acceptance. Set/type OK/Cancel and inheritance
were exercised by Qt tests, not separately through native input in this pass.

## Remaining limits

Owner inspection remains pending. No screenshot or walkthrough deliverables were created.
Unusual themes/fonts, mixed-DPI monitor transitions and physical trackpad behavior need later
owner/release inspection. Full-resolution processing, model availability, export and source
safety are preserved through existing regressions, without new model quality/codec claims.
This does not complete Stage 4 or broader pending compatibility/scale work.
