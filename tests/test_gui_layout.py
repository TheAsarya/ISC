"""Presentation-only workspace reflow and comparable processing preview panels."""

import os
import time
from dataclasses import replace
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PySide6")
    pytest.importorskip("PIL")
from PIL import Image
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QPlainTextEdit, QToolButton

from isc.core.models import CropRect, PathReference, SlotId, SlotProcessing
from isc.core.operations import add_set, change_count, create_project, register_template
from isc.core.processing import set_slot_processing
from isc.core.slots import generate_slots
from isc.desktop.processing_dialog import ProcessingDialog
from isc.desktop.window import MainWindow
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.persistence import save_project
from isc.services.projects import parse_template, project_data


@pytest.fixture(scope="session")
def application():
    return QApplication.instance() or QApplication([])


def wait(predicate):
    end = time.monotonic() + 10
    while not predicate() and time.monotonic() < end:
        QTest.qWait(10)
    assert predicate()


@pytest.fixture
def document(tmp_path):
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    template = replace(
        template,
        image_types=tuple(
            replace(t, description=f"{t.label} guidelines.\nUse the full image.")
            for t in template.image_types
        ),
    )
    project = create_project("presentation", "Presentation", PathReference("project", "output"))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    assert change_count(project, "one", "expression", 5).accepted
    source = tmp_path / "portrait.png"
    Image.new("RGBA", (240, 720), (80, 140, 200, 128)).save(source)
    path = tmp_path / "project.json"
    assign_local_image(project, path, SlotId("one", "portrait", 1), source)
    return save_project(project, path), source


@pytest.fixture
def window(application, document, tmp_path):
    doc, _ = document
    settings = QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)
    main = MainWindow(settings=settings)
    main.set_document(doc)
    main.show()
    wait(lambda: not main._jobs)
    main.source_timer.stop()
    QTest.qWait(30)
    yield main
    main.dirty = False
    main.close()
    main.deleteLater()
    application.processEvents()


def positions(window):
    return {
        slot: window.grid.getItemPosition(window.grid.indexOf(card))[:2]
        for slot, card in window.slot_cards.items()
    }


def forbid_image_work(monkeypatch, window=None):
    import isc.desktop.processing_dialog as desktop
    import isc.services.imaging as imaging
    import isc.services.processing as processing

    def forbidden(*a, **k):
        pytest.fail("Layout requested image work")

    monkeypatch.setattr(processing.RENDERS, "render", forbidden)
    monkeypatch.setattr(processing.REMOVER, "remove", forbidden)
    monkeypatch.setattr(imaging, "inspect_image", forbidden)
    monkeypatch.setattr(desktop, "preview_output", forbidden)
    if window:
        monkeypatch.setattr(window, "_request_inspection", forbidden)
        monkeypatch.setattr(window, "refresh_sources", forbidden)


