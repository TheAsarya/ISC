"""Pinned official Real-ESRGAN NCNN executable; explicit preparation, isolated subprocesses."""

import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
import zipfile
from collections import deque
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from threading import Lock, Thread
from urllib.request import urlopen

from isc.services.background import fingerprint
from isc.services.web_import import check_cancel


class VulkanUnavailable(ValueError):
    pass


@dataclass(frozen=True)
class Archive:
    url: str
    size: int
    checksum: str
    files: tuple


# Publisher release API supplied no digests. These hashes are locally calculated.
ARCHIVES = (
    Archive(
        "https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan/releases/download/v0.2.0/"
        "realesrgan-ncnn-vulkan-v0.2.0-windows.zip",
        2159606,
        "1bbbdb12d470af80b035c773682e144c6c2f6ece9210832a289af0a48ce3fa9a",
        (
            (
                "realesrgan-ncnn-vulkan.exe",
                "realesrgan-ncnn-vulkan.exe",
                6161408,
                "07e49f7cbb4ede01ae4dd4c399d3a7e5846e3d2085c3128eff881e55cb7b1a0c",
            ),
            (
                "LICENSE",
                "LICENSE",
                2274,
                "b14514ee5a83e198178f0cdb7369ca5f12eb2ba8712f23959bb3d4e1fe0a726a",
            ),
        ),
    ),
    Archive(
        "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"
        "realesrgan-ncnn-vulkan-20220424-windows.zip",
        45474481,
        "abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d",
        (
            (
                "models/realesrgan-x4plus.param",
                "models/realesrgan-x4plus.param",
                116029,
                "35330ececcea33b6c397a72548e788d5d53becee4734c50b7fada36e89f10a86",
            ),
            (
                "models/realesrgan-x4plus.bin",
                "models/realesrgan-x4plus.bin",
                33424520,
                "713ee713b0353afaa27976f0563a64a5043bd70b9bd8936c2e26e25ebcdbcddf",
            ),
        ),
    ),
)
SUPPORTED = os.name == "nt"
REVISION = "official-v0.2.0-37026f4-x4plus-fp16storage-fp32arith-tile64-prepad10-alpha-lanczos-v1"
TILE = 64
TIMEOUT = 600
_VERIFY = {}
_LOCK = Lock()
_PREPARE_LOCK = Lock()
_DEVICE = "unverified GPU 0"
_CALIBRATED = set()


def installation():
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return base / "ISC" / "models" / "vulkan-x4plus-v0.2.0"


def identity(*, verify=False, cancel=None, root=None):
    if not SUPPORTED:
        raise VulkanUnavailable("The pinned Vulkan executable is Windows x64 only")
    root = root or installation()
    records = []
    try:
        for archive in ARCHIVES:
            for _, name, size, checksum in archive.files:
                path = root / name
                token = fingerprint(path)
                if token[1] != size:
                    raise VulkanUnavailable(f"Vulkan {name}: wrong size; Prepare Vulkan again")
                if verify:
                    with _LOCK:
                        verified = _VERIFY.get((name, token)) == checksum
                    if not verified:
                        _verify_file(path, size, checksum, cancel)
                        with _LOCK:
                            _VERIFY[(name, token)] = checksum
                            while len(_VERIFY) > 24:
                                _VERIFY.pop(next(iter(_VERIFY)))
                records.append((name, token, checksum))
        return ("vulkan", REVISION, tuple(records), _DEVICE)
    except OSError as error:
        raise VulkanUnavailable(
            "Vulkan components not prepared; use Prepare Vulkan or CPU"
        ) from error


