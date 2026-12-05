# 40 MP and manual crop order — 2026-12-05

DEC-050 focused refinement, pending owner inspection; fixed stage numbering/status unchanged.
Current contract: [processing.md](../processing.md). No migrations, aliases or legacy readers.

## Deterministic evidence

Pure geometry tests exercise exactly **40,000,000** intermediate pixels, adjacent
representable x4 counts **39,999,984 / 40,000,016**, all requested source/crop/order examples,
final-dimension independence, AI-off/no-crop behavior and fractional source-edge rounding.
Both backend preflights accept eligible input sides over 4096, reject excessive intermediate
pixels and retain dynamic memory checks. A fake ONNX graph actually runs the tiled adapter
on **5000×2 → 20000×8**, with all input tiles ≤192 pixels per side, preserving alpha.
No 40-MP neural allocation is needed to prove an inclusive dimensional boundary.

Generated EXIF-oriented patterned PNG tests cross both orders, AI on/off, removal on/off and
crop/no-crop. Mocked enlargement uses nearest pixels and removal is identity so the selected
region can be compared byte-for-byte, detecting double crops, shifted framing and rounding
disagreements. Real neural results may differ with available image context; identical output
pixels between before/after are not promised.

Persistence tests cover omitted after default, project/set/type inheritance, explicit slot
overrides, current-format round trips, schema rejection of uninterpretable values in all four
locations and order-only slot-reduction protection. Existing generic codec needs no special
reader. Stage cache tests use the real adapters with deterministic inference: crop-after reuses
full-image AI/masks; crop-before changes their actual inputs, while downstream format edits and
identical inputs remain reusable. Final previews include order in recipe identity.

Review tests reject an after-order 64-MP intermediate without calling either AI stage, retain
inference-free eligibility for a before-order 16-MP crop and enforce the existing partial policy.
The eligible unrelated source exports unchanged; the blocked image is omitted explicitly,
has no output and keeps its original. No requested processing/order is silently disabled.
GUI tests cover rendered adjacent labels at narrow width, all default scopes, inheritance,
detached OK/Cancel drafts, explicit refresh, stale/cached output, keyboard selection and
save/reopen. Existing wheel-protection tests enumerate all configuration combos, including
Crop order; defaults editing performs no inference. Existing cancellation/publication/source
and retention regressions remain part of the full suite.

One former test expected crop edges rounded against the enlarged image (5-wide half-crop
gave10 working columns). It now correctly expects source rounding to2 columns then4×=8;
prediction and renderer use identical source-space edges. Initial new harness issues (no-op
byte-copy payload and Qt enum name) were corrected without weakening operational assertions.

## Native interface evidence

Actual Windows Qt GUI, isolated generated 41×57 PNG/project and temporary INI preferences;
the owner's existing ISC window/project/preferences were untouched. Opening individual
processing loaded only the original. Expanding settings showed the persistent **Crop order**
label and inherit / Crop after processing / Crop before processing choices without excess
width. Changing to before retained the crop rectangle, left output stale and changed predicted
AI intermediate from **164×228 = 37,392** to **100×128 = 12,800** pixels. No output processing
started until explicit Refresh. Actual Vulkan preview then reported **100×128 PNG**, matching
prediction and selected framing, with effective backend diagnostics.

OK applied the individual draft and updated the card. Project defaults separately showed an
inherited Crop order with effective after, no slot crop/previews; Cancel left defaults alone.
Native Save succeeded; reopening that file through the normal service confirmed the individual
before override. The saved isolated window was closed. Automated tests cover set/type scope,
wheel events and remaining layout/serialization combinations beyond this native inspection.
An existing hardlink regression triggered a 360 Total Security prompt; the owner cleared it.
No security dialog was operated by the agent. No screenshot/walkthrough artifacts produced.

## Real-model evidence, separate from mocks

Same Windows 11 x64/Radeon RX 570 driver 31.0.21921.1000 and pinned official v0.2.0 NCNN
tile 64 x4plus artifacts as [the preceding verification](vulkan-inspection.md). CPython 3.13.18,
Pillow 12.3.0, NumPy 2.5.5, ORT 1.32.0. Prepared CPU/Vulkan/InSPyReNet models only; no downloads.
Generated 17×23 RGBA source, normalized crop(0.13,0.17,0.61,0.57) selects 11×13 source pixels.

| Actual operation | Output | Observed time |
| --- | --- | ---: |
| ONNX CPU, crop after | 44×52 RGBA | 0.982 s |
| ONNX CPU, crop before | 44×52 RGBA | 0.136 s |
| Vulkan, crop after | 44×52 RGBA | 5.486 s |
| Vulkan then InSPyReNet, crop after | 44×52 RGBA; alpha 0–6 | 15.438 s |
| Vulkan, crop before | 44×52 RGBA | 3.162 s |
| Vulkan then InSPyReNet, crop before | 44×52 RGBA; alpha 0–136 | 13.451 s |

Source bytes unchanged. Order changes removal context, so different masks are expected.
These are tiny integration checks, not quality judgments or controlled speed comparisons:
first calls include model/session/control calibration startup, and removal calls reuse completed
upscaling. Artifacts/results stay ignored in `.tools/crop-real/`. Full 40-MP inference and very
long-side inference on actual GPU were not stress-tested; available memory/VRAM remains a
runtime condition, even when geometry is eligible.

## Delivery checks

The full collection runs in two fresh process groups to avoid the previously recorded host
Qt test-order stall, including every collected test:

```powershell
.venv/Scripts/python.exe -m pytest tests/test_desktop.py tests/test_incremental_inspection.py -q --basetemp=.tools/crop-final-desktop --junitxml=.tools/crop-final-desktop.xml
.venv/Scripts/python.exe -m pytest tests --ignore=tests/test_desktop.py --ignore=tests/test_incremental_inspection.py -q --basetemp=.tools/crop-delivery-core --junitxml=.tools/crop-delivery-core.xml
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check .
```

Desktop/inspection group: **70 passed / 4 existing Qt drag-constructor warnings in 134.80 s**.
Final remainder, including the added long-side/schema cases: **551 passed / 4 skipped in
37.78 s**. Total: **621 passed, 4 skipped**, all 625 collected cases accounted for.
Expected skips: unavailable directory-symlink privilege, two opt-in removal tests and one
opt-in real CPU model test (real integrations above ran separately). No ordinary test downloads.

Ruff lint/format and all 11 current authored example structural/domain/round-trip validations
pass. Existing examples omit crop_order and retain after; embedded-template parity tests pass.
`uv lock --offline --check` passes, unchanged dependencies. `uv build --offline` builds source
and wheel. Installed-wheel `[desktop,imaging]` checks passed without NumPy/ORT/torch/rembg:
both crop orders preserve alpha/source bytes, inclusive eligibility, new-schema persistence,
empty-project defaults and CLI startup. No dependency changes/model downloads needed.
Archive inspection confirms packaged current code/schema/licences and source guide/tests,
with no models/executables/private evaluation inputs/environments. The build tool warned about
its in-checkout cache and fell back from hardlinks; ignored files remain excluded. Ongoing limitations: one actual GPU/driver, resource estimates cannot guarantee
allocations; crop-before can change AI edges/masks; cancellation remains backend-specific as
documented. No universal in-game/codec, release-package or large-image performance claim.