def test_grouped_compact_reuses_order_cards_preview_focus_and_scroll(
    window, document, monkeypatch, application
):
    doc, _ = document
    slots = generate_slots(
        window.document.project.sets[0], window.document.project.templates[0].template
    )
    assert tuple(window.slot_cards) == slots
    cards = dict(window.slot_cards)
    preview_keys = {
        s: c.preview.pixmap().cacheKey() if c.preview.pixmap() else None for s, c in cards.items()
    }
    data = project_data(window.document.project)
    dirty = window.dirty
    grouped = positions(window)
    assert all(
        next(pos[1] for slot, pos in grouped.items() if slot.image_type_id == type_id) == 0
        for type_id in ("portrait", "expression")
    )
    scroll = window.editor_scroll.verticalScrollBar()
    scroll.setValue(min(90, scroll.maximum()))
    old_scroll = scroll.value()
    toolbar_y = window.workspace_toolbar.mapToGlobal(window.workspace_toolbar.rect().topLeft()).y()
    card = cards[slots[0]]
    card.browse_button.setFocus()
    focus = QApplication.focusWidget()
    forbid_image_work(monkeypatch, window)
    window.workspace_mode.setCurrentIndex(window.workspace_mode.findData("compact"))
    QTest.qWait(30)
    columns = window._layout_state[1]
    assert list(positions(window).values()) == [
        (i // columns, i % columns) for i in range(len(slots))
    ]
    assert window.grid.count() == len(cards)
    assert all(not w.isVisible() for rows in window._type_rows.values() for w in rows)
    assert all(window.slot_cards[s] is cards[s] for s in slots)
    assert QApplication.focusWidget() is focus
    assert scroll.value() == min(old_scroll, scroll.maximum())
    assert (
        window.workspace_toolbar.mapToGlobal(window.workspace_toolbar.rect().topLeft()).y()
        == toolbar_y
    )
    assert not window.editor_scroll.isAncestorOf(window.workspace_toolbar)
    assert {
        s: c.preview.pixmap().cacheKey() if c.preview.pixmap() else None for s, c in cards.items()
    } == preview_keys
    window.workspace_mode.setCurrentIndex(window.workspace_mode.findData("grouped"))
    QTest.qWait(30)
    assert positions(window) == grouped
    assert project_data(window.document.project) == data and window.dirty == dirty
    QTest.keyClick(card.browse_button, Qt.Key.Key_Tab)
    assert QApplication.focusWidget() is not None


def test_mode_preference_is_application_only_and_reflow_uses_width(
    window, document, monkeypatch, application
):
    before = project_data(window.document.project)
    settings = window.dialog_directories.settings
    cards = dict(window.slot_cards)
    forbid_image_work(monkeypatch, window)
    window.workspace_mode.setCurrentIndex(1)
    window.resize(1700, 900)
    QTest.qWait(40)
    wide = window._layout_state[1]
    window.resize(940, 700)
    QTest.qWait(40)
    narrow = window._layout_state[1]
    assert wide > narrow >= 1
    assert window.slot_cards == cards and project_data(window.document.project) == before
    assert settings.value("workspace/image_layout") == "compact"
    other = MainWindow(settings=QSettings(settings.fileName(), QSettings.Format.IniFormat))
    try:
        assert other.workspace_mode.currentData() == "compact"
    finally:
        other.close()
        other.deleteLater()
        application.processEvents()


def test_compact_type_help_add_and_processing_scopes_remain_accessible(
    application, window, monkeypatch
):
    calls = []
    monkeypatch.setattr(
        window,
        "_edit_processing",
        lambda slot, scope="image type in set": calls.append((slot, scope)),
    )
    # Existing cards bound their signal before patching; observe its delivery explicitly.
    card = next(iter(window.slot_cards.values()))
    card.processing_requested.disconnect()
    card.processing_requested.connect(lambda slot: calls.append((slot, "image type in set")))
    window.workspace_mode.setCurrentIndex(1)
    window.workspace_type.setCurrentIndex(window.workspace_type.findData("badge"))
    observed = []
    monkeypatch.setattr(
        QDialog,
        "exec",
        lambda dialog: observed.append(dialog.findChild(QPlainTextEdit).toPlainText()) or 0,
    )
    window.workspace_info.click()
    assert observed == ["Badge guidelines.\nUse the full image."]
    window.workspace_add.click()
    QTest.qWait(20)
    assert SlotId("one", "badge", 1) in window.slot_cards
    assert not window.workspace_add.isEnabled()
    window.type_processing_action.trigger()
    assert calls[-1] == (SlotId("one", "badge", 1), "image type in set")
    for box, scope in ((window.project_box, "project"), (window.set_box, "set")):
        button = next(
            b
            for b in box.findChildren(QToolButton)
            if b.accessibleName() == "Output format and processing"
        )
        button.click()
        assert calls[-1][1] == scope
    next(iter(window.slot_cards.values())).processing_requested.connect(
        lambda slot: calls.append((slot, "image type in set"))
    )
    next(iter(window.slot_cards.values())).processing_button.click()
    assert calls[-1][1] == "image type in set"
    for rows in window._type_rows.values():
        assert not any(
            b.accessibleName().startswith("Processing:") for b in rows[0].findChildren(QToolButton)
        )


@pytest.mark.parametrize("size", [(240, 720), (720, 240), (400, 400)])
def test_processing_collapse_equal_panels_aspect_and_crop_stability(
    application, document, monkeypatch, size
):
    doc, source = document
    Image.new("RGBA", size, (80, 140, 200, 128)).save(source)
    crop = CropRect(0.1, 0.1, 0.7, 0.7)
    set_slot_processing(doc.project.sets[0], SlotProcessing("portrait", 1, crop))
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source)
    dialog.show()
    wait(lambda: dialog.canvas.isEnabled())
    dialog.request_preview()
    wait(lambda: dialog.output_state == "Current output")
    try:
        saved = project_data(dialog.project)
        recipe = dialog.recipe()
        serial = dialog.serial
        pixels = dialog.output.full_pixmap.cacheKey()
        original_pixels = dialog.canvas.image.cacheKey()
        forbid_image_work(monkeypatch)
        assert dialog.preview_split.orientation() == Qt.Orientation.Horizontal
        assert abs(dialog.canvas.width() - dialog.output.width()) <= 6
        assert abs(dialog.canvas.height() - dialog.output.height()) <= 6
        collapsed = (dialog.canvas.height(), dialog.output.height())
        dialog.settings_toggle.click()
        QTest.qWait(30)
        assert dialog.settings_scroll.isVisible() and dialog.settings_content.isVisible()
        assert dialog.canvas.height() < collapsed[0] and dialog.output.height() < collapsed[1]
        expanded = (dialog.canvas.height(), dialog.output.height())
        dialog.settings_toggle.click()
        QTest.qWait(30)
        assert not dialog.settings_scroll.isVisible()
        assert dialog.canvas.height() > expanded[0] and dialog.output.height() > expanded[1]
        for width, height in ((1100, 800), (480, 850), (900, 700)):
            dialog.resize(width, height)
            QTest.qWait(20)
            assert dialog.canvas.crop == crop and dialog.recipe() == recipe
            image = dialog.output.pixmap()
            rect = dialog.output.contentsRect()
            assert image.width() <= rect.width() and image.height() <= rect.height()
            assert image.width() / image.height() == pytest.approx(size[0] / size[1], rel=0.04)
            original = dialog.canvas.image_rect()
            assert original.width() / original.height() == pytest.approx(size[0] / size[1])
            assert original.left() >= 0 and original.top() >= 0
            assert (
                original.right() <= dialog.canvas.width()
                and original.bottom() <= dialog.canvas.height()
            )
        assert dialog.serial == serial and dialog.output_state == "Current output"
        assert dialog.output.full_pixmap.cacheKey() == pixels
        assert dialog.canvas.image.cacheKey() == original_pixels
        assert project_data(dialog.project) == saved
        point = dialog.canvas.crop_rect().bottomRight().toPoint()
        QTest.mousePress(dialog.canvas, Qt.MouseButton.LeftButton, pos=point)
        assert dialog.canvas.drag is not None
        QTest.mouseRelease(dialog.canvas, Qt.MouseButton.LeftButton, pos=point)
        assert dialog.canvas.crop == crop
    finally:
        dialog.reject()


