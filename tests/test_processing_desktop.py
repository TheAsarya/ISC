"""Qt crop interaction, recipe persistence and stale processing-preview protection."""

import os
import time
from dataclasses import replace
from pathlib import Path
from threading import Event

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PySide6")
    pytest.importorskip("PIL")
from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from isc.core.models import CropRect, PathReference, SlotId
from isc.core.operations import add_set, create_project, register_template
from isc.core.processing import effective_recipe, largest_crop
from isc.desktop.crop import CropCanvas
from isc.desktop.processing_dialog import ProcessingDefaultsDialog, ProcessingDialog
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.persistence import load_project, save_project
from isc.services.projects import parse_template, project_data


@pytest.fixture(scope="session")
def application():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def optional_removal_is_mocked(monkeypatch):
    from types import SimpleNamespace

    import isc.services.processing as processing

    def unavailable(*args, **kwargs):
        raise ValueError("Controlled optional remover unavailable; disable removal")

    monkeypatch.setattr(processing, "REMOVER", SimpleNamespace(remove=unavailable))


def wait_until(predicate):
    deadline = time.monotonic() + 25
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


@pytest.fixture
def document(tmp_path):
    template = parse_template(
        load_document(Path(__file__).resolve().parents[1] / "examples/synthetic_pack.toml")
    )
    project = create_project("gui-processing", "GUI processing", PathReference("project", "output"))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    source = tmp_path / "original.png"
    Image.new("RGBA", (200, 100), (240, 0, 0, 128)).save(source)
    path = tmp_path / "project.json"
    assign_local_image(project, path, SlotId("one", "portrait", 1), source)
    return save_project(project, path), source


def test_crop_drag_resize_aspect_reset_and_preview_scale(application):
    canvas = CropCanvas()
    canvas.resize(420, 320)
    canvas.set_image(QImage(200, 100, QImage.Format.Format_RGBA8888), (200, 100))
    canvas.ratio = 1
    canvas.reset_crop()
    canvas.show()
    application.processEvents()
    try:
        assert canvas.crop == CropRect(0.25, 0, 0.5, 1)
        rect = canvas.crop_rect()
        start = rect.center().toPoint()
        QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(canvas, start + QPoint(40, 0))
        QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=start + QPoint(40, 0))
        assert canvas.crop.x > 0.25 and canvas.crop.x + canvas.crop.width <= 1
        rect = canvas.crop_rect()
        start = rect.bottomRight().toPoint()
        QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(canvas, start - QPoint(40, 40))
        QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=start - QPoint(40, 40))
        assert canvas.crop.width < 0.5
        assert canvas.crop.width * 200 / (canvas.crop.height * 100) == pytest.approx(1)
        previous = canvas.crop
        canvas.resize(620, 380)
        application.processEvents()
        assert canvas.crop == previous
        canvas.reset_crop()
        assert canvas.crop == largest_crop(200, 100, 1)
        canvas.ratio = None
        canvas.reset_crop()
        assert canvas.crop == CropRect(0, 0, 1, 1)
    finally:
        canvas.close()


def test_processing_controls_crop_persistence_and_template_inheritance(application, document):
    doc, source = document
    defaults = ProcessingDefaultsDialog(
        doc, "image type in set", set_id="one", image_type_id="portrait"
    )
    defaults.format.setCurrentText("png")
    defaults.resize_mode.setCurrentText("pad")
    defaults.width.setValue(72)
    defaults.height.setValue(72)
    doc.project = defaults.project
    defaults.reject()
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source)
    dialog.show()
    try:
        wait_until(lambda: dialog.progress.value() == 100)
        assert not dialog.recipe().remove_background
        assert not dialog.project.output.output_format.active
        dialog.canvas.crop = CropRect(0.25, 0, 0.5, 1)
        dialog.use_crop.setChecked(True)
        dialog.remove_background.setChecked(True)
        recipe = dialog.recipe()
        assert recipe.format == "png" and recipe.resize == "pad" and recipe.remove_background
        assert recipe.crop == CropRect(0.25, 0, 0.5, 1)
        saved = save_project(dialog.project, doc.path)
        assert project_data(load_project(saved.path).project) == project_data(dialog.project)
        dialog.remove_background.setChecked(False)
        defaults = ProcessingDefaultsDialog(
            saved, "image type in set", set_id="one", image_type_id="portrait"
        )
        defaults._inherit()
        assert defaults.recipe().format == "preserve"
        dialog.project = defaults.project
        dialog.instance = dialog.project.sets[0]
        defaults.reject()
        assert dialog.recipe().format == "preserve"
        assert dialog.recipe().crop is not None  # Scope inheritance does not erase per-slot crop.
    finally:
        dialog.reject()


