"""Network-independent model transport, selection and shared lifecycle regressions."""

import hashlib
import io
import os
import sys
from dataclasses import replace
from threading import Event

import pytest

if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PIL")
from PIL import Image

import isc.services.background as background
from isc.services.background import BackgroundRemover, BackgroundUnavailable, verified_model
from isc.services.background_models import MODELS
from isc.services.web_import import Cancelled


@pytest.fixture
def model_files(tmp_path, monkeypatch):
    paths = {}
    for key, model in MODELS.items():
        payload = key.encode()
        path = tmp_path / model.filename
        path.write_bytes(payload)
        monkeypatch.setitem(
            MODELS,
            key,
            replace(
                model,
                size=len(payload),
                algorithm="sha256",
                checksum=hashlib.sha256(payload).hexdigest(),
            ),
        )
        paths[key] = path
    monkeypatch.setattr(background, "model_path", lambda model_id: paths[model_id])
    return paths


def test_missing_backend_explains_optional_setup(monkeypatch):
    monkeypatch.setitem(sys.modules, "onnxruntime", None)
    with pytest.raises(BackgroundUnavailable, match="InSPyReNet.*background-removal extra"):
        BackgroundRemover().remove(Image.new("RGBA", (20, 20)))


def test_missing_and_corrupt_model_are_actionable(tmp_path):
    with pytest.raises(BackgroundUnavailable, match="Prepare model"):
        verified_model(tmp_path / "absent.onnx")
    path = tmp_path / "wrong.onnx"
    path.write_bytes(b"wrong")
    with pytest.raises(BackgroundUnavailable, match="checksum"):
        verified_model(path)


def test_session_switch_replacement_cache_alpha_and_cancellation(model_files, monkeypatch):
    calls = []
    monkeypatch.setattr(background, "dependencies", lambda key: None)
    monkeypatch.setattr(
        background,
        "create_session",
        lambda model, path: calls.append(("session", model.id)) or object(),
    )

    def mask(model, session, image, cancel=None):
        calls.append(("infer", model.id))
        return Image.new("L", image.size, 128)

    monkeypatch.setattr(background, "infer_mask", mask)
    backend = BackgroundRemover(budget=300)
    image = Image.new("RGBA", (20, 20), (200, 10, 30, 128))
    first = backend.remove(image)
    second = backend.remove(image)
    assert first.tobytes() == second.tobytes()
    assert first.getpixel((1, 1)) == (200, 10, 30, 64)
    assert calls == [("session", "inspyrenet-base"), ("infer", "inspyrenet-base")]
    backend.remove(image, model_id="u2netp")
    old_session = backend.session
    backend.remove(image, model_id="inspyrenet-base")  # Cached, but releases other session.
    assert backend.session is None and old_session is not backend.session
    for n in range(12):
        backend.remove(Image.new("RGBA", (20, 20), (n, 0, 0, 255)))
    assert len(backend.cache) <= 8 and sum(map(len, backend.cache.values())) <= 300
    # Replace even identical bytes: changed identity releases session and cache.
    old_session = backend.session
    path = model_files["inspyrenet-base"]
    replacement = path.with_suffix(".tmp")
    replacement.write_bytes(path.read_bytes())
    replacement.replace(path)
    backend.remove(image)
    assert backend.session is not old_session
    cancel = Event()

    def cancelled_inference(*args):
        cancel.set()
        return Image.new("L", image.size, 128)

    monkeypatch.setattr(background, "infer_mask", cancelled_inference)
    before = len(backend.cache)
    with pytest.raises(Cancelled):
        backend.remove(Image.new("RGBA", (31, 31), "green"), cancel)
    assert len(backend.cache) == before


@pytest.mark.parametrize("model_id", MODELS)
def test_model_download_explicit_atomic_cancellable_checked(model_files, monkeypatch, model_id):
    target = model_files[model_id]
    payload = target.read_bytes()

    class Response(io.BytesIO):
        headers = {"Content-Length": str(len(payload))}

    calls = []
    monkeypatch.setattr(
        background, "urlopen", lambda *a, **k: calls.append(a[0]) or Response(payload)
    )
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        background.download_model(cancel, model_id=model_id)
    assert not calls
    cancel.clear()
    background.download_model(model_id=model_id)
    assert calls == [MODELS[model_id].url] and target.read_bytes() == payload

    def stop(value, message):
        cancel.set()

    with pytest.raises(Cancelled):
        background.download_model(cancel, stop, model_id=model_id)
    assert target.read_bytes() == payload and not list(target.parent.glob(f".{model_id}-*"))
    cancel.clear()
    monkeypatch.setitem(MODELS, model_id, replace(MODELS[model_id], checksum="bad"))
    with pytest.raises(BackgroundUnavailable, match="checksum"):
        background.download_model(model_id=model_id)
    assert target.read_bytes() == payload


def test_verified_integrity_is_reused_and_rechecked_after_change(model_files, monkeypatch):
    path = model_files["inspyrenet-base"]
    verified_model(path)
    monkeypatch.setattr(
        background.hashlib, "new", lambda *a: pytest.fail("rehashed unchanged model")
    )
    verified_model(path)
    path.write_bytes(b"bad")
    with pytest.raises(BackgroundUnavailable, match="checksum"):
        verified_model(path)


def test_cancel_while_waiting_does_not_infer(model_files, monkeypatch):
    monkeypatch.setattr(background, "dependencies", lambda key: None)
    backend = BackgroundRemover()
    backend.lock.acquire()
    cancel = Event()
    from threading import Timer

    timer = Timer(0.02, cancel.set)
    timer.start()
    try:
        with pytest.raises(Cancelled):
            backend.remove(Image.new("RGBA", (2, 2)), cancel)
    finally:
        backend.lock.release()
        timer.join()


@pytest.mark.parametrize("model_id", MODELS)
@pytest.mark.skipif(
    os.environ.get("ISC_TEST_REAL_MODEL") != "1",
    reason="Explicit opt-in real model test; no downloads",
)
def test_real_local_inference_already_prepared_model(model_id):
    from PIL import ImageDraw

    image = Image.new("RGBA", (192, 192), "white")
    ImageDraw.Draw(image).ellipse((45, 25, 150, 175), fill="#144ab0")
    result = BackgroundRemover().remove(image, model_id=model_id)
    assert result.size == image.size and result.mode == "RGBA"
    low, high = result.getchannel("A").getextrema()
    assert low < high and low < 200


def test_failed_selected_session_never_falls_back_or_downloads(model_files, monkeypatch):
    monkeypatch.setattr(background, "dependencies", lambda model_id: None)
    models = []

    def fail(model, path):
        models.append(model.id)
        raise RuntimeError("controlled session failure")

    monkeypatch.setattr(background, "create_session", fail)
    monkeypatch.setattr(background, "urlopen", lambda *a, **k: pytest.fail("implicit download"))
    backend = BackgroundRemover()
    with pytest.raises(BackgroundUnavailable, match="InSPyReNet.*controlled session failure"):
        backend.remove(Image.new("RGBA", (7, 9)))
    assert models == ["inspyrenet-base"] and backend.session is None and not backend.cache