def test_long_settings_wrap_scroll_copy_and_preserve_values(application, document, monkeypatch):
    doc, _ = document
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), None)
    dialog.show()
    dialog.resize(500, 850)
    application.processEvents()
    try:
        dialog.width.setValue(317)
        before = project_data(dialog.project)
        serial = dialog.serial
        forbid_image_work(monkeypatch)
        dialog.settings_toggle.click()
        application.processEvents()
        text = "long_unbroken_information_" * 300 + "\n" + "Readable information " * 100
        dialog.help_toggle.setChecked(True)
        dialog.settings_help.setText(text)
        application.processEvents()
        assert dialog.size().width() <= 500
        assert dialog.settings_scroll.widget().width() <= dialog.settings_scroll.viewport().width()
        assert dialog.settings_scroll.verticalScrollBar().maximum() > 0
        assert dialog.settings_help.wordWrap()
        dialog.settings_scroll.ensureWidgetVisible(dialog.settings_help)
        dialog.settings_help.setFocus()
        dialog.settings_help.setSelection(0, len(text))
        QTest.keyClick(dialog.settings_help, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        application.processEvents()
        assert QApplication.clipboard().text() == text
        dialog.settings_toggle.click()
        dialog.settings_toggle.click()
        application.processEvents()
        assert dialog.width.value() == 317 and project_data(dialog.project) == before
        assert dialog.serial == serial
    finally:
        dialog.reject()


def test_workspace_reflow_reserves_full_landscape_thumbnail_width(window, monkeypatch, application):
    from PySide6.QtGui import QPixmap

    card = next(iter(window.slot_cards.values()))
    preview = QPixmap(window.cache.preview_edge, 60)
    preview.fill(Qt.GlobalColor.green)
    card.preview.setPixmap(preview)
    key = card.preview.pixmap().cacheKey()
    forbid_image_work(monkeypatch, window)
    for mode in ("grouped", "compact"):
        window.workspace_mode.setCurrentIndex(window.workspace_mode.findData(mode))
        for width in range(1000, 1601, 80):
            window.resize(width, 800)
            QTest.qWait(20)
            assert card.preview.contentsRect().width() >= preview.width()
            assert card.preview.pixmap().cacheKey() == key


@pytest.mark.parametrize("focused", [False, True])
def test_processing_dropdowns_ignore_closed_wheel_and_scroll_settings(
    application, document, monkeypatch, focused
):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QSignalSpy

    from isc.desktop.controls import ProcessingComboBox

    doc, _ = document
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), None)
    dialog.show()
    dialog.settings_toggle.setChecked(True)
    dialog.help_toggle.setChecked(True)
    application.processEvents()
    try:
        forbid_image_work(monkeypatch)
        before = project_data(dialog.project)
        serial = dialog.serial
        bar = dialog.settings_scroll.verticalScrollBar()
        assert bar.maximum() > 0
        combos = dialog.settings_content.findChildren(ProcessingComboBox)
        assert len(combos) == 6
        for combo in combos:
            if focused:
                combo.setFocus()
            else:
                dialog.help_toggle.setFocus()
            application.processEvents()
            assert combo.hasFocus() == focused
            index = combo.currentIndex()
            spy = QSignalSpy(combo.currentIndexChanged)
            bar.setValue(0)
            point = combo.rect().center()
            event = QWheelEvent(
                QPointF(point),
                QPointF(combo.mapToGlobal(point)),
                QPoint(),
                QPoint(0, -120),
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
                Qt.ScrollPhase.NoScrollPhase,
                False,
            )
            QApplication.sendEvent(combo, event)
            application.processEvents()
            assert combo.currentIndex() == index and spy.count() == 0
            assert bar.value() > 0
        assert project_data(dialog.project) == before and dialog.serial == serial
    finally:
        dialog.reject()


