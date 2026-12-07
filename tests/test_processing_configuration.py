"""Scope-specific defaults and rendered configuration controls, without inference."""

import os
from copy import deepcopy
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QComboBox, QFileDialog

from isc.core.models import CropRect, PathReference, SlotId, SlotProcessing
from isc.core.operations import add_set, create_project, register_template
from isc.core.processing import effective_recipe, set_slot_processing
from isc.desktop.controls import ProcessingComboBox
from isc.desktop.processing_dialog import ProcessingDefaultsDialog, ProcessingDialog
from isc.desktop.window import MainWindow
from isc.services.contracts import load_document
from isc.services.persistence import ProjectDocument, load_project, save_project
from isc.services.projects import parse_template, project_data


@pytest.fixture(scope="session")
def application():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def document(tmp_path):
    project = create_project("configuration", "Configuration", PathReference("project", "output"))
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    add_set(project, "two", template.template_id)
    set_slot_processing(
        project.sets[0], SlotProcessing("portrait", 1, CropRect(0.1, 0.1, 0.7, 0.7), True, "u2netp")
    )
    return ProjectDocument(project, tmp_path / "project.json")


@pytest.fixture
def window(application, document, tmp_path):
    main = MainWindow(
        settings=QSettings(str(tmp_path / "configuration.ini"), QSettings.Format.IniFormat)
    )
    main.set_document(document)
    main.source_timer.stop()
    main.show()
    application.processEvents()
    yield main
    main.dirty = False
    main.close()
    main.deleteLater()
    application.processEvents()


def forbid_work(monkeypatch):
    import isc.desktop.processing_dialog as desktop
    import isc.services.processing as processing

    def forbidden(*args, **kwargs):
        pytest.fail("Defaults/control editing requested image work")

    monkeypatch.setattr(desktop, "processing_jobs", forbidden)
    monkeypatch.setattr(desktop, "preview_output", forbidden)
    monkeypatch.setattr(processing.RENDERS, "render", forbidden)
    monkeypatch.setattr(processing.REMOVER, "remove", forbidden)


