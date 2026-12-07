# Vulkan, incremental inspection and explicit previews — 2026-12-05

Default CPU artifact/hosting statements below are historical: DEC-052 selects the public
FP32 ONNX. Current pins, backup and comparison: [public ONNX verification](public-onnx.md).


Historical checkpoint: its intermediate limits and fixed crop-after-only behavior are
superseded by DEC-050; see [current crop-order verification](crop-order.md). Hardware
measurements below remain the evidence from this checkpoint.

Focused processing/export refinement DEC-048–049, **pending owner inspection**. Stage 4
is not started; broader compatibility, scale and release acceptance remain unchanged.
The owner's separate `Background removal planned.` wording correction is included.

## Documentary evidence versus execution

[The Vulkan guide](../vulkan.md) records official release URLs, revisions, exact byte counts,
locally calculated hashes, model comparison, terms and prerequisites. Release metadata had
no publisher digests. The executable-only release lacks weights: the separate official model
archive was checked, and only selected components extracted. No artwork was downloaded or
bundled; upstream demo files inside the archive were not extracted.

The tracked command below actually passed against downloaded official verification inputs:

```powershell
.tools/sr-export-env/Scripts/python.exe tools/verify_ncnn_weights.py .tools/realesrgan-export/RealESRGAN_x4plus.pth .tools/vulkan-research/selected/models/realesrgan-x4plus.param .tools/vulkan-research/selected/models/realesrgan-x4plus.bin
```

351 convolution layers, 16,684,416 weights, zero FP16 truncation mismatches, zero bias
mismatches, all 33,424,520 bytes consumed; maximum float32-to-FP16 error
0.0034809112548828125. This proves parameter relationship, not pixel parity.

## Actual Windows GPU and pixel verification

Windows 11 x64 build 26300, CPython 3.13.18, Pillow 12.3.0, NumPy 2.5.5,
ONNX Runtime 1.32.0. GPU **Radeon RX 570 Series**, Windows driver **31.0.21921.1000**,
reported adapter RAM 4,293,918,720 bytes. Official executable v0.2.0, x4plus weights pinned
in the guide, GPU0, native4×, tile64, prepad10, no TTA, threads1:1:1. Actual NCNN diagnostics:
FP16 packing/storage enabled, arithmetic disabled (FP32); subgroup64. This is direct
hardware evidence, not an inference from Upscayl support.

Explicit preparation used locally downloaded and verified official archives. A generated
41×57 source produced a decoded nonblack 164×228 PNG, exit0, in 3.69 seconds. Local previous
illustration and owner-authorized portrait inputs were reduced to modest test dimensions;
original bytes were hashed before/after and unchanged. Results stay ignored in `.tools/`.

| Input / output | Uncached ONNX CPU | Uncached Vulkan | Evidence |
| --- | ---: | ---: | --- |
| Illustration 72×96 → 288×384 | 3.113 s | 6.655 s | GPU includes first control calibration/startup |
| Portrait 72×96 → 288×384 | 2.696 s | 3.215 s | Calibration already complete |
| Portrait 287×384 → 1148×1536 | 66.745 s | 16.439 s | Fresh GPU process includes calibration/startup |

The larger measured sample was about 4.06× faster on GPU; tiny requests were slower. These
are observations on a busy desktop, not a controlled benchmark or universal acceleration
claim. Both stages' completed caches were empty for measured calls. Model/session startup,
subprocess/disk overhead and control calibration differ between runs.

The two small CPU/GPU RGBA comparisons had maximum/mean absolute 8-bit differences
**24 / 0.93175** and **97 / 1.00471** respectively (identical alpha included in mean).
Visual inspection of the small portrait CPU/GPU outputs found recognizable similar images,
without black/corrupt output. No universal quality advantage or pixel identity is claimed.
Real Vulkan → **InSPyReNet Base** then completed in **14.402 s**, producing **288×384 RGBA**,
alpha0–254. Its fixed1024 mask inference did not reduce the supplied working resolution.

A longer first medium-size GPU attempt exposed a diagnostics bug: verbose progress displaced
the device header and falsely reported a changed device. Device lines now have independent
bounded storage; a 25,000-line regression covers this. The successful medium retry above is
reported separately from that failed attempt. Intermediate PNG metadata is stripped so the
external decoder cannot reinterpret source EXIF/ICC; final metadata remains ISC's responsibility.

## Deterministic regression checks

Normal tests use generated files/fake subprocesses and never download models. New coverage:
verified/idempotent preparation, atomic failure, extraction paths, explicit arguments/model,
output validation, black-control versus legitimate black input, long diagnostics, termination/
kill/reap/temp cleanup, Auto/Vulkan/CPU, explicit fallback consent, no retry after cancellation,
backend cache separation; shared-source flights/current metadata reuse, changed sources,
evicted thumbnails, save/review pending delivery/cancel, affected-only web-retention updates;
visible execution preference, independent original loading, explicit refresh, cache reuse and
cancellable GUI fallback questions. Existing CPU/removal/crop/alpha/persistence/export guards
remain in the complete collection.

