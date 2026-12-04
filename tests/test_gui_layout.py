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
        "_edit_defaults",
        lambda scope, image_type_id=None: calls.append((image_type_id, scope)),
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
    assert calls[-1] == ("badge", "image type in set")
    for box, scope in ((window.project_box, "project"), (window.set_box, "set")):
        button = next(
            b
            for b in box.findChildren(QToolButton)
            if b.accessibleName() == f"Edit {scope} processing defaults"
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