def _verify_file(path, size, checksum, cancel):
    before = fingerprint(path)
    if before[1] != size:
        raise VulkanUnavailable(f"Unexpected size: {path.name}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            check_cancel(cancel)
            digest.update(chunk)
    if digest.hexdigest() != checksum or fingerprint(path) != before:
        raise VulkanUnavailable(f"Checksum mismatch or changed file: {path.name}")
    check_cancel(cancel)


def extract_selected(archive_path, descriptor, target, cancel=None):
    """Never extract arbitrary archive paths, links, DLLs, extra models or demo artwork."""
    _verify_file(archive_path, descriptor.size, descriptor.checksum, cancel)
    with zipfile.ZipFile(archive_path) as archive:
        members = archive.infolist()
        for member in members:
            path = PurePosixPath(member.filename.replace("\\", "/"))
            mode = member.external_attr >> 16
            if (
                path.is_absolute()
                or ".." in path.parts
                or ":" in member.filename
                or stat.S_ISLNK(mode)
            ):
                raise VulkanUnavailable(f"Unsafe archive member: {member.filename}")
        for suffix, destination, size, checksum in descriptor.files:
            matches = [
                m for m in members if m.filename == suffix or m.filename.endswith("/" + suffix)
            ]
            if len(matches) != 1 or matches[0].file_size != size:
                raise VulkanUnavailable(f"Missing/ambiguous archive component: {suffix}")
            output = target / destination
            output.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(matches[0]) as source, output.open("wb") as stream:
                total = 0
                while chunk := source.read(64 * 1024):
                    check_cancel(cancel)
                    total += len(chunk)
                    if total > size:
                        raise VulkanUnavailable(f"Expanded component too large: {suffix}")
                    stream.write(chunk)
                stream.flush()
                os.fsync(stream.fileno())
            _verify_file(output, size, checksum, cancel)


def prepare(cancel=None, progress=lambda value, message: None, *, sources=None):
    """Call only after disclosure/consent. Immutable versioned installation published once."""
    if not SUPPORTED:
        raise VulkanUnavailable("The pinned Vulkan executable is Windows x64 only")
    while not _PREPARE_LOCK.acquire(timeout=0.1):
        check_cancel(cancel)
    try:
        check_cancel(cancel)
        try:
            identity(verify=True, cancel=cancel)
            progress(100, "Vulkan components already installed and verified")
            return str(installation())
        except VulkanUnavailable:
            pass
        target = installation()
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".isc-vulkan-prepare-", dir=target.parent) as tmp:
            staging = Path(tmp) / "installation"
            staging.mkdir()
            for index, archive in enumerate(ARCHIVES):
                path = Path(tmp) / f"{index}.zip"
                if sources is not None:
                    stream = Path(sources[index]).open("rb")
                else:
                    stream = urlopen(archive.url, timeout=15)
                with stream, path.open("wb") as output:
                    total = 0
                    while chunk := stream.read(64 * 1024):
                        check_cancel(cancel)
                        total += len(chunk)
                        if total > archive.size:
                            raise VulkanUnavailable("Unexpected Vulkan archive size")
                        output.write(chunk)
                        progress(
                            (index * 100 + total * 100 // archive.size) // len(ARCHIVES),
                            "Preparing official Vulkan executable / x4plus weights",
                        )
                    output.flush()
                    os.fsync(output.fileno())
                extract_selected(path, archive, staging, cancel)
            identity(verify=True, cancel=cancel, root=staging)
            check_cancel(cancel)
            backup = Path(tmp) / "previous"
            if target.exists():
                os.replace(target, backup)
            try:
                os.replace(staging, target)
            except BaseException:
                if backup.exists():
                    os.replace(backup, target)
                raise
        progress(100, "Vulkan components prepared; device verified on explicit processing")
        return str(target)
    finally:
        _PREPARE_LOCK.release()


def resource_check(width, height):
    from isc.services.super_resolution import MAX_INPUT_SIDE, MAX_OUTPUT_PIXELS, available_memory

    if max(width, height) > MAX_INPUT_SIDE or width * height * 16 > MAX_OUTPUT_PIXELS:
        raise VulkanUnavailable("Vulkan AI exceeds 16-megapixel output / 4096 input-side limit")
    # Host buffers, PNG intermediates and executable/model overhead; VRAM is separate.
    estimate = width * height * (4 + 16 * 12) + 128 * 1024 * 1024
    free = available_memory()
    if free is not None and estimate > free * 0.7:
        raise VulkanUnavailable("Insufficient host memory for Vulkan output; use a smaller source")
    if shutil.disk_usage(tempfile.gettempdir()).free < estimate * 2:
        raise VulkanUnavailable(
            "Insufficient temporary disk space for lossless Vulkan intermediates"
        )


def _run(image, directory, cancel, progress):
    from PIL import Image

    intermediate = image.convert("RGB")
    intermediate.info.clear()  # WIC must not apply source metadata/profile/orientation again.
    intermediate.save(directory / "input.png", "PNG")
    root = installation()
    models = root / "models"
    if len(str(models / "realesrgan-x4plus.param")) >= 256:
        raise VulkanUnavailable("Model path exceeds the official executable's 255-character limit")
    args = [
        str(root / "realesrgan-ncnn-vulkan.exe"),
        "-i",
        "input.png",
        "-o",
        "output.png",
        "-m",
        str(models),
        "-n",
        "realesrgan-x4plus",
        "-s",
        "4",
        "-t",
        str(TILE),
        "-g",
        "0",
        "-j",
        "1:1:1",
        "-f",
        "png",
        "-v",
    ]
    check_cancel(cancel)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        process = subprocess.Popen(
            args,
            cwd=directory,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            shell=False,
            creationflags=flags,
        )
    except OSError as error:
        raise VulkanUnavailable(
            "Cannot start official Vulkan executable; check Vulkan drivers and Microsoft "
            f"Visual C++ OpenMP runtime (vcomp140.dll): {error}"
        ) from error
    tail = deque(maxlen=32)
    device_lines = deque(maxlen=16)

    def drain():
        pending = ""
        while chunk := process.stdout.read1(2048):
            text = chunk.decode("utf-8", errors="replace")
            tail.append(text)
            lines = re.split(r"[\r\n]+", pending + text)
            pending = lines.pop()[-2048:]
            for line in lines:
                if "[0 " in line:
                    device_lines.append(line.strip())
            values = re.findall(r"(\d+(?:[.,]\d+)?)%", text)
            value = min(99, int(float(values[-1].replace(",", ".")))) if values else -1
            try:
                progress(value, "AI upscaling · Vulkan GPU 0 · tile 64\n" + text[-500:].strip())
            except RuntimeError:
                pass  # A closed Qt receiver cannot prevent pipe drainage/reaping.

    reader = Thread(target=drain, daemon=True)
    reader.start()
    started = time.monotonic()
    try:
        while process.poll() is None:
            check_cancel(cancel)
            if time.monotonic() - started > TIMEOUT:
                raise VulkanUnavailable("Vulkan exceeded 10 minutes; use smaller inputs or CPU")
            try:
                process.wait(timeout=0.1)
            except subprocess.TimeoutExpired:
                pass
        check_cancel(cancel)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        reader.join(timeout=2)
        process.stdout.close()
    diagnostic = "".join(tail)[-8192:]
    if process.returncode:
        raise VulkanUnavailable(f"Vulkan exited {process.returncode}: {diagnostic}")
    output = directory / "output.png"
    try:
        if output.stat().st_size > 128 * 1024 * 1024:
            raise VulkanUnavailable("Vulkan output exceeds temporary-file bound")
        with Image.open(output) as result:
            result.load()
            if result.format != "PNG" or result.size != (image.width * 4, image.height * 4):
                raise VulkanUnavailable("Vulkan returned incorrect format or 4× dimensions")
            result = result.convert("RGB")
    except (OSError, ValueError) as error:
        raise VulkanUnavailable(f"Missing/invalid Vulkan output: {error}; {diagnostic}") from error
    return result, " | ".join(device_lines) or "GPU 0 (device diagnostics unavailable)"


def upscale(image, cancel=None, progress=lambda value, message: None):
    """Caller holds the shared inference gate. Never download or fall back here."""
    global _DEVICE
    from PIL import Image

    check_cancel(cancel)
    resource_check(*image.size)
    before = identity(verify=True, cancel=cancel)
    artifact = before[:3]
    with tempfile.TemporaryDirectory(prefix="isc-vulkan-") as temporary:
        root = Path(temporary)
        if (artifact, _DEVICE) not in _CALIBRATED:
            # Known bright control detects the documented black-output failure. No user
            # image brightness rule: genuinely black/dark input remains fully supported.
            control = Image.new("RGB", (32, 32))
            control.putdata([(x * 8, y * 8, (x + y) * 4) for y in range(32) for x in range(32)])
            calibration = root / "control"
            calibration.mkdir()
            tested, device = _run(control, calibration, cancel, progress)
            if max(high for low, high in tested.getextrema()) < 64 or all(
                high - low < 16 for low, high in tested.getextrema()
            ):
                raise VulkanUnavailable("Vulkan control image was black/corrupt; GPU path unusable")
            _DEVICE = device
            if len(_CALIBRATED) >= 8:
                _CALIBRATED.clear()
            _CALIBRATED.add((artifact, device))
        current = root / "image"
        current.mkdir()
        result, device = _run(image, current, cancel, progress)
        if device != _DEVICE:
            raise VulkanUnavailable("Vulkan device changed during processing; refresh again")
    if identity()[:3] != artifact:
        raise VulkanUnavailable("Vulkan artifacts changed during processing")
    result.putalpha(
        image.convert("RGBA").getchannel("A").resize(result.size, Image.Resampling.LANCZOS)
    )
    check_cancel(cancel)
    progress(100, "AI upscale complete · Vulkan · " + device)
    return result
