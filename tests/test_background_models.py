"""Fixed-input InSPyReNet math, without model/network/runtime dependency."""

import os
from types import SimpleNamespace

import pytest

pytest.importorskip("numpy", reason="Optional background-removal numerical tests")
if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PIL")
import numpy as np
from PIL import Image

from isc.services.background_models import MODELS, infer_mask, preprocess, resize_align_corners


def test_rgb_normalization_nchw_float32_contiguous():
    image = Image.new("RGBA", (7, 11), (255, 0, 128, 12))
    tensor = preprocess(image)
    assert tensor.shape == (1, 3, 1024, 1024)
    assert tensor.dtype == np.float32 and tensor.flags.c_contiguous
    np.testing.assert_allclose(
        tensor[0, :, 3, 5],
        (np.array([1, 0, 128 / 255]) - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225],
        rtol=1e-6,
    )


def test_bilinear_align_corners_known_endpoints_and_degenerate_axes():
    mask = np.array([[0, 1], [1, 0]], dtype=np.float32)
    np.testing.assert_allclose(
        resize_align_corners(mask, (3, 3)), [[0, 0.5, 1], [0.5, 0.5, 0.5], [1, 0.5, 0]]
    )
    np.testing.assert_allclose(resize_align_corners(mask, (1, 3)), [[0], [0.5], [1]])
    np.testing.assert_allclose(resize_align_corners(mask, (3, 1)), [[0, 0.5, 1]])
    np.testing.assert_allclose(resize_align_corners(np.array([[0.25]]), (2, 3)), 0.25)


def test_output_is_probability_not_renormalized_or_sigmoided():
    output = np.full((1, 1, 1024, 1024), 0.25, dtype=np.float32)
    seen = []
    session = SimpleNamespace(
        run=lambda outputs, inputs: seen.append((outputs, inputs)) or [output]
    )
    mask = infer_mask(MODELS["inspyrenet-base"], session, Image.new("RGB", (13, 17)))
    assert mask.size == (13, 17) and mask.getextrema() == (63, 63)
    assert seen[0][0] == ["output"] and seen[0][1]["input"].shape == (1, 3, 1024, 1024)
    for bad in (np.zeros((1, 1, 3, 3)), output * np.nan, output + 2):
        session.run = lambda *a, value=bad: [value]
        with pytest.raises(ValueError, match="Invalid|outside"):
            infer_mask(MODELS["inspyrenet-base"], session, Image.new("RGB", (13, 17)))


def test_u2netp_local_session_never_invokes_implicit_download(monkeypatch, tmp_path):
    import sys
    from types import ModuleType

    import isc.services.background as background
    import isc.services.background_models as models

    path = tmp_path / "already-verified.onnx"
    calls = []
    for key in ("rembg", "rembg.sessions"):
        module = ModuleType(key)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, key, module)

    class Session:
        def __init__(self, name, options, providers):
            calls.append((name, providers, self.download_models()))

    monkeypatch.setitem(
        sys.modules, "rembg.sessions.u2netp", SimpleNamespace(U2netpSession=Session)
    )
    monkeypatch.setitem(
        sys.modules, "onnxruntime", SimpleNamespace(SessionOptions=lambda: SimpleNamespace())
    )
    result = models.create_session(MODELS["u2netp"], path)
    assert result and calls == [("u2netp", ["CPUExecutionProvider"], str(path))]
    # InSPyReNet's dependency path does not touch rembg internals.
    monkeypatch.setitem(sys.modules, "rembg.sessions.u2netp", None)
    assert models.dependencies("inspyrenet-base")
    assert background.descriptor("u2netp").id == "u2netp"


def test_session_graph_metadata_checked_without_requiring_static_output_annotations(monkeypatch):
    import sys

    import isc.services.background_models as models

    input = SimpleNamespace(name="input", type="tensor(float)", shape=["batch", 3, 1024, 1024])
    output = SimpleNamespace(name="output", type="tensor(float)", shape=["batch", "C", "H", "W"])
    session = SimpleNamespace(get_inputs=lambda: [input], get_outputs=lambda: [output])
    monkeypatch.setitem(
        sys.modules,
        "onnxruntime",
        SimpleNamespace(
            SessionOptions=lambda: SimpleNamespace(), InferenceSession=lambda *a, **k: session
        ),
    )
    assert models.create_session(MODELS["inspyrenet-base"], "checked.onnx") is session
    input.shape = ["batch", 3, 320, 320]
    with pytest.raises(ValueError, match="graph input/output"):
        models.create_session(MODELS["inspyrenet-base"], "bad.onnx")


def test_cancel_between_preprocessing_and_inference(monkeypatch):
    from threading import Event

    import isc.services.background_models as models
    from isc.services.web_import import Cancelled

    cancel = Event()

    def prepared(image):
        cancel.set()
        return np.zeros((1, 3, 1024, 1024), dtype=np.float32)

    monkeypatch.setattr(models, "preprocess", prepared)
    session = SimpleNamespace(run=lambda *a: pytest.fail("cancelled inference started"))
    with pytest.raises(Cancelled):
        infer_mask(MODELS["inspyrenet-base"], session, Image.new("RGB", (7, 9)), cancel)
    with pytest.raises(Cancelled):
        resize_align_corners(np.zeros((2, 2)), (10, 10), cancel)
