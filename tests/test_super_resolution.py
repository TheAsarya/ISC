"""Deterministic CPU adapter/processing tests; no weights, torch or network required."""

import hashlib
import io
import os
import sys
from dataclasses import replace
from pathlib import Path
from threading import Event

import pytest

if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PIL")
    pytest.importorskip("numpy")
import numpy as np
from PIL import Image

from isc.core.models import CropRect, PathReference, ProcessingPreferences, SlotProcessing
from isc.core.operations import add_set, create_project, register_template
from isc.core.processing import Recipe, effective_recipe, processing_geometry, set_slot_processing
from isc.services import super_resolution as sr
from isc.services.contracts import load_document
from isc.services.persistence import load_project, save_project
from isc.services.processing import OutputPreviewCache, render_uncached
from isc.services.projects import parse_template, project_data
from isc.services.web_import import Cancelled


@pytest.fixture
def model_file(tmp_path, monkeypatch):
    payload = b"deterministic test graph"
    model = replace(
        sr.descriptor(), size=len(payload), checksum=hashlib.sha256(payload).hexdigest()
    )
    monkeypatch.setitem(sr.MODELS, model.id, model)
    path = tmp_path / "app" / model.filename
    path.parent.mkdir()
    path.write_bytes(payload)
    monkeypatch.setattr(sr, "model_path", lambda model_id=model.id: path)
    monkeypatch.setattr(sr, "available_memory", lambda: None)
    return path


class NearestGraph:
    """Known RGB 4× graph; records normalized padded tensors, with no neural dependency."""

    def __init__(self):
        self.inputs = []

    def run(self, names, inputs):
        assert names == ["output"] and list(inputs) == ["input"]
        values = inputs["input"]
        assert values.dtype == np.float32 and values.flags.c_contiguous
        assert values.min() >= 0 and values.max() <= 1
        self.inputs.append(values.copy())
        return [np.repeat(np.repeat(values, 4, axis=2), 4, axis=3)]


@pytest.mark.parametrize("size", [(1, 1), (2, 5), (17, 13), (67, 45)])
def test_tile_edges_channels_padding_alpha(size, monkeypatch):
    monkeypatch.setattr(sr, "available_memory", lambda: None)
    image = Image.fromarray(
        np.random.default_rng(42).integers(0, 256, (*size[::-1], 4), dtype=np.uint8)
    )
    graph = NearestGraph()
    tiled = sr.infer_tiled(image, graph, sr.descriptor(), tile=16, context=3)
    whole = sr.infer_tiled(image, NearestGraph(), sr.descriptor())
    expected = image.convert("RGB").resize((size[0] * 4, size[1] * 4), Image.Resampling.NEAREST)
    assert tiled.convert("RGB").tobytes() == expected.tobytes() == whole.convert("RGB").tobytes()
    assert (
        tiled.getchannel("A").tobytes()
        == image.getchannel("A").resize(tiled.size, Image.Resampling.LANCZOS).tobytes()
    )
    first = graph.inputs[0]
    np.testing.assert_array_equal(np.rint(first[0, :, 0, 0] * 255), np.asarray(image)[0, 0, :3])
    assert first.shape[2:] == (min(size[1], 16) + 3, min(size[0], 16) + 3)


def test_tile_cancellation_and_invalid_outputs(monkeypatch):
    monkeypatch.setattr(sr, "available_memory", lambda: None)
    cancel = Event()
    graph = NearestGraph()

    def progress(value, message):
        if "tile 2/" in message:
            cancel.set()

    # Cancellation may arrive during a kernel; it is honored before the next tile.
    with pytest.raises(Cancelled):
        sr.infer_tiled(
            Image.new("RGBA", (40, 35)),
            graph,
            sr.descriptor(),
            tile=16,
            cancel=cancel,
            progress=progress,
        )
    assert len(graph.inputs) <= 2

    class WrongGraph:
        def run(self, *args):
            return [np.zeros((1, 3, 1, 1), dtype=np.float32)]

    with pytest.raises(sr.UpscaleUnavailable, match="tile output"):
        sr.infer_tiled(Image.new("RGBA", (3, 3)), WrongGraph(), sr.descriptor())


def test_resource_limits_before_allocations(monkeypatch):
    monkeypatch.setattr(sr, "available_memory", lambda: 1024)
    with pytest.raises(sr.UpscaleUnavailable, match="headroom"):
        sr.resource_estimate(10, 10)
    monkeypatch.setattr(sr, "available_memory", lambda: None)
    with pytest.raises(sr.UpscaleUnavailable, match="40,000,000"):
        sr.resource_estimate(2000, 2000)