def test_processing_labels_information_and_bounded_popup_selection(
    application, document, monkeypatch
):
    from isc.desktop.controls import ProcessingComboBox

    doc, _ = document
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), None)
    dialog.show()
    dialog.resize(510, 750)
    dialog.settings_toggle.setChecked(True)
    application.processEvents()
    try:
        forbid_image_work(monkeypatch)
        before = project_data(dialog.project)
        serial = dialog.serial
        dialog.help_toggle.setChecked(True)
        application.processEvents()
        for combo in dialog.settings_content.findChildren(ProcessingComboBox):
            label = dialog.settings_content.layout().labelForField(combo)
            assert label.isVisible() and label.text() == combo.accessibleName()
            assert label.buddy() == combo
            assert f"{label.text()}: {combo.currentText()}" in dialog.settings_help.text()
        text = dialog.settings_help.text()
        dialog.settings_scroll.ensureWidgetVisible(dialog.settings_help)
        dialog.settings_help.setFocus()
        dialog.settings_help.setSelection(0, len(text))
        QTest.keyClick(dialog.settings_help, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        assert QApplication.clipboard().text() == text
        assert project_data(dialog.project) == before and dialog.serial == serial
        combo = dialog.scope
        long_label = "A very long scope label " * 20
        combo.addItem(long_label)
        combo.setCurrentIndex(combo.count() - 1)
        application.processEvents()
        assert dialog.size().width() <= 510
        assert combo.width() <= combo.maximumWidth() < dialog.size().width()
        assert long_label in combo.accessibleDescription()
        assert long_label in dialog.settings_help.text()
        dialog.settings_scroll.ensureWidgetVisible(combo)
        combo.showPopup()
        application.processEvents()
        assert combo.view().isVisible()
        assert combo.view().width() > combo.width()
        combo.hidePopup()
        combo.setCurrentText("project")
        combo.setFocus()
        QTest.keyClick(combo, Qt.Key.Key_Down)
        assert combo.currentText() == "set"
        combo.showPopup()
        application.processEvents()
        index = combo.model().index(0, 0)
        QTest.mouseClick(
            combo.view().viewport(),
            Qt.MouseButton.LeftButton,
            pos=combo.view().visualRect(index).center(),
        )
        assert combo.currentText() == "project"
    finally:
        dialog.reject()


def test_compact_card_add_targets_type_limits_order_and_preserves_data(
    application, window, monkeypatch, document
):
    from isc.core.operations import update_manual_value

    window._add_slot("badge")
    _, source = document
    assign_local_image(
        window.document.project, window.document.path, SlotId("one", "expression", 1), source
    )
    instance = window.document.project.sets[0]
    set_slot_processing(
        instance,
        SlotProcessing(
            "expression",
            1,
            CropRect(0.1, 0.1, 0.7, 0.7),
            remove_background=False,
            background_model="u2netp",
        ),
    )
    assert update_manual_value(window.document.project, SlotId("one", "badge", 1), "77").accepted
    set_slot_processing(instance, SlotProcessing("portrait", 1, CropRect(0.1, 0.1, 0.7, 0.7)))
    window._render_slots()
    window.workspace_mode.setCurrentIndex(1)
    application.processEvents()
    before = project_data(window.document.project)
    forbid_image_work(monkeypatch, window)
    portrait = window.slot_cards[SlotId("one", "portrait", 1)]
    badge = window.slot_cards[SlotId("one", "badge", 1)]
    assert portrait.add_button.isVisible() and not portrait.add_button.isEnabled()
    assert not badge.add_button.isEnabled()
    for count in (6, 7, 8):
        card = window.slot_cards[SlotId("one", "expression", 1)]
        assert card.add_button.isEnabled()
        assert card.add_button.accessibleName() == "Add another Expression slot"
        card.add_button.click()
        application.processEvents()
        assert SlotId("one", "expression", count) in window.slot_cards
        expected = generate_slots(instance, window.document.project.templates[0].template)
        assert tuple(window.slot_cards) == expected
        positions_ = list(positions(window).values())
        assert positions_ == sorted(positions_)
    assert not window.slot_cards[SlotId("one", "expression", 8)].add_button.isEnabled()
    after = project_data(window.document.project)
    assert after["sets"][0]["repeat_counts"] != before["sets"][0]["repeat_counts"]
    after["sets"][0]["repeat_counts"] = before["sets"][0]["repeat_counts"]
    assert after == before
    for mode in (0, 1, 0):
        window.workspace_mode.setCurrentIndex(mode)
        application.processEvents()
        for card in window.slot_cards.values():
            assert card.add_button.isVisible() == (mode == 1)
    assert (
        project_data(window.document.project)["sets"][0]["manual_values"]
        == before["sets"][0]["manual_values"]
    )


def test_open_processing_popup_wheel_scrolls_options(application, document, monkeypatch):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent

    doc, _ = document
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), None)
    dialog.show()
    dialog.settings_toggle.setChecked(True)
    application.processEvents()
    try:
        forbid_image_work(monkeypatch)
        combo = dialog.scope
        combo.addItems([f"Long test option {n}" for n in range(100)])
        dialog.settings_scroll.ensureWidgetVisible(combo)
        combo.showPopup()
        application.processEvents()
        view = combo.view()
        bar = view.verticalScrollBar()
        assert view.isVisible() and bar.maximum() > 0
        before = project_data(dialog.project)
        serial = dialog.serial
        bar.setValue(0)
        viewport = view.viewport()
        point = viewport.rect().center()
        event = QWheelEvent(
            QPointF(point),
            QPointF(viewport.mapToGlobal(point)),
            QPoint(),
            QPoint(0, -120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(viewport, event)
        application.processEvents()
        assert bar.value() > 0 and view.isVisible()
        assert project_data(dialog.project) == before and dialog.serial == serial
        combo.hidePopup()
    finally:
        dialog.reject()


def test_processing_help_distinguishes_inherited_and_explicit_scope(application, document):
    doc, _ = document
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), None)
    try:
        assert "inherited" in dialog.resize_mode.accessibleName()
        assert "Resize at this scope: inherit" in dialog.settings_help.text()
        dialog.resize_mode.setCurrentText("fit")
        assert "scope override" in dialog.resize_mode.accessibleName()
        assert "Resize at this scope: explicit fit" in dialog.settings_help.text()
        dialog.background_model.setCurrentText("u2netp")
        assert "Background model (scope): u2netp" in dialog.settings_help.text()
        dialog.scope.setCurrentText("set")
        assert "inherited" in dialog.resize_mode.accessibleName()
        assert dialog.resize_mode.currentText() == "fit"  # Selected slot retains its type override.
        dialog.format.setCurrentText("png")
        assert "Output format: png" in dialog.settings_help.text()
        dialog._inherit()
        assert "Resize at this scope: inherit" in dialog.settings_help.text()
        assert dialog.format.currentText() == "inherit"
    finally:
        dialog.reject()
