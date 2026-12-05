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
not a blanket guarantee about training-data rights. Both recorded checkpoint and ONNX hashes
were calculated locally. See `docs/super-resolution.md` for exact provenance and limitations.
Model redistribution/hosting requires a separate owner decision; nothing was uploaded.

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