def wheel(widget):
    point = widget.rect().center()
    event = QWheelEvent(
        QPointF(point),
        QPointF(widget.mapToGlobal(point)),
        QPoint(),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(widget, event)


@pytest.mark.parametrize("scope", ["project", "set", "image type in set"])
def test_defaults_rendered_labels_adjacent_at_narrow_width(
    application, document, window, scope, monkeypatch
):
    forbid_work(monkeypatch)
    dialog = ProcessingDefaultsDialog(
        document,
        scope,
        window,
        set_id="two" if scope != "project" else None,
        image_type_id="badge" if scope == "image type in set" else None,
    )
    before = project_data(document.project)
    dialog.show()
    try:
        assert not hasattr(dialog, "canvas") and not hasattr(dialog, "slot_model")
        assert not hasattr(dialog, "preview_split") and dialog.jobs is None
        assert dialog.slot is None and dialog.source is None
        for width in (900, 480, 620):
            dialog.resize(width, 420)
            application.processEvents()
            assert dialog.size().width() <= width
            for combo in dialog.settings_content.findChildren(ProcessingComboBox):
                dialog.settings_scroll.ensureWidgetVisible(combo)
                application.processEvents()
                label = dialog.settings_content.layout().labelForField(combo)
                assert label.isVisible() and not label.visibleRegion().isEmpty()
                assert label.buddy() == combo and label.text() == combo.accessibleName()
                assert label.contentsRect().width() >= max(
                    label.fontMetrics().horizontalAdvance(word) for word in label.text().split()
                )
                assert label.height() >= label.heightForWidth(label.width())
                assert label.height() >= label.fontMetrics().height()
                assert label.geometry().right() < combo.geometry().left()
                assert label.geometry().intersects(
                    combo.geometry().adjusted(-label.width() - 20, 0, 0, 0)
                )
                assert combo.width() <= combo.maximumWidth()
                assert combo.toolTip() and combo.itemData(0, Qt.ItemDataRole.ToolTipRole)
        assert project_data(dialog.project) == before
    finally:
        dialog.reject()


@pytest.mark.parametrize("focused", [False, True])
def test_defaults_wheel_scrolls_parent_without_changing_draft(
    application, document, focused, monkeypatch
):
    forbid_work(monkeypatch)
    dialog = ProcessingDefaultsDialog(document, "project")
    dialog.show()
    dialog.resize(500, 350)
    application.processEvents()
    try:
        before = project_data(dialog.project)
        bar = dialog.settings_scroll.verticalScrollBar()
        assert bar.maximum() > 0
        for combo in dialog.settings_content.findChildren(ProcessingComboBox):
            dialog.settings_scroll.ensureWidgetVisible(combo)
            if focused:
                combo.setFocus()
            else:
                dialog.background.setFocus()
            application.processEvents()
            assert combo.hasFocus() == focused
            index = combo.currentIndex()
            signals = QSignalSpy(combo.currentIndexChanged)
            bar.setValue(0)
            wheel(combo)
            application.processEvents()
            assert combo.currentIndex() == index and signals.count() == 0
            assert bar.value() > 0
        assert project_data(dialog.project) == before
    finally:
        dialog.reject()


def test_configuration_combos_share_wheel_behavior_without_dirtying(window, application):
    window.project_box.setChecked(True)
    window.set_box.setChecked(True)
    application.processEvents()
    before = project_data(window.document.project)
    dirty = window.dirty
    prefs = {
        key: window.dialog_directories.settings.value(key)
        for key in window.dialog_directories.settings.allKeys()
    }
    controls = window.findChildren(ProcessingComboBox)
    assert window.default_folder in controls and window.retention in controls
    assert type(window.workspace_type) is QComboBox  # Navigation is deliberately not changed.
    for combo in controls:
        combo.setFocus()
        index = combo.currentIndex()
        signals = QSignalSpy(combo.currentIndexChanged)
        wheel(combo)
        application.processEvents()
        assert combo.currentIndex() == index and signals.count() == 0
    assert project_data(window.document.project) == before and window.dirty == dirty
    assert {
        key: window.dialog_directories.settings.value(key)
        for key in window.dialog_directories.settings.allKeys()
    } == prefs


def test_defaults_keyboard_popup_and_long_options(application, document):
    dialog = ProcessingDefaultsDialog(document, "project")
    dialog.show()
    dialog.resize(480, 600)
    application.processEvents()
    try:
        combo = dialog.format
        combo.setFocus()
        QTest.keyClick(combo, Qt.Key.Key_Down)
        assert combo.currentText() == "preserve"
        combo.showPopup()
        application.processEvents()
        index = combo.model().index(combo.findText("png"), 0)
        QTest.mouseClick(
            combo.view().viewport(),
            Qt.MouseButton.LeftButton,
            pos=combo.view().visualRect(index).center(),
        )
        assert combo.currentText() == "png"
        combo.addItems(
            [f"Long test option {n} " + "complete readable option " * 20 for n in range(100)]
        )
        combo.showPopup()
        application.processEvents()
        assert combo.view().width() > combo.width()
        bar = combo.view().verticalScrollBar()
        bar.setValue(0)
        index = combo.currentIndex()
        wheel(combo.view().viewport())
        application.processEvents()
        assert bar.value() > 0 and combo.currentIndex() == index
        assert dialog.size().width() <= 480
        combo.hidePopup()
    finally:
        dialog.reject()


@pytest.mark.parametrize("accept", [False, True])
def test_empty_project_entry_point_commit_cancel_and_round_trip(
    window, application, monkeypatch, accept
):
    project = create_project("empty", "Empty", PathReference("project", "output"))
    window.set_document(ProjectDocument(project, window.document.path))
    before = project_data(project)
    forbid_work(monkeypatch)

    def edit(dialog):
        assert dialog.defaults_scope == "project" and dialog.instance is None
        assert not hasattr(dialog, "canvas") and not hasattr(dialog, "remove_background")
        dialog.scope_removal.setCurrentText("enabled")
        dialog.background_model.setCurrentText("u2netp")
        dialog.format.setCurrentText("png")
        dialog.resize_mode.setCurrentText("fit")
        dialog.width.setValue(512)
        dialog._accept() if accept else dialog.reject()
        return dialog.result()

    monkeypatch.setattr(ProcessingDefaultsDialog, "exec", edit)
    window.project_processing_button.click()
    after = project_data(window.document.project)
    if not accept:
        assert after == before and not window.dirty
    else:
        assert window.document.project.sets == []
        assert window.document.project.output.processing.remove_background
        assert window.document.project.output.processing.background_model == "u2netp"
        saved = save_project(window.document.project, window.document.path)
        assert project_data(load_project(saved.path).project) == after
        assert window.dirty


@pytest.mark.parametrize("scope", ["project", "set", "image type in set"])
@pytest.mark.parametrize("accept", [False, True])
def test_defaults_commit_only_target_scope_and_preserve_slots(
    window, application, monkeypatch, scope, accept
):
    before = project_data(window.document.project)
    slots = deepcopy(window.document.project.sets[0].slot_processing)
    # The optional badge has zero active slots and no assigned source.
    target_id = window.selected_set_id
    forbid_work(monkeypatch)

    def edit(dialog):
        assert dialog.defaults_scope == scope
        assert not hasattr(dialog, "canvas") and not hasattr(dialog, "use_crop")
        assert not hasattr(dialog, "slot_model") and dialog.slot is None
        dialog.scope_removal.setCurrentText("disabled")
        dialog.background_model.setCurrentText("inspyrenet-base")
        dialog.format.setCurrentText("webp")
        dialog._accept() if accept else dialog.reject()
        return dialog.result()

    monkeypatch.setattr(ProcessingDefaultsDialog, "exec", edit)
    if scope == "image type in set":
        window._edit_type_processing("badge")
    else:
        window._edit_selected_processing(scope)
    project = window.document.project
    after = project_data(project)
    assert project.sets[0].slot_processing == slots
    if not accept:
        assert after == before
    else:
        target = next(s for s in project.sets if s.id == target_id)
        if scope == "project":
            assert project.output.output_format.format == "webp"
            assert after["sets"] == before["sets"]
        else:
            layer = target.overrides if scope == "set" else target.overrides["image_types"]["badge"]
            assert layer["output_format"]["format"] == "webp"
            assert project_data(project)["output"] == before["output"]
            other = next(s for s in project.sets if s.id != target_id)
            assert not other.overrides
        saved = save_project(project, window.document.path)
        assert project_data(load_project(saved.path).project) == after


def test_scope_resolution_excludes_more_specific_overrides(document, application):
    project = document.project
    original = project_data(project)
    defaults = ProcessingDefaultsDialog(document, "project")
    defaults.scope_removal.setCurrentText("enabled")
    defaults.background_model.setCurrentText("inspyrenet-base")
    project = defaults.project
    instance = project.sets[0]
    template = project.templates[0].template
    image_type = template.image_types[0]
    assert effective_recipe(project).remove_background
    assert effective_recipe(project, instance).background_model == "inspyrenet-base"
    assert effective_recipe(project, instance, image_type).crop is None
    assert effective_recipe(project, instance, image_type, 1).background_model == "u2netp"
    layer = ProcessingDefaultsDialog(ProjectDocument(project, document.path), "set", set_id="one")
    assert layer.scope_removal.currentText() == "inherit" and layer.recipe().remove_background
    assert layer.background_model.currentText() == "inherit"
    assert layer.upscale.checkState() == Qt.CheckState.PartiallyChecked
    layer.resize_mode.setCurrentText("fit")
    assert "remove_background" not in layer.instance.overrides["processing"]
    layer._inherit()
    assert not layer.instance.overrides.get("processing")
    assert project_data(document.project) == original
    defaults.reject()
    layer.reject()


def test_individual_image_only_shows_slot_controls(application, document):
    dialog = ProcessingDialog(document, SlotId("one", "portrait", 1), None)
    dialog.show()
    dialog.settings_toggle.click()
    application.processEvents()
    try:
        assert hasattr(dialog, "canvas") and hasattr(dialog, "use_crop")
        assert hasattr(dialog, "slot_model") and not hasattr(dialog, "format")
        assert not hasattr(dialog, "scope_removal") and not hasattr(dialog, "resize_mode")
        combo = dialog.slot_model
        label = dialog.settings_content.layout().labelForField(combo)
        assert not label.visibleRegion().isEmpty() and label.width() > 0
        assert label.geometry().right() < combo.geometry().left()
        assert dialog.recipe().crop == CropRect(0.1, 0.1, 0.7, 0.7)
    finally:
        dialog.reject()


@pytest.mark.parametrize("scope", ["project", "set", "image type in set"])
def test_ai_scoped_defaults_no_inference_commit_cancel(application, document, scope, monkeypatch):
    forbid_work(monkeypatch)
    before = project_data(document.project)
    kwargs = {"set_id": "two", "image_type_id": "portrait"}
    dialog = ProcessingDefaultsDialog(document, scope, **kwargs)
    assert dialog.ai_upscale.currentText() == "inherit"
    assert dialog.upscale_model.currentText() == "inherit"
    dialog.ai_upscale.setCurrentText("enabled")
    dialog.upscale_model.setCurrentText("realesrgan-x4plus")
    assert dialog.recipe().ai_upscale and dialog.recipe().upscale_model == "realesrgan-x4plus"
    assert project_data(document.project) == before
    dialog.reject()
    second = ProcessingDefaultsDialog(document, scope, **kwargs)
    assert not second.recipe().ai_upscale
    second.ai_upscale.setCurrentText("enabled")
    second._accept()
    assert second.result() == 1 and second.recipe().ai_upscale
    assert second.project.sets[0].slot_processing == document.project.sets[0].slot_processing
    third = ProcessingDefaultsDialog(
        ProjectDocument(second.project, document.path), scope, **kwargs
    )
    third._inherit()
    assert not third.recipe().ai_upscale
    third.reject()


def test_ai_empty_project_defaults_and_slot_override(application, document, monkeypatch):
    from isc.services import processing

    monkeypatch.setattr(processing.UPSCALER, "upscale", lambda *a, **k: pytest.fail("inference"))
    empty = ProjectDocument(
        create_project("empty", "Empty", PathReference("project", "out")), document.path
    )
    defaults = ProcessingDefaultsDialog(empty, "project")
    defaults.ai_upscale.setCurrentText("enabled")
    defaults._accept()
    assert defaults.recipe().ai_upscale and not defaults.project.sets
    p = document.project
    from dataclasses import replace

    from isc.core.models import ProcessingPreferences

    p.output = replace(p.output, processing=ProcessingPreferences(active=True, ai_upscale=True))
    dialog = ProcessingDialog(document, SlotId("one", "portrait", 1))
    assert dialog.recipe().ai_upscale
    old_crop = dialog.recipe().crop
    dialog.slot_upscale.setCurrentText("disabled")
    dialog.slot_upscale_model.setCurrentText("realesrgan-x4plus")
    assert not dialog.recipe().ai_upscale and dialog.recipe().crop == old_crop
    dialog._accept()
    reopened = ProcessingDialog(
        ProjectDocument(dialog.project, document.path), SlotId("one", "portrait", 1)
    )
    assert reopened.slot_upscale.currentText() == "disabled"
    reopened.slot_upscale.setCurrentText("inherit")
    assert reopened.recipe().ai_upscale
    reopened.reject()


def test_ai_prepare_disclosure_decline_ready_and_late_results(application, document, monkeypatch):
    from isc.desktop import processing_dialog as desktop
    from isc.services import super_resolution as sr

    dialog = ProcessingDefaultsDialog(document, "project")
    model = sr.descriptor()
    shown = []
    monkeypatch.setattr(
        desktop.QMessageBox,
        "question",
        lambda parent, title, text, *a: shown.append(text) or desktop.QMessageBox.No,
    )
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *a: pytest.fail("declined file selection")
    )
    dialog._upscale_model_checked(-1, False, (model.id, False), None, None)
    dialog._upscale_prepared(-1, False, None, ValueError("stale install"), None)
    assert not shown and "stale install" not in dialog.status.text()
    dialog._upscale_model_checked(0, False, (model.id, False), None, None)
    assert model.checksum in shown[0] and model.checkpoint_url in shown[0]
    assert model.url in shown[0] and "Download and verify now?" in shown[0]
    assert str(sr.model_path()) in shown[0] and "67.05 MB" in shown[0]
    dialog._upscale_model_checked(0, False, (model.id, True), None, None)
    assert "Already installed" in dialog.status.text() and len(shown) == 1
    dialog.reject()
    dialog._upscale_prepared(0, False, None, ValueError("late error"), None)
    assert "late error" not in dialog.status.text()