def test_long_narrow_image_uses_bounded_tiles_without_input_side_cap(monkeypatch):
    monkeypatch.setattr(sr, "available_memory", lambda: None)
    graph = NearestGraph()
    result = sr.infer_tiled(Image.new("RGBA", (5000, 2), (30, 70, 90, 123)), graph, sr.descriptor())
    assert result.size == (20000, 8) and result.getchannel("A").getextrema() == (123, 123)
    assert len(graph.inputs) > 1
    assert all(max(tensor.shape[2:]) <= 192 for tensor in graph.inputs)


def test_verified_atomic_local_install_idempotence_and_failure(model_file, tmp_path, monkeypatch):
    payload = model_file.read_bytes()
    good = tmp_path / "valid.onnx"
    good.write_bytes(payload)
    bad = tmp_path / "bad.onnx"
    bad.write_bytes(b"not a model")
    monkeypatch.setattr(sr, "urlopen", lambda *a, **k: pytest.fail("unexpected download"))
    assert sr.prepare_model(bad) == str(model_file)  # Existing verified model wins.
    model_file.unlink()
    assert sr.prepare_model(good) == str(model_file)
    original_identity = sr.fingerprint(model_file)
    for source in (bad, tmp_path / "missing.onnx"):
        with pytest.raises(sr.UpscaleUnavailable):
            sr.prepare_model(source, force=True)
        assert (
            model_file.read_bytes() == payload and sr.fingerprint(model_file) == original_identity
        )
    cancel = Event()

    def cancel_progress(*args):
        cancel.set()

    with pytest.raises(Cancelled):
        sr.prepare_model(good, force=True, cancel=cancel, progress=cancel_progress)
    assert model_file.read_bytes() == payload
    assert list(model_file.parent.iterdir()) == [model_file]
    model_file.unlink()
    monkeypatch.setitem(sr.MODELS, sr.descriptor().id, replace(sr.descriptor(), url=None))
    with pytest.raises(sr.UpscaleUnavailable, match="Hosted ONNX"):
        sr.prepare_model()


def test_streamed_download_integrity_preserves_installed_file(model_file, monkeypatch):
    payload = model_file.read_bytes()
    model = sr.descriptor()
    requested = []

    def download(url, timeout):
        requested.append(url)
        assert url == model.url and timeout == 10
        return io.BytesIO(payload)

    monkeypatch.setattr(sr, "urlopen", download)
    assert sr.prepare_model(force=True) == str(model_file)
    assert requested == [model.url]
    assert sr.prepare_model() == str(model_file) and requested == [model.url]
    monkeypatch.setattr(sr, "urlopen", lambda *a, **k: io.BytesIO(b"x" * (len(payload) + 1)))
    with pytest.raises(sr.UpscaleUnavailable, match="size"):
        sr.prepare_model(force=True)
    assert model_file.read_bytes() == payload and len(list(model_file.parent.iterdir())) == 1


@pytest.mark.parametrize("batch", [1, "batch", 2])
def test_cpu_graph_contract_supports_dynamic_batch_one_execution(monkeypatch, batch):
    from types import SimpleNamespace

    def tensor(name):
        return SimpleNamespace(name=name, type="tensor(float)", shape=[batch, 3, "height", "width"])

    session = SimpleNamespace(
        get_inputs=lambda: [tensor("input")], get_outputs=lambda: [tensor("output")]
    )
    monkeypatch.setitem(
        sys.modules,
        "onnxruntime",
        SimpleNamespace(SessionOptions=SimpleNamespace, InferenceSession=lambda *a, **k: session),
    )
    if batch == 2:
        with pytest.raises(sr.UpscaleUnavailable, match="tensor contract"):
            sr.create_session(sr.descriptor(), "pinned.onnx")
    else:
        assert sr.create_session(sr.descriptor(), "pinned.onnx") is session


