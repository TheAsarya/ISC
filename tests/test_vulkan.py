"""Deterministic official-subprocess and backend policy tests; no GPU or downloads."""

import hashlib
import io
import subprocess
import zipfile
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

pytest.importorskip("PIL")
from PIL import Image

from isc.services import super_resolution as sr
from isc.services import vulkan
from isc.services.web_import import Cancelled


@pytest.fixture
def installed(tmp_path, monkeypatch):
    root = tmp_path / "installed"
    descriptors, sources = [], []
    for index, files in enumerate(
        (
            ("realesrgan-ncnn-vulkan.exe", "LICENSE"),
            ("models/realesrgan-x4plus.param", "models/realesrgan-x4plus.bin"),
        )
    ):
        archive = tmp_path / f"{index}.zip"
        selected = []
        with zipfile.ZipFile(archive, "w") as z:
            for name in files:
                payload = (name + " test artifact").encode()
                z.writestr("release/" + name, payload)
                selected.append((name, name, len(payload), hashlib.sha256(payload).hexdigest()))
        payload = archive.read_bytes()
        descriptors.append(
            vulkan.Archive(
                "https://test.invalid/model.zip",
                len(payload),
                hashlib.sha256(payload).hexdigest(),
                tuple(selected),
            )
        )
        sources.append(archive)
    monkeypatch.setattr(vulkan, "ARCHIVES", tuple(descriptors))
    monkeypatch.setattr(vulkan, "installation", lambda: root)
    monkeypatch.setattr(vulkan, "SUPPORTED", True)
    monkeypatch.setattr(vulkan, "_VERIFY", {})
    monkeypatch.setattr(vulkan, "_CALIBRATED", set())
    monkeypatch.setattr(vulkan, "_DEVICE", "unverified GPU 0")
    monkeypatch.setattr(sr, "_FAILURES", {})
    monkeypatch.setattr(vulkan, "resource_check", lambda *a: None)
    monkeypatch.setattr(vulkan, "urlopen", lambda *a, **k: pytest.fail("implicit download"))
    vulkan.prepare(sources=sources)
    return root, sources


def test_preparation_verified_idempotent_atomic_and_cancelled(installed, monkeypatch):
    root, sources = installed
    original = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert vulkan.prepare() == str(root)
    (root / "LICENSE").write_bytes(b"corrupt")
    previous = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    sources[0].write_bytes(b"not the pinned archive")
    with pytest.raises(vulkan.VulkanUnavailable):
        vulkan.prepare(sources=sources)
    assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == previous
    assert set(root.parent.glob(".isc-vulkan-prepare-*")) == set()
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        vulkan.prepare(cancel=cancel, sources=sources)
    # Working executable/models remain untouched even after failed repair.
    assert (root / "realesrgan-ncnn-vulkan.exe").read_bytes() == original[
        Path("realesrgan-ncnn-vulkan.exe")
    ]


@pytest.mark.parametrize("member", ["../escape", "/absolute", "C:/escape", "a/../../escape"])
def test_archive_paths_rejected_before_extraction(tmp_path, member):
    archive = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(member, b"unsafe")
    payload = archive.read_bytes()
    descriptor = vulkan.Archive("unused", len(payload), hashlib.sha256(payload).hexdigest(), ())
    with pytest.raises(vulkan.VulkanUnavailable, match="Unsafe archive"):
        vulkan.extract_selected(archive, descriptor, tmp_path / "target")
    assert not (tmp_path / "target").exists()


class FakeProcess:
    def __init__(self, args, *, cwd, scenario="ready", **kwargs):
        self.args, self.directory = args, Path(cwd)
        self.terminated = self.killed = False
        self.running = scenario == "running"
        self.returncode = None if self.running else 23 if scenario == "crash" else 0
        assert kwargs["shell"] is False and kwargs["stdin"] == subprocess.DEVNULL
        assert args[args.index("-n") + 1] == "realesrgan-x4plus"
        assert args[args.index("-s") + 1] == "4"
        assert args[args.index("-t") + 1] == "64"
        assert args[args.index("-j") + 1] == "1:1:1"
        assert args[args.index("-f") + 1] == "png"
        self.stdout = io.BytesIO(b"[0 Test GPU] fp16-storage=1\n25.0%\n")
        if scenario not in {"missing", "running"}:
            with Image.open(self.directory / "input.png") as source:
                assert not source.info
                result = source.resize((source.width * 4, source.height * 4))
            if scenario == "black":
                result = Image.new("RGB", result.size)
            elif scenario == "dimensions":
                result = Image.new("RGB", (1, 1))
            if scenario == "corrupt":
                (self.directory / "output.png").write_bytes(b"invalid")
            else:
                result.save(self.directory / "output.png", "PNG")

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        if self.running:
            raise subprocess.TimeoutExpired(self.args, timeout)
        return self.returncode

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True
        self.running, self.returncode = False, -9


