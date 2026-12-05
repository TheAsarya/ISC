"""Machine execution controls and strictly explicit processed previews."""

import os
import time
from pathlib import Path
from threading import Event, Thread

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PIL")
pytest.importorskip("PySide6")
from PIL import Image
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from isc.core.models import PathReference, SlotId
from isc.core.operations import add_set, create_project, register_template
from isc.desktop.execution import ExecutionChoice
from isc.desktop.processing_dialog import PreviewTask, ProcessingDefaultsDialog, ProcessingDialog
from isc.services.contracts import load_document
from isc.services.persistence import ProjectDocument
from isc.services.processing import original_preview
from isc.services.projects import parse_template, project_data
from isc.services.web_import import Cancelled


@pytest.fixture(scope="session")
def application():
    return QApplication.instance() or QApplication([])


def wait(predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


@pytest.fixture
def context(tmp_path):
    p = create_project("explicit", "Explicit", PathReference("project", "output"))
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    register_template(p, template)
    add_set(p, "one", template.template_id)
    source = tmp_path / "source.png"
    Image.new("RGBA", (37, 29), (10, 90, 150, 100)).save(source)
    settings = QSettings(str(tmp_path / "execution.ini"), QSettings.IniFormat)
    return ProjectDocument(p, tmp_path / "project.json"), source, settings


def test_execution_preference_independent_of_project_and_no_processing(
    application, context, monkeypatch
):
    from isc.desktop import processing_dialog as desktop

    doc, _, settings = context
    doc.project.sets.clear()
    before = project_data(doc.project)
    monkeypatch.setattr(desktop, "processing_jobs", lambda: pytest.fail("implicit work"))
    dialog = ProcessingDefaultsDialog(doc, "project", settings=settings)
    dialog.show()
    application.processEvents()
    label = dialog.settings_content.layout().labelForField(dialog.backend)
    dialog.settings_scroll.ensureWidgetVisible(dialog.backend)
    application.processEvents()
    assert label.isVisible() and not label.visibleRegion().isEmpty()
    assert label.buddy() == dialog.backend and dialog.backend.currentText() == "Auto"
    dialog.backend.setCurrentText("CPU")
    assert settings.value("processing/upscale_backend") == "cpu"
    assert project_data(dialog.project) == before
    dialog.reject()
    reopened = ProcessingDefaultsDialog(doc, "project", settings=settings)
    assert reopened.backend.currentText() == "CPU"
    reopened.reject()


def test_original_only_on_open_edits_explicit_refresh_and_cached_reopen(
    application, context, monkeypatch
):
    from isc.desktop import processing_dialog as desktop

    doc, source, settings = context
    calls = []

    def processed(source, recipe, cancel, progress, **kwargs):
        calls.append(recipe)
        return original_preview(source, cancel)

    monkeypatch.setattr(desktop, "preview_output", processed)
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source, settings=settings)
    dialog.show()
    try:
        wait(lambda: dialog.use_crop.isEnabled())
        assert not calls and dialog.output_state != "Current output"
        dialog.remove_background.setChecked(True)
        dialog.remove_background.setChecked(False)
        dialog.use_crop.setChecked(True)
        dialog.backend.setCurrentText("CPU")
        assert not calls
        dialog.request_preview()
        wait(lambda: dialog.output_state == "Current output")
        assert len(calls) == 1
        saved = ProjectDocument(dialog.project, doc.path)
        dialog.accept()
        reopened = ProcessingDialog(saved, SlotId("one", "portrait", 1), source, settings=settings)
        assert reopened.output_state == "Current output" and not reopened.tasks
        assert len(calls) == 1
        reopened.reject()
    finally:
        dialog.reject()


def test_queued_duplicate_preview_reuses_completed_output(application, context, monkeypatch):
    from isc.core.processing import Recipe
    from isc.desktop import processing_dialog as desktop

    _, source, _ = context
    calls = []
    monkeypatch.setattr(
        desktop, "preview_output", lambda *a, **k: calls.append(True) or original_preview(a[0])
    )
    first = PreviewTask(1, False, source, Recipe())
    second = PreviewTask(2, False, source, Recipe())
    first.run()
    second.run()
    assert calls == [True] and first.finished and second.finished


