"""Optional backend failures and cache/order integration without fetching model bytes."""

import hashlib
import io
import os
import sys
from threading import Event
from types import ModuleType, SimpleNamespace

import pytest

if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PIL")
from PIL import Image

from isc.services.background import BackgroundRemover, BackgroundUnavailable, verified_model
from isc.services.web_import import Cancelled


def test_missing_backend_explains_optional_setup(monkeypatch):
    monkeypatch.setitem(sys.modules, "onnxruntime", None)
    with pytest.raises(BackgroundUnavailable, match="background-removal extra"):
        BackgroundRemover().remove(Image.new("RGBA", (20, 20)))


def test_missing_and_corrupt_model_are_actionable(tmp_path):
    with pytest.raises(BackgroundUnavailable, match="Prepare model"):
        verified_model(tmp_path / "absent.onnx")
    path = tmp_path / "wrong.onnx"
    path.write_bytes(b"wrong")
    with pytest.raises(BackgroundUnavailable, match="checksum"):
        verified_model(path)


def test_session_and_bounded_result_cache_reuse_preserve_existing_alpha(tmp_path, monkeypatch):
    import isc.services.background as background

    calls = []
    path = tmp_path / "model"
    path.write_bytes(b"controlled model fixture")
    monkeypatch.setattr(background, "verified_model", lambda p: path)
    for package in ("rembg", "rembg.sessions"):
        module = ModuleType(package)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, package, module)

    class Session:
        def __init__(self, *args, **kwargs):
            calls.append("session")

        def predict(self, image):
            calls.append("infer")
            return [Image.new("L", image.size, 128)]

    monkeypatch.setitem(
        sys.modules, "onnxruntime", SimpleNamespace(SessionOptions=lambda: SimpleNamespace())
    )
    monkeypatch.setitem(
        sys.modules, "rembg.sessions.u2netp", SimpleNamespace(U2netpSession=Session)
    )
    backend = BackgroundRemover(budget=300)
    image = Image.new("RGBA", (20, 20), (200, 0, 0, 128))
    first = backend.remove(image)
    second = backend.remove(image)
    assert first.tobytes() == second.tobytes() and first.getpixel((1, 1))[3] == 64
    assert calls == ["session", "infer"]
    for n in range(12):
        backend.remove(Image.new("RGBA", (20, 20), (n, 0, 0, 255)))
    assert calls.count("session") == 1
    assert len(backend.cache) <= 8 and sum(map(len, backend.cache.values())) <= 300
    cancel = Event()

    def cancelled_inference(image):
        cancel.set()
        return [Image.new("L", image.size, 128)]

    backend.session = SimpleNamespace(predict=cancelled_inference)
    with pytest.raises(Cancelled):
        backend.remove(Image.new("RGBA", (31, 31), "green"), cancel)


def test_model_download_is_explicit_atomic_cancellable_and_checked(tmp_path, monkeypatch):
    import isc.services.background as background

    target = tmp_path / "models/model.onnx"
    monkeypatch.setattr(background, "model_path", lambda: target)
    payload = b"controlled non-model bytes for transport test"
    monkeypatch.setattr(background, "MODEL_MD5", hashlib.md5(payload).hexdigest())

    class Response(io.BytesIO):
        headers = {"Content-Length": str(len(payload))}

    calls = []

    def fetch(*args, **kwargs):
        calls.append(args[0])
        return Response(payload)

    monkeypatch.setattr(background, "urlopen", fetch)
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        background.download_model(cancel)
    assert not calls and not target.exists()
    background.download_model()
    assert target.read_bytes() == payload
    cancel.clear()

    def stop(value, message):
        cancel.set()

    with pytest.raises(Cancelled):
        background.download_model(cancel, stop)
    assert target.read_bytes() == payload and not list(target.parent.glob(".u2netp-*"))
    monkeypatch.setattr(background, "MODEL_MD5", "bad")
    with pytest.raises(BackgroundUnavailable):
        background.download_model()
    assert target.read_bytes() == payload


@pytest.mark.skipif(
    os.environ.get("ISC_TEST_REAL_MODEL") != "1",
    reason="Explicit opt-in real model test; no downloads",
)
def test_real_local_inference_already_prepared_model():
    from PIL import ImageDraw

    image = Image.new("RGBA", (192, 192), "white")
    ImageDraw.Draw(image).ellipse((45, 25, 150, 175), fill="#144ab0")
    result = BackgroundRemover().remove(image)
    assert result.size == image.size and result.mode == "RGBA"
    low, high = result.getchannel("A").getextrema()
    assert low < high and low < 200