def test_cpu_preparation_requires_consent_and_queues_download_only(
    application, document, monkeypatch
):
    from types import SimpleNamespace

    from isc.desktop import processing_dialog as desktop
    from isc.services import super_resolution as sr

    dialog = ProcessingDefaultsDialog(document, "project")
    queued, preparations = [], []
    dialog.jobs = SimpleNamespace(start=lambda task, *callbacks: queued.append(task))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: pytest.fail("local picker"))
    monkeypatch.setattr(sr, "prepare_model", lambda **kw: preparations.append(kw))
    monkeypatch.setattr(desktop.QMessageBox, "question", lambda *a: desktop.QMessageBox.No)
    dialog._upscale_model_checked(0, False, (sr.descriptor().id, False), None, None)
    assert not queued and not preparations
    monkeypatch.setattr(desktop.QMessageBox, "question", lambda *a: desktop.QMessageBox.Yes)
    dialog._upscale_model_checked(0, False, (sr.descriptor().id, False), None, None)
    assert len(queued) == 1 and not preparations  # GUI queues I/O, never performs it inline.
    task = queued[0]
    task.operation(task.cancel, lambda *a: None)
    assert preparations[0]["model_id"] == sr.descriptor().id
    assert preparations[0]["cancel"] is task.cancel
    dialog.reject()
