# Third-party notices and model terms

ISC-owned code is Copyright (c) 2026 TheAsarya, licensed under MIT (`LICENSE`).
This does not relicense dependencies, model weights, user artwork, source images or exports.
No model binaries or private evaluation images are bundled in ISC distributions.

## Real-ESRGAN x4plus

The super-resolution adapter follows the RGB normalization, prepadding, tile-context/trim
and clamping/rounding procedure of Xintao Wang's Real-ESRGAN. Adaptations: NumPy repeated
reflection for tiny images, bounded CPU tiles, Pillow LANCZOS alpha, cooperative cancellation,
resource checks and ISC caches. Upstream code is BSD-3-Clause, Copyright (c) 2021 Xintao Wang;
the complete notice is in `third_party_licenses/Real-ESRGAN-BSD-3-Clause.txt`.

Source: https://github.com/xinntao/Real-ESRGAN/tree/a4abfb2979a7bbff3f69f58f58ae324608821e27
The upstream tile method acknowledges ata4/esrgan-launcher (Apache-2.0); its full licence is
retained in `third_party_licenses/esrgan-launcher-Apache-2.0.txt`.
The development exporter loads pinned BasicSR RRDBNet definitions (Apache-2.0), without
modifying their function bodies; see `third_party_licenses/BasicSR-Apache-2.0.txt` and
https://github.com/XPixelGroup/BasicSR/tree/8d56e3a045f9fb3e1d8872f92ee4a4f07f886b0a.
The downloaded upstream Python definitions are not bundled. ISC's exporter uses only
registration stubs and selects definitions to exclude unrelated training imports.

The official `v0.1.0/RealESRGAN_x4plus.pth` release checkpoint supplies `params_ema`.
The repository declares BSD-3-Clause; no separate checkpoint licence statement or publisher
checksum was found in the release metadata reviewed on 2026-12-05. ISC records this evidence,
not a blanket guarantee about training-data rights. The checkpoint and backup ONNX hashes
were calculated locally. See `docs/super-resolution.md` for exact provenance and limitations.

Default ONNX artifact (DEC-052): othytenk's FP32 export at immutable Hugging Face revision
`b20f3321199c8f4fd0a681642adcd3af86609c05`:
https://huggingface.co/othytenk/realesrgan-x4plus/tree/b20f3321199c8f4fd0a681642adcd3af86609c05.
The publisher declares BSD-3-Clause and credits Wang, Xie, Dong & Shan, Real-ESRGAN,
ICCV Workshops 2021. Its full LICENSE matches the retained Real-ESRGAN notice above.
The publisher's README/LFS SHA-256 and size were independently verified on download;
its 702 named parameter arrays and graph operations match ISC's local backup exactly.
No additional rights concerning training data are inferred. Explicit preparation downloads
from that public source; ISC uploaded and bundles neither ONNX artifact. The locally
converted file remains an ignored backup, without requiring PyTorch for runtime use.

## Background removal

- InSPyReNet / transparent-background: MIT, Copyright (c) 2021 Taehun Kim.
  Existing complete upstream/export notices in `src/isc/notices/` remain packaged.
- Optional rembg: MIT, Copyright (c) 2020 Daniel Gatis; complete notice in
  `third_party_licenses/rembg-MIT.txt`. Its licence does not cover every downloaded model.
- U²-Net / U²-NetP: Apache-2.0, complete text in `third_party_licenses/U2-Net-Apache-2.0.txt`.
  The author states released models follow that licence, with separate dataset caveats:
  https://github.com/xuebinqin/U-2-Net/issues/208.

Background model/export provenance and qualification remain in `docs/background-removal.md`.

## Distribution boundaries

ONNX Runtime and ONNX are MIT; NumPy uses BSD-3-Clause; Pillow uses HPND-style terms;
Qt/PySide have LGPL/GPL/commercial options, with their own distribution requirements.
Other dependency notices remain applicable. This list is not a claim that every optional
binary dependency has been audited for a future packaged release. Stage 8 redistribution
verification remains outstanding. Full notices here accompany ISC wheels/source archives;
third-party licences are preserved separately from ISC's MIT licence.

## Optional official Real-ESRGAN NCNN Vulkan executable

Official v0.2.0 Windows executable, revision
`37026f49824c5cf84062e7c6a5dd71445dcf610f`:
https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan/releases/tag/v0.2.0.
MIT Copyright (c) 2021 Xintao Wang and Copyright (c) 2019 nihui; complete release notice:
`third_party_licenses/Real-ESRGAN-ncnn-vulkan-MIT.txt`.

Pinned upstream submodules establish NCNN revision
`6125c9f47cd14b589de0521350668cf9d3d37e3c` (BSD-3-Clause, Tencent; full text
`third_party_licenses/NCNN-BSD-3-Clause.txt`) and libwebp revision
`8ea81561d2fdd382da60f57958741a7c23a18eb6` (BSD and separate patent grant;
`third_party_licenses/libwebp-BSD.txt`, `third_party_licenses/libwebp-PATENTS.txt`).
Sources: https://github.com/Tencent/ncnn/tree/6125c9f47cd14b589de0521350668cf9d3d37e3c
and https://github.com/webmproject/libwebp/tree/8ea81561d2fdd382da60f57958741a7c23a18eb6.

The executable-only archive lacks x4plus weights. Selected NCNN model artifacts come from
https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.5.0. Parameter-level comparison
establishes the same official params_ema checkpoint described above, with FP16 rounding;
not a claim of pixel identity or a new licence grant. Repository/model terms remain independent
of the MIT executable and ISC. No separate checkpoint licence or training-data assurance was found.

Preparation installs only the verified executable, its LICENSE and selected x4plus param/bin.
No executable, model, demo artwork or Windows DLL is bundled in ISC distributions. Installed
system Vulkan/VC++ OpenMP runtimes retain their own terms; ISC does not copy upstream bundled
DLLs. Exact archive/component hashes, sizes and disclosure are in docs/vulkan.md. Pins are
locally calculated, not publisher digests. Future frozen-package/static-dependency notice and
runtime redistribution audits remain Stage 8 work; this is not blanket packaging clearance.