def test_explicit_cpu_choice_and_cancelled_waiter(application):
    parent = QWidget()
    choice = ExecutionChoice(parent)
    cancel, answers = Event(), []

    def ask():
        try:
            answers.append(choice.ask("Controlled initialization failure", cancel))
        except Cancelled:
            answers.append("cancelled")

    worker = Thread(target=ask)
    worker.start()
    wait(lambda: bool(choice.boxes))
    box = next(iter(choice.boxes))
    QTest.mouseClick(box.button(QMessageBox.Yes), Qt.LeftButton)
    worker.join(2)
    assert answers == [True]
    answers.clear()
    worker = Thread(target=ask)
    worker.start()
    wait(lambda: bool(choice.boxes))
    cancel.set()
    wait(lambda: not choice.boxes)
    worker.join(2)
    assert answers == ["cancelled"] and not worker.is_alive()
    parent.close()


@pytest.mark.parametrize("scope", ["project", "set", "image type in set"])
def test_crop_order_defaults_labels_inheritance_and_no_work(
    application, context, monkeypatch, scope
):
    from isc.desktop import processing_dialog as desktop

    doc, _, settings = context
    before = project_data(doc.project)
    monkeypatch.setattr(desktop, "processing_jobs", lambda: pytest.fail("implicit work"))
    arguments = dict(
        set_id="one" if scope != "project" else None,
        image_type_id="badge" if scope == "image type in set" else None,
        settings=settings,
    )
    dialog = ProcessingDefaultsDialog(doc, scope, **arguments)
    dialog.show()
    try:
        dialog.resize(540, 440)
        dialog.settings_scroll.ensureWidgetVisible(dialog.crop_order)
        application.processEvents()
        label = dialog.settings_content.layout().labelForField(dialog.crop_order)
        assert label.text() == "Crop order" and not label.visibleRegion().isEmpty()
        assert dialog.crop_order.currentData() is None and "crop after" in dialog.effective.text()
        dialog.crop_order.setCurrentIndex(dialog.crop_order.findData("before"))
        assert dialog.recipe().crop_order == "before"
        assert "source" not in dialog.__dict__ or dialog.source is None
        assert project_data(doc.project) == before
        dialog._inherit()
        assert dialog.crop_order.currentData() is None and dialog.recipe().crop_order == "after"
        dialog.crop_order.setCurrentIndex(dialog.crop_order.findData("before"))
        dialog._accept()
        assert dialog.result() == dialog.DialogCode.Accepted
        assert dialog.recipe().crop_order == "before"
    finally:
        dialog.reject()
    assert project_data(doc.project) == before  # Detached draft, no mutation on Cancel/close.


def test_crop_order_slot_changes_stale_without_inference_and_roundtrip(
    application, context, monkeypatch
):
    from isc.core.models import CropRect, SlotProcessing
    from isc.core.processing import set_slot_processing
    from isc.desktop import processing_dialog as desktop
    from isc.services.persistence import load_project, save_project

    doc, source, settings = context
    set_slot_processing(
        doc.project.sets[0], SlotProcessing("portrait", 1, CropRect(0.1, 0.1, 0.6, 0.7))
    )
    calls = []
    monkeypatch.setattr(
        desktop, "preview_output", lambda *a, **k: calls.append(a[1]) or original_preview(a[0])
    )
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source, settings=settings)
    dialog.show()
    try:
        wait(lambda: dialog.canvas.image is not None)
        dialog.request_preview()
        wait(lambda: dialog.output_state == "Current output")
        assert len(calls) == 1
        crop = dialog.recipe().crop
        dialog.crop_order.setCurrentIndex(dialog.crop_order.findData("before"))
        assert dialog.output_state == "Stale output" and len(calls) == 1
        assert dialog.recipe().crop == crop and dialog.recipe().crop_order == "before"
        assert "Predicted output" in dialog.effective.text()
        dialog.crop_order.setFocus()
        QTest.keyClick(dialog.crop_order, Qt.Key_Up)
        assert dialog.crop_order.currentData() == "after"  # Deliberate keyboard selection.
        dialog.crop_order.setCurrentIndex(dialog.crop_order.findData("before"))
        dialog.request_preview()
        wait(lambda: dialog.output_state == "Current output")
        assert len(calls) == 2 and calls[-1].crop_order == "before"
        save_project(dialog.project, doc.path)
        restored = load_project(doc.path)
        reopened = ProcessingDialog(restored, dialog.slot, source, settings=settings)
        assert reopened.crop_order.currentData() == "before" and reopened.recipe().crop == crop
        reopened.reject()
    finally:
        dialog.reject()