Final complete collection was run in two fresh process groups to avoid the previously
recorded host Qt test-order stall, without omitting tests:

```powershell
.venv/Scripts/python.exe -m pytest tests/test_desktop.py tests/test_incremental_inspection.py -q --basetemp=.tools/vulkan-full-desktop --junitxml=.tools/vulkan-full-desktop.xml
.venv/Scripts/python.exe -m pytest tests --ignore=tests/test_desktop.py --ignore=tests/test_incremental_inspection.py -q --basetemp=.tools/vulkan-final-core --junitxml=.tools/vulkan-final-core.xml
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check .
```

**70 passed / 4 existing Qt warnings in 85.39 s**, plus **511 passed / 4 skipped in
30.42 s**: **581 passed, 4 skipped overall**. Skips: unavailable directory-symlink privilege,
two opt-in real removal checks, one opt-in real CPU model check (real inference was verified
separately above). Warnings are existing deprecated Qt drag-event constructors. Existing
localhost/hardlink safety tests ran with required OS access. After the final concise fallback
question wording, the 20 Vulkan/execution GUI checks passed again in 16.24 s.

Ruff lint/format and `git diff --check` pass. All **11** current authored application/template/
project examples pass structural validation, domain integrity and project round trips; practical
example tests verify embedded template parity/naming. `uv lock --offline --check` passes with
unchanged dependency resolution. No runtime dependency was added.

## Native GUI inspection

Used an isolated generated-image project and INI preferences, leaving the owner's existing
ISC window/settings untouched. In the inspection process only, the Vulkan installation was
pointed to a deliberately absent directory to exercise failure with the real CPU model.
Observed original-only processing opening, no initial output, persistent adjacent Execution
label and Auto/Vulkan/CPU controls. Explicit Refresh in Auto showed the CPU/missing-components
reason nonmodally, then real 164×228 output. Selecting Vulkan made output stale without
inference; explicit Refresh asked Yes/No for CPU retry. Yes produced actual CPU output while
the selector remained Vulkan and output details reported CPU. Cancel returned to the grid.
Save retained the inspected thumbnail; opening/cancelling export review stayed responsive,
retained card state and did not trigger an Inspecting cycle. The isolated window was closed.
No screenshots/walkthrough deliverables were requested. Automated lifecycle tests supplement
the visible observations; native inspection alone does not count background calls.

## Build and installation

`uv build --offline` builds source and wheel. A fresh installed `[desktop,imaging]` wheel
with **no NumPy/ORT/torch/rembg** ran real Vulkan **19×23 → 76×92 RGBA** in 5.584 s including
calibration/startup; source unchanged, nonopaque alpha retained, project save/reopen passed,
no hardware preference serialized. Explicit CPU correctly explained the missing optional
extra. The first smoke harness passed a ProjectDocument instead of Project to save_project;
the corrected harness passed without a production-code change.

Archive inspection confirms wheel SPDX MIT, all nine full third-party licence texts,
existing InSPyReNet notices and packaged schemas/services. No models/executables/DLLs or
private evaluation inputs in wheel/source; source retains only existing tracked GUI screenshots.
New guides and the parameter-verification tool are included in source. The build tool warned
about its cache inside the checkout and copied rather than hardlinked; archive inspection
confirmed that ignored caches/environments were excluded. An initial overly broad archive
assertion rejected the existing tracked documentation screenshots; narrowed inspection
separates those from private evaluation images. No packaging change was needed.
The updated installed CPU wheel also passed real 17×19 → 68×76 inference, alpha/source
preservation and project persistence with no torch/rembg. The final wheel was reinstalled
without dependency changes; CLI/import/schema checks passed.
A Windows default-encoding error during documentation editing was corrected to explicit UTF-8;
all versioned text was checked again before the final build.

## Material limits

One Windows x64 GPU/driver tested, GPU0 only; no broad device/OS compatibility claim. Fixed
tile64/host estimates cannot guarantee VRAM or allocation success. Temporary disk and the
Microsoft VC++ OpenMP/Vulkan runtime prerequisites remain. CPU artifact hosting remains
unresolved; its verified local installation remains supported. FP16/tiling can produce
numerical/edge differences; no pixel-identity requirement. CPU kernels remain cooperatively
cancellable; Vulkan can be terminated. Stat-based display monitoring cannot detect every
identical-stat edit; full export checks are independent. Future frozen-package licensing/
redistribution audits remain Stage 8 work. No new models or unrelated stage work.