def test_stale_preview_and_source_changes_never_replace_current_output(
    application, document, monkeypatch
):
    import isc.desktop.processing_dialog as desktop

    doc, source = document
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source)
    dialog.show()
    release = Event()
    started = Event()
    try:
        wait_until(lambda: dialog.progress.value() == 100)
        real = desktop.preview_output

        def delayed(*args, **kwargs):
            started.set()
            release.wait(10)
            return real(*args, **kwargs)

        monkeypatch.setattr(desktop, "preview_output", delayed)
        dialog.request_preview()
        wait_until(started.is_set)
        old_serial = dialog.serial
        dialog.remove_background.setChecked(True)
        assert dialog.serial > old_serial
        dialog.output_info.setText("new selection")
        release.set()
        wait_until(lambda: all(task.finished for task in dialog.tasks))
        application.processEvents()
        assert dialog.output_info.text() == "new selection"
        signature = desktop.source_signature(source)
        source.write_bytes(source.read_bytes() + b"changed")
        result = real(source, replace(dialog.recipe(), remove_background=False))
        dialog._finished(dialog.serial, False, result, None, signature)
        assert "Source changed" in dialog.status.text()
    finally:
        release.set()
        dialog.reject()


def test_missing_source_preserves_editable_processing_and_omitted_backend(application, document):
    doc, source = document
    source.unlink()
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source)
    dialog.show()
    try:
        wait_until(lambda: any(t.finished for t in dialog.tasks))
        application.processEvents()
        dialog.remove_background.setChecked(True)
        dialog._accept()
        saved = save_project(dialog.project, doc.path)
        restored = load_project(saved.path).project
        template = restored.templates[0].template.image_types[0]
        assert effective_recipe(restored, restored.sets[0], template, 1).remove_background
    finally:
        dialog.reject()


def test_open_target_folder_uses_existing_ancestor_without_creating_output(tmp_path, monkeypatch):
    from PySide6.QtGui import QDesktopServices

    from isc.desktop.folders import open_existing_folder

    opened = []
    monkeypatch.setattr(
        QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()) or True
    )
    requested = tmp_path / "not-created" / "set" / "output.png"
    assert open_existing_folder(requested)
    assert [Path(path) for path in opened] == [tmp_path] and not requested.parent.exists()


@pytest.mark.parametrize("stale", [False, True])
def test_main_window_applies_processing_only_to_same_project_assignment(
    application, document, monkeypatch, stale
):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QDialog

    from isc.core.models import SlotProcessing
    from isc.core.processing import set_slot_processing
    from isc.desktop.window import MainWindow

    doc, source = document
    window = MainWindow(
        settings=QSettings(str(doc.path.parent / "host.ini"), QSettings.Format.IniFormat)
    )
    messages = []
    monkeypatch.setattr(window, "_message", messages.append)
    window.set_document(doc)
    before = project_data(window.document.project)

    def approve(dialog):
        set_slot_processing(
            dialog.instance, SlotProcessing("portrait", 1, CropRect(0.25, 0, 0.5, 1))
        )
        if stale:
            window._generation += 1
        dialog.done(QDialog.DialogCode.Accepted)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(ProcessingDialog, "exec", approve)
    try:
        window._edit_processing(SlotId("one", "portrait", 1))
        if stale:
            assert project_data(window.document.project) == before
            assert any("changed" in message for message in messages)
        else:
            assert window.document.project.sets[0].slot_processing[0].crop == CropRect(
                0.25, 0, 0.5, 1
            )
        assert source.exists()
    finally:
        window.dirty = False
        window.close()
        application.processEvents()