def test_subprocess_contract_alpha_and_real_dark_images(installed, monkeypatch):
    calls = []

    def create(*a, **kw):
        process = FakeProcess(*a, **kw)
        calls.append(process)
        return process

    monkeypatch.setattr(vulkan.subprocess, "Popen", create)
    source = Image.new("RGBA", (7, 9), (0, 0, 0, 71))
    source.info["icc_profile"] = b"controlled profile metadata"
    before = source.tobytes()
    result = vulkan.upscale(source)
    assert result.size == (28, 36) and result.getchannel("A").getextrema() == (71, 71)
    assert result.convert("RGB").getextrema() == ((0, 0),) * 3
    assert len(calls) == 2  # Known bright control followed by legitimately black input.
    assert len({p.directory for p in calls}) == 2
    assert all(not p.directory.exists() for p in calls) and source.tobytes() == before
    vulkan.upscale(source)
    assert len(calls) == 3  # Calibration reused for unchanged artifacts/device.


@pytest.mark.parametrize("scenario", ["crash", "missing", "dimensions", "corrupt", "black"])
def test_subprocess_failures_never_become_success(installed, monkeypatch, scenario):
    calls = []

    def create(*a, **kw):
        process = FakeProcess(*a, scenario=scenario, **kw)
        calls.append(process)
        return process

    monkeypatch.setattr(vulkan.subprocess, "Popen", create)
    with pytest.raises(vulkan.VulkanUnavailable):
        vulkan.upscale(Image.new("RGBA", (9, 7), "white"))
    assert all(not p.directory.exists() for p in calls)


def test_cancel_terminates_kills_reaps_and_cleans(installed, monkeypatch):
    cancel, calls = Event(), []

    def create(*a, **kw):
        process = FakeProcess(*a, scenario="running", **kw)
        calls.append(process)
        cancel.set()
        return process

    monkeypatch.setattr(vulkan.subprocess, "Popen", create)
    with pytest.raises(Cancelled):
        vulkan.upscale(Image.new("RGBA", (9, 7)), cancel)
    assert calls[0].terminated and calls[0].killed and calls[0].poll() is not None
    assert not calls[0].directory.exists() and calls[0].stdout.closed


@pytest.fixture
def resolver(monkeypatch, installed):
    cpu_calls, gpu_calls = [], []
    backend = sr.AcceleratedResolver()

    def cpu(image, *a, **kw):
        cpu_calls.append(True)
        return image.resize((image.width * 4, image.height * 4))

    def gpu(image, *a, **kw):
        gpu_calls.append(True)
        return image.resize((image.width * 4, image.height * 4))

    backend.cpu = SimpleNamespace(upscale=cpu)
    monkeypatch.setattr(vulkan, "upscale", gpu)
    return backend, cpu_calls, gpu_calls


def test_auto_cpu_vulkan_selection_and_backend_cache(resolver, monkeypatch):
    backend, cpus, gpus = resolver
    image = Image.new("RGBA", (5, 7), "red")
    messages = []
    first = backend.upscale(
        image, execution=sr.ExecutionOptions("auto"), progress=lambda n, m: messages.append(m)
    )
    assert first.info["isc_upscale_key"][0] == "vulkan" and gpus == [True] and not cpus
    backend.upscale(image, execution=sr.ExecutionOptions("vulkan"))
    assert len(gpus) == 1
    cpu = backend.upscale(image, execution=sr.ExecutionOptions("cpu"))
    assert cpu.info["isc_upscale_notice"] == "ONNX CPU selected" and cpus == [True]
    assert any("Vulkan" in message for message in messages)


def test_auto_failure_and_explicit_choice_do_not_change_preference(resolver, monkeypatch):
    backend, cpus, gpus = resolver

    def fail(*a, **kw):
        raise vulkan.VulkanUnavailable("no usable Vulkan device")

    monkeypatch.setattr(vulkan, "upscale", fail)
    source = Image.new("RGBA", (5, 7))
    auto = sr.ExecutionOptions("auto")
    result = backend.upscale(source, execution=auto)
    assert "no usable Vulkan device" in result.info["isc_upscale_notice"]
    assert auto.mode == "auto" and not auto.cpu_approved
    declined = sr.ExecutionOptions("vulkan", lambda reason, cancel: False)
    with pytest.raises(sr.UpscaleUnavailable, match="choose CPU"):
        backend.upscale(source, execution=declined)
    approved = sr.ExecutionOptions("vulkan", lambda reason, cancel: True)
    backend.upscale(source, execution=approved)
    assert approved.mode == "vulkan" and approved.cpu_approved and len(cpus) == 2


def test_no_cpu_retry_after_cancel(resolver, monkeypatch):
    backend, cpus, _ = resolver

    def cancelled(*a, **kw):
        raise Cancelled("cancelled")

    monkeypatch.setattr(vulkan, "upscale", cancelled)
    with pytest.raises(Cancelled):
        backend.upscale(
            Image.new("RGBA", (7, 9)),
            execution=sr.ExecutionOptions("vulkan", lambda *a: pytest.fail("fallback")),
        )
    assert not cpus


def test_device_header_survives_long_progress_output(installed, monkeypatch):
    def create(*a, **kw):
        process = FakeProcess(*a, **kw)
        process.stdout = io.BytesIO(b"[0 Test GPU] fp16-storage=1\n" + b"42.0%\n" * 25000)
        return process

    monkeypatch.setattr(vulkan.subprocess, "Popen", create)
    result = vulkan.upscale(Image.new("RGBA", (71, 79), "blue"))
    assert result.size == (284, 316) and "Test GPU" in vulkan.identity()[-1]