def test_cache_sessions_artifact_and_input_changes(model_file, monkeypatch):
    monkeypatch.setitem(sys.modules, "onnxruntime", object())
    sessions = []

    def create(*args):
        graph = NearestGraph()
        sessions.append(graph)
        return graph

    monkeypatch.setattr(sr, "create_session", create)
    resolver = sr.SuperResolver(budget=400)
    image = Image.new("RGBA", (4, 3), (10, 80, 130, 77))
    first = resolver.upscale(image)
    assert resolver.upscale(image).tobytes() == first.tobytes()
    assert len(sessions) == 1 and len(sessions[0].inputs) == 1
    resolver.upscale(Image.new("RGBA", (4, 3), (10, 80, 130, 78)))
    assert len(sessions[0].inputs) == 2  # Alpha is part of the key.
    replacement = model_file.with_suffix(".tmp")
    replacement.write_bytes(model_file.read_bytes())
    replacement.replace(model_file)
    resolver.upscale(image)
    assert len(sessions) == 2
    for n in range(10):
        resolver.upscale(Image.new("RGBA", (4, 3), (n, 0, 0, 255)))
    assert len(resolver.cache) <= 4 and sum(map(len, resolver.cache.values())) <= 400
    model_file.unlink()
    with pytest.raises(sr.UpscaleUnavailable, match="not available"):
        resolver.upscale(image)
    assert resolver.session is None


def test_missing_dependencies_no_cached_substitute(model_file, monkeypatch):
    monkeypatch.setitem(sys.modules, "onnxruntime", None)
    with pytest.raises(sr.UpscaleUnavailable, match="super-resolution extra"):
        sr.SuperResolver().upscale(Image.new("RGBA", (3, 3)))


@pytest.fixture
def project():
    project = create_project("sr-test", "SR test", PathReference("project", "output"))
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    return project


def test_optional_inheritance_slot_disable_round_trip(project, tmp_path):
    instance = project.sets[0]
    image_type = project.templates[0].template.image_types[0]
    assert not effective_recipe(project, instance, image_type, 1).ai_upscale
    project.output = replace(
        project.output, processing=ProcessingPreferences(active=True, ai_upscale=True)
    )
    assert effective_recipe(project, instance, image_type, 1).ai_upscale
    instance.overrides["processing"] = {"active": True, "ai_upscale": False}
    assert not effective_recipe(project, instance, image_type, 1).ai_upscale
    instance.overrides["image_types"] = {
        image_type.id: {
            "processing": {"active": True, "ai_upscale": True, "upscale_model": "realesrgan-x4plus"}
        }
    }
    assert effective_recipe(project, instance, image_type, 1).ai_upscale
    set_slot_processing(instance, SlotProcessing(image_type.id, 1, ai_upscale=False))
    assert not effective_recipe(project, instance, image_type, 1).ai_upscale
    path = tmp_path / "project.json"
    save_project(project, path)
    restored = load_project(path).project
    assert project_data(restored) == project_data(project)


def test_pipeline_orientation_fourfold_then_removal_crop_and_resize(tmp_path, monkeypatch):
    from isc.services import processing

    path = tmp_path / "oriented.png"
    image = Image.new("RGBA", (9, 5), (255, 0, 0, 128))
    exif = Image.Exif()
    exif[274] = 6
    image.save(path, exif=exif)
    original = path.read_bytes()
    calls = []

    class Upscale:
        def upscale(self, image, *a, **k):
            calls.append(("upscale", image.size))
            return image.resize((image.width * 4, image.height * 4))

    class Remove:
        def remove(self, image, *a, **k):
            calls.append(("remove", image.size))
            return image

    monkeypatch.setattr(processing, "UPSCALER", Upscale())
    monkeypatch.setattr(processing, "REMOVER", Remove())
    recipe = Recipe(ai_upscale=True, remove_background=True)
    result = render_uncached(path, recipe)
    assert (result.width, result.height) == (20, 36)
    assert calls == [("upscale", (5, 9)), ("remove", (20, 36))]
    crop = replace(recipe, crop=CropRect(0, 0, 0.5, 1))
    result = render_uncached(path, crop)
    assert (result.width, result.height) == processing_geometry(5, 9, crop).output_size == (8, 36)
    result = render_uncached(path, replace(crop, resize="fit", width=5, height=18))
    assert (result.width, result.height) == (4, 18)
    assert path.read_bytes() == original