def test_model_controls_inherit_persist_and_invalidate_without_enabling(application, document):
    doc, source = document
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source)
    dialog.show()
    try:
        wait_until(lambda: dialog.progress.value() == 100)
        assert dialog.recipe().background_model == "inspyrenet-base"
        assert not dialog.recipe().remove_background
        original_assignments = dialog.instance.assignments[:]
        serial = dialog.serial
        defaults = ProcessingDefaultsDialog(
            doc, "image type in set", set_id="one", image_type_id="portrait"
        )
        defaults.background_model.setCurrentText("u2netp")
        dialog.project = defaults.project
        dialog.instance = dialog.project.sets[0]
        dialog._cancel()
        dialog._load_controls()
        assert dialog.serial > serial and dialog.recipe().background_model == "u2netp"
        assert "u2netp" in dialog.effective.text()
        assert not dialog.recipe().remove_background
        dialog.slot_model.setCurrentText("inspyrenet-base")
        assert dialog.recipe().background_model == "inspyrenet-base"
        assert dialog.recipe().background_model == "inspyrenet-base"
        dialog.slot_model.setCurrentText("inherit")
        assert dialog.recipe().background_model == "u2netp"
        saved = save_project(dialog.project, doc.path)
        restored = load_project(saved.path).project
        assert project_data(restored) == project_data(dialog.project)
        assert dialog.instance.assignments == original_assignments
        defaults = ProcessingDefaultsDialog(
            saved, "image type in set", set_id="one", image_type_id="portrait"
        )
        defaults._inherit()
        assert defaults.recipe().background_model == "inspyrenet-base"
        defaults.reject()
    finally:
        dialog.reject()


def test_prepare_discloses_effective_selected_model_and_decline_never_downloads(
    application, document, monkeypatch
):
    import importlib.util

    from PySide6.QtWidgets import QMessageBox

    import isc.desktop.processing_dialog as desktop

    def not_installed(*args):
        raise desktop.BackgroundUnavailable("Controlled missing model")

    monkeypatch.setattr(desktop, "verified_model", not_installed)
    doc, _ = document
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), None)
    seen = []
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object())
    monkeypatch.setattr(
        desktop, "download_model", lambda *a, **k: pytest.fail("download without consent")
    )
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda parent, title, text, *args: seen.append(text) or QMessageBox.StandardButton.No,
    )
    try:
        assert "inspyrenet-base" in dialog.effective.text()
        dialog._prepare_model()
        wait_until(lambda: len(seen) == 1)
        assert "InSPyReNet Base ONNX" in seen[-1] and "395.4 MB" in seen[-1]
        assert "inspyrenet_base.onnx" in seen[-1] and "outside projects" in seen[-1]
        dialog.slot_model.setCurrentText("u2netp")
        dialog._prepare_model()
        wait_until(lambda: len(seen) == 2)
        assert "U2-NetP" in seen[-1] and "4.6 MB" in seen[-1] and "u2netp.onnx" in seen[-1]
        assert not dialog.recipe().remove_background
    finally:
        dialog.reject()


def test_ai_preview_close_does_not_join_kernel_or_accept_late_result(
    application, document, monkeypatch
):
    import isc.services.processing as processing
    from isc.services.web_import import check_cancel

    entered, release = Event(), Event()

    class Upscale:
        def upscale(self, image, cancel, progress, **kwargs):
            entered.set()
            assert release.wait(5)
            check_cancel(cancel)
            return image.resize((image.width * 4, image.height * 4))

    monkeypatch.setattr(processing, "UPSCALER", Upscale())
    document, source = document
    dialog = ProcessingDialog(document, SlotId("one", "portrait", 1), source)
    wait_until(lambda: all(task.finished for task in dialog.tasks))
    dialog.slot_upscale.setCurrentText("enabled")
    dialog.show()
    dialog.request_preview()
    try:
        wait_until(entered.is_set)
        start = time.monotonic()
        dialog.reject()
        assert time.monotonic() - start < 1 and dialog.closed
        assert all(task.cancel.is_set() for task in dialog.tasks)
        state = dialog.output_state
    finally:
        release.set()
    wait_until(lambda: all(task.finished for task in dialog.tasks))
    assert dialog.output_state == state