def test_upstream_reuse_across_final_edits_and_preview_keys(model_file, tmp_path, monkeypatch):
    from isc.services import background, processing

    monkeypatch.setitem(sys.modules, "onnxruntime", object())
    graph = NearestGraph()
    monkeypatch.setattr(sr, "create_session", lambda *a: graph)
    resolver = sr.SuperResolver()
    monkeypatch.setattr(processing, "UPSCALER", resolver)
    # Real mask cache with deterministic inference, including distinct working dimensions.
    monkeypatch.setattr(background, "dependencies", lambda *a: None)
    monkeypatch.setattr(background, "verified_model", lambda *a: ("mask",))
    monkeypatch.setattr(background, "fingerprint", lambda *a: ("mask",))
    monkeypatch.setattr(background, "create_session", lambda *a: object())
    masks = []

    def mask(model, session, image, cancel=None):
        masks.append(image.size)
        return Image.new("L", image.size, 128)

    monkeypatch.setattr(background, "infer_mask", mask)
    remover = background.BackgroundRemover()
    source = tmp_path / "source.png"
    Image.new("RGBA", (13, 17), (100, 20, 30, 200)).save(source)
    recipe = Recipe(ai_upscale=True, remove_background=True)
    render_uncached(source, recipe, remover=remover)
    for edited in (
        replace(recipe, crop=CropRect(0, 0, 0.5, 1)),
        replace(recipe, format="jpeg"),
        replace(recipe, resize="fit", width=7, height=7),
    ):
        render_uncached(source, edited, remover=remover)
    assert len(graph.inputs) == 1 and masks == [(52, 68)]
    render_uncached(source, replace(recipe, ai_upscale=False), remover=remover)
    assert masks == [(52, 68), (13, 17)]
    before = replace(recipe, crop_order="before", crop=CropRect(0, 0, 0.5, 1))
    render_uncached(source, before, remover=remover)
    assert len(graph.inputs) == 2 and masks[-1] == (24, 68)
    render_uncached(source, replace(before, format="jpeg"), remover=remover)
    assert len(graph.inputs) == 2 and len(masks) == 3
    render_uncached(source, replace(before, crop=CropRect(0, 0, 0.75, 1)), remover=remover)
    assert len(graph.inputs) == 3 and masks[-1] == (40, 68)
    render_uncached(source, replace(recipe, crop_order="before"), remover=remover)
    assert len(graph.inputs) == 3 and len(masks) == 4  # No crop: unchanged upstream pixels.
    cache = OutputPreviewCache()
    cpu = sr.ExecutionOptions("cpu")
    first = cache.key(source, recipe, cpu)
    model = sr.descriptor()
    monkeypatch.setitem(sr.MODELS, model.id, replace(model, revision="replacement-artifact"))
    assert first != cache.key(source, recipe, cpu)  # Previous processed previews cannot match.
    model_file.unlink()
    assert cache.key(source, recipe, cpu) is None and first is not None


@pytest.mark.skipif(
    os.environ.get("ISC_TEST_REAL_SR") != "1", reason="Opt-in prepared real SR model; no downloads"
)
def test_real_prepared_model():
    result = sr.SuperResolver().upscale(Image.new("RGBA", (17, 19), (80, 130, 20, 77)))
    assert result.size == (68, 76) and result.getchannel("A").getextrema() == (77, 77)


def test_shared_calls_reuse_session_and_completed_work_independent_cancellation(
    model_file, monkeypatch
):
    from concurrent.futures import ThreadPoolExecutor

    entered, release = Event(), Event()
    monkeypatch.setitem(sys.modules, "onnxruntime", object())
    graph = NearestGraph()
    monkeypatch.setattr(sr, "create_session", lambda *a: graph)
    real_infer = sr.infer_tiled
    calls = []

    def blocking(*args, **kwargs):
        calls.append(True)
        entered.set()
        assert release.wait(5)
        return real_infer(*args, **kwargs)

    monkeypatch.setattr(sr, "infer_tiled", blocking)
    resolver = sr.SuperResolver()
    image = Image.new("RGBA", (7, 9), (50, 90, 150, 128))
    cancelled = Event()
    with ThreadPoolExecutor(3) as pool:
        first = pool.submit(resolver.upscale, image)
        try:
            assert entered.wait(5)
            second = pool.submit(resolver.upscale, image)
            abandoned = pool.submit(resolver.upscale, image, cancelled)
            cancelled.set()
            with pytest.raises(Cancelled):
                abandoned.result(timeout=3)
        finally:
            release.set()
        assert first.result(timeout=5).tobytes() == second.result(timeout=5).tobytes()
    assert len(calls) == 1 and len(graph.inputs) == 1
    model = sr.descriptor()
    monkeypatch.setitem(sr.MODELS, model.id, replace(model, revision=model.revision + "-changed"))
    resolver.upscale(image)
    assert len(calls) == 2
