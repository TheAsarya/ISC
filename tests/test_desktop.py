"""Focused desktop workflows using real Qt events and generated local files."""

import json
import os
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PySide6", reason="Desktop extra is optional for core-only checks")
    pytest.importorskip("PIL", reason="Imaging extra is optional for core-only checks")

from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMessageBox,
    QToolButton,
)

from isc.core.codec import to_data
from isc.core.models import SlotId
from isc.core.planning import build_plan
from isc.desktop.window import MainWindow
from isc.services.imaging import inspect_image
from isc.services.persistence import load_project
from isc.services.projects import project_data

TEMPLATE = Path(__file__).resolve().parents[1] / "examples/synthetic_pack.toml"


@pytest.fixture(scope="session")
def application():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(application, monkeypatch, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    main = MainWindow(settings=settings)
    monkeypatch.setattr(main, "_existing_choice", lambda path: "overwrite")
    main.messages = []
    monkeypatch.setattr(main, "_message", main.messages.append)
    from isc.desktop.export_results import ExportResultsDialog

    monkeypatch.setattr(ExportResultsDialog, "exec", lambda self: 0)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    main.show()
    application.processEvents()
    yield main
    main.dirty = False
    main.close()
    main.deleteLater()
    application.processEvents()


def wait_for_images(window):
    deadline = time.monotonic() + 20
    while window._requests and time.monotonic() < deadline:
        QTest.qWait(10)
    assert not window._requests, "Background inspection did not finish"
    QApplication.processEvents()


def image(path, format="PNG", color="blue"):
    with Image.new("RGB", (128, 128), color) as picture:
        picture.save(path, format=format)
    return path


def new_set(window, path):
    assert window.new_project(path, "Desktop test")
    assert window.load_template(TEMPLATE)
    identity = window.add_set("synthetic-pack")
    assert identity is not None
    window.set_toggle.setChecked(True)
    return identity


def enter_text(control, text):
    control.setFocus()
    QTest.keyClick(control, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClicks(control, text)


def drop_files(card, paths):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    return drop_mime(card, mime)


def drop_mime(card, mime):
    enter = QDragEnterEvent(
        QPoint(20, 20),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(card, enter)
    event = QDropEvent(
        QPointF(20, 20),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(card, event)
    return event


def test_create_template_sets_fields_counts_browse_drop_and_save_reopen(
    window, tmp_path, monkeypatch
):
    path = tmp_path / "project.json"
    first = new_set(window, path)
    second = window.add_set("synthetic-pack")
    assert window.navigator.count() == 2
    window.navigator.setCurrentRow(0)
    assert window.selected_set_id == first
    assert len(window.slot_cards) == 3
    enter_text(window.field_controls["name"], "alpha")
    png = image(tmp_path / "image.png")
    jpeg = image(tmp_path / "image.jfif", "JPEG")
    webp = image(tmp_path / "image.webp", "WEBP")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(png), ""))
    portrait = SlotId(first, "portrait", 1)
    QTest.mouseClick(window.slot_cards[portrait].browse_button, Qt.MouseButton.LeftButton)
    assert drop_files(window.slot_cards[SlotId(first, "expression", 1)], [jpeg]).isAccepted()
    assert drop_files(window.slot_cards[SlotId(first, "expression", 2)], [webp]).isAccepted()
    wait_for_images(window)
    assert len(window.document.project.assets) == 3
    assert window.slot_cards[portrait].destination.text().endswith("alpha_calm_1_portrait_01.png")
    assert not window.slot_cards[portrait].preview.pixmap().isNull()
    count = window.count_controls["expression"]
    count.setValue(3)
    assert SlotId(first, "expression", 3) in window.slot_cards
    window.count_controls["expression"].setValue(1)
    assert window.count_controls["expression"].value() == 3
    assert "expression/2" in window.messages[-1]
    assert window.save()
    encoded = project_data(window.document.project)
    assert window.open_path(path)
    wait_for_images(window)
    assert project_data(window.document.project) == encoded
    assert window.navigator.count() == 2 and second in {s.id for s in window.document.project.sets}
    assert not (tmp_path / "assets").exists()


def test_replace_clear_require_confirmation_and_never_delete_sources(window, tmp_path, monkeypatch):
    identity = new_set(window, tmp_path / "project.json")
    one = image(tmp_path / "one.png")
    two = image(tmp_path / "two.png", color="green")
    slot = SlotId(identity, "portrait", 1)
    window._assign_path(slot, one)
    original_id = window._assignment(slot).asset_id
    window._assign_path(slot, two)  # Default No: replacing is cancelled.
    assert window._assignment(slot).asset_id == original_id
    window._clear_slot(slot)
    assert window._assignment(slot) is not None
    calls = []
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args: calls.append(args[1]) or QMessageBox.StandardButton.Yes,
    )
    window._assign_path(slot, two)
    assert window._assignment(slot).asset_id != original_id
    window._clear_slot(slot)
    assert window._assignment(slot) is None
    assert len(calls) == 2
    assert one.exists() and two.exists()


def test_multiple_local_drop_is_explained_without_any_assignment(window, tmp_path):
    identity = new_set(window, tmp_path / "project.json")
    one = image(tmp_path / "one.png")
    two = image(tmp_path / "two.png")
    slot = SlotId(identity, "portrait", 1)
    drop_files(window.slot_cards[slot], [one, two])
    assert window._assignment(slot) is None and window.document.project.assets == []
    assert "exactly one" in window.messages[-1]


def test_missing_source_retained_and_another_set_still_editable(window, tmp_path):
    path = tmp_path / "project.json"
    first = new_set(window, path)
    source = image(tmp_path / "original.png")
    slot = SlotId(first, "portrait", 1)
    window._assign_path(slot, source)
    wait_for_images(window)
    asset = window.document.project.assets[0]
    assert window.save()
    source.rename(tmp_path / "moved.png")
    assert window.open_path(path)
    wait_for_images(window)
    assert window.slot_cards[slot].preview.text() == "Missing source"
    retained = window.document.project.assets[0]
    assert retained.reference == asset.reference and retained.known_metadata == asset.known_metadata
    second = window.add_set("synthetic-pack")
    enter_text(window.field_controls["name"], "still-editable")
    assert window.document.project.sets[-1].id == second
    assert window.save()
    assert load_project(path).project.assets[0] == retained


def test_stale_results_do_not_replace_new_assignment_or_new_project(window, tmp_path, monkeypatch):
    identity = new_set(window, tmp_path / "project.json")
    first = image(tmp_path / "first.png")
    second = image(tmp_path / "second.png", color="green")
    slot = SlotId(identity, "portrait", 1)
    window._assign_path(slot, first)
    old_asset = window._assignment(slot).asset_id
    old_generation = window._generation
    old_request = window._requests[old_asset]
    old_result = inspect_image(first)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    window._assign_path(slot, second)
    new_asset = window._assignment(slot).asset_id
    window._inspection_finished(old_asset, old_generation, old_request, old_result)
    assert old_asset not in window.inspections
    assert window._assignment(slot).asset_id == new_asset
    wait_for_images(window)
    assert window.slot_cards[slot].source.text().startswith("second.png")
    window.dirty = False
    assert window.new_project(tmp_path / "another.json", "Another")
    window._inspection_finished(old_asset, old_generation, old_request, old_result)
    assert window.inspections == {} and window.document.project.assets == []


def test_unsaved_project_switch_cancel_leaves_current_state(window, tmp_path, monkeypatch):
    new_set(window, tmp_path / "project.json")
    before = to_data(window.document.project)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Cancel)
    assert not window.new_project(tmp_path / "other.json", "Other")
    assert to_data(window.document.project) == before
    assert not (tmp_path / "other.json").exists()


def test_changed_local_source_refreshes_thumbnail_and_requirements(window, tmp_path):
    identity = new_set(window, tmp_path / "project.json")
    source = image(tmp_path / "changing.png")
    slot = SlotId(identity, "portrait", 1)
    window._assign_path(slot, source)
    wait_for_images(window)
    asset_id = window._assignment(slot).asset_id
    assert window.inspections[asset_id].width == 128
    with Image.new("RGB", (64, 32), "red") as changed:
        changed.save(source)
    window._check_changed_sources()
    wait_for_images(window)
    assert window.inspections[asset_id].width == 64
    assert "Predicted width 64; recommended 128" in window.slot_cards[slot].feedback.text()


def test_accessible_or_programmatic_text_edits_update_naming_without_losing_omission(
    window, tmp_path
):
    identity = new_set(window, tmp_path / "project.json")
    source = image(tmp_path / "source.png")
    slot = SlotId(identity, "portrait", 1)
    window._assign_path(slot, source)
    wait_for_images(window)
    window.field_controls["name"].setText("accessible-edit")
    assert window.document.project.sets[0].fields["name"] == "accessible-edit"
    assert "accessible-edit_calm" in window.slot_cards[slot].destination.text()


def test_pending_invalid_settings_do_not_silently_save_different_values(window, tmp_path):
    identity = new_set(window, tmp_path / "project.json")
    assert window.save()
    before = window.document.path.read_bytes()
    window.set_folder_mode.setCurrentIndex(window.set_folder_mode.findData("custom"))
    assert window.dirty
    assert not window.save()
    assert window.document.path.read_bytes() == before
    assert "pending custom subfolder" in window.messages[-1]
    window.set_folder_path.setText("custom-folder")
    assert window.save()
    restored = load_project(window.document.path).project
    assert next(s for s in restored.sets if s.id == identity).output_folder.path == "custom-folder"


@pytest.mark.parametrize("existing_destination", [False, True])
def test_invalid_nonempty_folder_blocks_save_and_save_as(
    window, tmp_path, monkeypatch, existing_destination
):
    path = tmp_path / "project.json"
    identity = new_set(window, path)
    assert window.save()
    original = path.read_bytes()
    original_document = window.document
    original_policy = window.document.project.sets[0].output_folder
    destination = tmp_path / "save-as.json"
    if existing_destination:
        destination.write_bytes(b"existing destination must survive")
    window.set_folder_mode.setCurrentIndex(window.set_folder_mode.findData("custom"))
    enter_text(window.set_folder_path, "../outside")
    assert identity in window.set_folder_feedback.text()
    assert "upward-traversing" in window.set_folder_feedback.text()
    assert not window.save()
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(destination), "")
    )
    assert not window.save_as()
    assert path.read_bytes() == original
    if existing_destination:
        assert destination.read_bytes() == b"existing destination must survive"
    else:
        assert not destination.exists()
    assert window.document is original_document
    assert window.document.project.sets[0].output_folder == original_policy
    assert window.dirty and window.set_folder_path.text() == "../outside"
    assert window.set_folder_mode.currentData() == "custom"
    assert identity in window.messages[-1] and "upward-traversing" in window.messages[-1]
    window.set_folder_path.setText("characters/corrected")
    assert not window.set_folder_feedback.text()
    assert window.save()
    assert window.open_path(path)
    assert window.set_folder_path.text() == "characters/corrected"
    assert window.document.project.sets[0].output_folder.path == "characters/corrected"


@pytest.mark.parametrize("pending_path", ["", "../outside"])
def test_folder_drafts_survive_navigation_and_validate_all_sets(
    window, tmp_path, monkeypatch, pending_path
):
    path = tmp_path / "project.json"
    first = new_set(window, path)
    second = window.add_set("synthetic-pack")
    assert window.save()
    original = path.read_bytes()
    window.navigator.setCurrentRow(0)
    window.set_folder_mode.setCurrentIndex(window.set_folder_mode.findData("custom"))
    window.set_folder_path.setText(pending_path)
    window.navigator.setCurrentRow(1)
    window.set_folder_mode.setCurrentIndex(window.set_folder_mode.findData("root"))
    assert not window.save()
    assert path.read_bytes() == original and window.dirty
    assert first in window.messages[-1]
    destination = tmp_path / "corrected.json"
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(destination), "")
    )
    assert not window.save_as() and not destination.exists()
    window.navigator.setCurrentRow(0)
    assert window.selected_set_id == first
    assert window.set_folder_mode.currentData() == "custom"
    assert window.set_folder_path.text() == pending_path
    assert first in window.set_folder_feedback.text()
    window.set_folder_path.setText("characters/alpha")
    window.navigator.setCurrentRow(1)
    assert window.selected_set_id == second
    assert window.set_folder_mode.currentData() == "root"
    assert window.save_as()
    assert not window.dirty
    assert path.read_bytes() == original  # Successful Save As still preserves the old file.
    assert window.open_path(destination)
    sets = {instance.id: instance for instance in window.document.project.sets}
    assert sets[first].output_folder.mode == "custom"
    assert sets[first].output_folder.path == "characters/alpha"
    assert sets[second].output_folder.mode == "root"
    window.navigator.setCurrentRow(0)
    assert window.set_folder_mode.currentData() == "custom"
    assert window.set_folder_path.text() == "characters/alpha"
    assert not window.set_folder_feedback.text()


@pytest.mark.parametrize("operation", ["new", "open", "close"])
@pytest.mark.parametrize("pending_path", ["", "../outside"])
def test_failed_folder_save_prevents_project_switch_or_close(
    window, tmp_path, monkeypatch, operation, pending_path
):
    path = tmp_path / "project.json"
    first = new_set(window, path)
    window.add_set("synthetic-pack")
    assert window.save()
    original = path.read_bytes()
    document = window.document
    window.navigator.setCurrentRow(0)
    window.set_folder_mode.setCurrentIndex(window.set_folder_mode.findData("custom"))
    window.set_folder_path.setText(pending_path)
    window.navigator.setCurrentRow(1)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Save)
    if operation == "new":
        target = tmp_path / "new.json"
        assert not window.new_project(target, "New")
        assert not target.exists()
    elif operation == "open":
        assert not window.open_path(path)
    else:
        assert not window.close()
        assert window.isVisible() and window.source_timer.isActive()
    assert window.document is document
    assert path.read_bytes() == original and window.dirty
    assert first in window.messages[-1]
    window.navigator.setCurrentRow(0)
    assert window.set_folder_mode.currentData() == "custom"
    assert window.set_folder_path.text() == pending_path


def test_folder_drafts_reset_only_when_document_is_replaced(window, tmp_path, monkeypatch):
    first = new_set(window, tmp_path / "project.json")
    window.set_folder_mode.setCurrentIndex(window.set_folder_mode.findData("custom"))
    window.set_folder_path.setText("../outside")
    assert first in window._folder_drafts
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Discard)
    assert window.new_project(tmp_path / "new.json", "New")
    assert not window._folder_drafts and not window.dirty


def test_repeat_count_events_keep_the_active_form_controls_alive(window, tmp_path):
    identity = new_set(window, tmp_path / "project.json")
    spinner = window.count_controls["expression"]
    name = window.field_controls["name"]
    spinner.setFocus()
    QTest.keyClick(spinner, Qt.Key.Key_Up)
    QApplication.processEvents()
    assert spinner is window.count_controls["expression"] and spinner.value() == 3
    assert name is window.field_controls["name"]
    assert SlotId(identity, "expression", 3) in window.slot_cards
    QTest.keyClick(spinner, Qt.Key.Key_Down)
    QApplication.processEvents()
    assert spinner.value() == 2 and SlotId(identity, "expression", 3) not in window.slot_cards


@pytest.mark.parametrize(
    "folder,filename,slots",
    [
        ("bg2-original", "lyra_portraits.json", 2),
        ("bg2-enhanced", "lyra_portraits.json", 3),
        ("wesnoth-1.18", "spearman_artwork.json", 5),
        ("sillytavern-1.19", "elara_expressions.json", 8),
    ],
)
def test_practical_example_open_save_and_authored_template_workflow(
    window, tmp_path, folder, filename, slots
):
    directory = TEMPLATE.parent / folder
    original = (directory / filename).read_bytes()
    assert window.open_path(directory / filename)
    assert len(window.slot_cards) == slots
    assert all(
        card.preview.text().startswith("Drop one local image")
        for card in window.slot_cards.values()
    )
    assert not window.document.project.assets and not window._requests
    assert not window.messages
    data = project_data(window.document.project)
    saved = tmp_path / "personal.json"
    assert window.save_to(saved)
    assert window.open_path(saved)
    assert project_data(window.document.project)["sets"] == data["sets"]
    assert (directory / filename).read_bytes() == original
    assert window.new_project(tmp_path / "from-template.json", "Personal trial")
    assert window.load_template(next(directory.glob("*.toml")))
    assert window.add_set(data["templates"][0]["template"]["template_id"])
    assert len(window.slot_cards) == slots
    assert not window.messages


@pytest.mark.parametrize(
    "folder,filename,image_type,size,image_format",
    [
        ("bg2-original", "lyra_portraits.json", "large", (110, 170), "BMP"),
        ("bg2-enhanced", "lyra_portraits.json", "large", (210, 330), "BMP"),
        ("wesnoth-1.18", "spearman_artwork.json", "base", (72, 72), "PNG"),
        ("sillytavern-1.19", "elara_expressions.json", "joy", (160, 240), "PNG"),
    ],
)
def test_practical_example_inspection_feedback_with_generated_images(
    window, tmp_path, folder, filename, image_type, size, image_format
):
    assert window.open_path(TEMPLATE.parent / folder / filename)
    slot = SlotId(window.document.project.sets[0].id, image_type, 1)
    source = tmp_path / ("generated." + image_format.lower())
    mode, color = ("RGBA", (20, 100, 150, 100)) if image_format == "PNG" else ("RGB", "blue")
    with Image.new(mode, size, color) as picture:
        picture.save(source, format=image_format)
    original = source.read_bytes()
    window._assign_path(slot, source)
    wait_for_images(window)
    card = window.slot_cards[slot]
    assert not card.preview.pixmap().isNull()
    assert card.destination.text().endswith("." + image_format.lower())
    assert not card.feedback.text() and source.read_bytes() == original
    # Wrong size and opaque pixels exercise real template requirements, not new validators.
    with Image.new("RGB", (size[0] + 1, size[1]), "red") as changed:
        changed.save(source, format=image_format)
    window._check_changed_sources()
    wait_for_images(window)
    if folder == "sillytavern-1.19":
        assert not card.feedback.text()  # No invented size or alpha mandate for ST.
    else:
        assert "Width" in card.status_details.text()
        if folder.startswith("bg2-"):
            assert not card.feedback.text()  # The configured crop restores the recommended output.
            assert "cropped to target ratio" in card.processing_info.text()
        else:
            assert (
                not card.feedback.text()
            )  # Padding restores dimensions and adds transparent canvas.
            assert "padded to target dimensions" in card.processing_info.text()
    if folder == "wesnoth-1.18":
        assert "nonopaque" in card.status_details.text().lower()
        assert "transparency: True" in card.status_details.text()


def test_gui_display_name_renaming_keeps_fields_destinations_assignments_and_ids(
    window, tmp_path, monkeypatch
):
    first = new_set(window, tmp_path / "project.json")
    second = window.add_set("synthetic-pack")
    assert [window.navigator.item(i).text() for i in range(2)] == ["Set 1", "Set 2"]
    window.navigator.setCurrentRow(0)
    window._assign_path(SlotId(first, "portrait", 1), image(tmp_path / "portrait.png"))
    wait_for_images(window)
    window.folder_pattern.setText("{set_id}")
    before = project_data(window.document.project)
    plan = build_plan(window.document.project)
    monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("Shared label", True))
    QTest.mouseClick(window.rename_button, Qt.MouseButton.LeftButton)
    window.navigator.setCurrentRow(1)
    window.rename_set_dialog()
    assert [window.navigator.item(i).text() for i in range(2)] == ["Shared label"] * 2
    assert [s.id for s in window.document.project.sets] == [first, second]
    assert build_plan(window.document.project) == plan
    for old, current in zip(before["sets"], window.document.project.sets, strict=True):
        assert old | {"display_name": "Shared label"} == to_data(current)
    assert window.save()
    assert window.open_path(window.document.path)
    assert [s.display_name for s in window.document.project.sets] == ["Shared label"] * 2
    assert all(
        s.id not in window.navigator.item(i).text()
        for i, s in enumerate(window.document.project.sets)
    )
    # Editing a template filename field never renames the navigator label either.
    window.field_controls["name"].setText("different-stem")
    assert window.navigator.currentItem().text() == "Shared label"
    monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("", True))
    window.rename_set_dialog()
    assert window.navigator.currentItem().text() == "Shared label"


def test_preview_layout_collapses_settings_and_exposes_ids_only_in_details(window, tmp_path):
    assert window.new_project(tmp_path / "project.json", "Preview trial")
    assert window.load_template(TEMPLATE)
    identity = window.add_set("synthetic-pack")
    assert not window.project_box.isVisible() and not window.set_box.isVisible()
    assert window.navigator.currentItem().text() == "Set 1"
    window.details_action.trigger()
    assert identity in window._details_box.text()
    assert window.document.project.templates[0].template.template_id in window._details_box.text()
    window._details_box.accept()
    card = window.slot_cards[SlotId(identity, "portrait", 1)]
    assert card.browse_button.accessibleName() and card.clear_button.accessibleName()
    assert card.browse_button.toolTip() and card.clear_button.toolTip()
    assert card.browse_button.width() <= 32 and card.clear_button.width() <= 32
    assert not card.browse_button.icon().isNull() and not card.clear_button.icon().isNull()
    QTest.mouseClick(window.set_toggle, Qt.MouseButton.LeftButton)
    assert window.set_box.isVisible()


def test_gui_create_save_reopen_uses_scoped_headers_and_keeps_domain_fields(window, tmp_path):
    path = tmp_path / "manual-project.json"
    identity = new_set(window, path)
    window.project_name.setText("Manually named collection")
    window.field_controls["name"].setText("asset-name")
    assert window.save()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["project_schema_version"] == 6
    assert data["project_name"] == "Manually named collection"
    template = data["templates"][0]["template"]
    assert template["template_schema_version"] == 4
    assert template["template_id"] == data["sets"][0]["template_id"]
    assert data["sets"][0]["id"] == identity
    assert data["sets"][0]["fields"]["name"] == "asset-name"
    assert window.open_path(path)
    assert window.document.project.project_id == data["project_id"]
    assert window.project_name.text() == "Manually named collection"
    assert window.field_controls["name"].text() == "asset-name"
    assert window.navigator.currentItem().text() == "Set 1"


def test_manual_controls_descriptions_copy_feedback_and_roundtrip(window, tmp_path):
    template = TEMPLATE.parent / "wesnoth-1.18/wesnoth_spearman_javelin.toml"
    assert window.new_project(tmp_path / "manual.json", "Manual controls")
    assert window.load_template(template)
    identity = window.add_set("wesnoth-spearman-javelin")
    window.set_toggle.setChecked(True)
    assert not window.set_box.findChildren(QToolButton, "description-toggle")
    assert not window.set_box.findChildren(QLabel, "field-description")
    window.field_controls["name"].setText("Bad stem!")
    assert "Filename stem" in window.field_feedback["name"].text()
    assert "[a-z][a-z0-9-]*" in window.field_feedback["name"].text()
    slot = SlotId(identity, "ranged", 1)
    QApplication.processEvents()
    card = window.slot_cards[slot]
    assert card.description_button is not None
    assert not card.description.isVisible()
    header = card.layout().itemAt(0).layout()
    assert [header.itemAt(i).widget() for i in (1, 2, 3)] == [
        card.browse_button,
        card.clear_button,
        card.description_button,
    ]
    base_card = window.slot_cards[SlotId(identity, "base", 1)]
    assert base_card.description_button is not None
    assert "ISC does not generate WML" in base_card.description.text()
    assert "Frame identifier" not in base_card.description.text()
    assert "ISC does not generate WML" in card.description.text()
    assert "Frame identifier" in card.description.text()
    QTest.mouseClick(card.description_button, Qt.MouseButton.LeftButton)
    assert card.description.isVisible() and "Hide description" in (
        card.description_button.accessibleName()
    )
    card.description.setFocus()
    card.description.setSelection(0, len(card.description.text()))
    QTest.keyClick(card.description, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert QApplication.clipboard().text() == card.description.text()
    QTest.mouseClick(card.description_button, Qt.MouseButton.LeftButton)
    assert not card.description.isVisible()
    card.description_button.setFocus()
    QTest.keyClick(card.description_button, Qt.Key.Key_Space)
    assert card.description.isVisible()
    QTest.keyClick(card.description_button, Qt.Key.Key_Space)
    assert not card.description.isVisible()
    assert card.manual_control.text() == ""
    assert "Frame identifier" in card.feedback.text() and "slot 1" in card.feedback.text()
    card.manual_control.setText("007")
    assert "007" in card.destination.text()
    window.field_controls["name"].setText("spearman")
    window._assign_path(slot, image(tmp_path / "assigned.png"))
    wait_for_images(window)
    assigned = window._assignment(slot)
    card.manual_control.setText("02")
    assert window._assignment(slot) == assigned
    assert window.save()
    assert window.open_path(window.document.path)
    assert window.slot_cards[slot].manual_control.text() == "02"
    assert window._assignment(slot) == assigned
    assert window.document.project.sets[0].manual_values[0].index == 1
    assert list(s.image_type_id for s in window.slot_cards) == [
        "base",
        "ranged",
        "ranged",
        "ranged",
        "portrait",
    ]


def test_directory_preferences_restart_independence_and_cancellation(window, tmp_path, monkeypatch):
    from isc.desktop.preferences import DialogDirectories

    settings = window.dialog_directories.settings
    project_dir = tmp_path / "projects"
    template_dir = tmp_path / "templates"
    project_dir.mkdir()
    template_dir.mkdir()
    window.dialog_directories.remember("project", project_dir / "one.json")
    window.dialog_directories.remember("template", template_dir / "one.toml")
    restarted = DialogDirectories(QSettings(settings.fileName(), QSettings.Format.IniFormat))
    assert restarted.directory("project") == project_dir
    assert restarted.directory("template") == template_dir
    calls = []

    def cancel(*args, **kwargs):
        calls.append(args[2])
        return "", ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", cancel)
    assert not window.new_dialog()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", cancel)
    window.open_dialog()
    assert window.new_project(tmp_path / "current.json", "Current")
    window.template_dialog()
    assert calls == [str(project_dir / "project.json"), str(project_dir), str(template_dir)]
    assert restarted.directory("project") == project_dir
    assert restarted.directory("template") == template_dir
    settings.setValue("dialogs/project", str(tmp_path / "unavailable"))
    assert window.dialog_directories.directory("project").is_dir()
    assert window.dialog_directories.directory("template") == template_dir


@pytest.mark.parametrize("operation", ["new", "save_as"])
@pytest.mark.parametrize("choice", ["overwrite", "rename", "cancel"])
def test_existing_file_choices_preserve_unsaved_work(
    window, tmp_path, monkeypatch, operation, choice
):
    current = tmp_path / "current.json"
    identity = new_set(window, current)
    window.field_controls["name"].setText("unsaved")
    document = window.document
    existing = tmp_path / "existing.json"
    existing.write_text("leave intact", encoding="utf-8")
    renamed = tmp_path / "renamed.json"
    replies = iter([(str(existing), ""), (str(renamed), "")])
    requests = []

    def select(*args, **kwargs):
        requests.append((args, kwargs))
        return next(replies)

    monkeypatch.setattr(QFileDialog, "getSaveFileName", select)
    monkeypatch.setattr(window, "_existing_choice", lambda path: choice)
    result = window.new_dialog() if operation == "new" else window.save_as()
    assert requests[0][1]["options"] & QFileDialog.Option.DontConfirmOverwrite
    if operation == "save_as":
        assert requests[0][0][2] == str(current.absolute())
    if choice == "cancel":
        assert not result and window.document is document and window.dirty
        assert window.document.project.sets[0].fields["name"] == "unsaved"
        assert existing.read_text() == "leave intact"
    else:
        assert result
        target = renamed if choice == "rename" else existing
        assert window.document.path == target.absolute()
        assert not window.dirty
        if choice == "rename":
            assert requests[1][0][2] == str(existing)
            assert existing.read_text() == "leave intact"
        if operation == "save_as":
            assert load_project(target).project.sets[0].id == identity
            assert load_project(target).project.sets[0].fields["name"] == "unsaved"
        else:
            assert not load_project(target).project.sets


@pytest.mark.parametrize("operation", ["new", "save_as"])
def test_confirmed_overwrite_failed_publication_keeps_active_document(
    window, tmp_path, monkeypatch, operation
):
    import isc.services.persistence as persistence

    current = tmp_path / "current.json"
    new_set(window, current)
    window.field_controls["name"].setText("unfinished")
    document = window.document
    existing = tmp_path / "existing.json"
    existing.write_bytes(b"protected original")
    original = current.read_bytes()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(existing), ""))
    monkeypatch.setattr(window, "_existing_choice", lambda path: "overwrite")

    def fail(*args):
        raise OSError("simulated publication failure")

    monkeypatch.setattr(persistence.os, "replace", fail)
    assert not (window.new_dialog() if operation == "new" else window.save_as())
    assert window.document is document and window.dirty
    assert existing.read_bytes() == b"protected original" and current.read_bytes() == original
    assert window.field_controls["name"].text() == "unfinished"
    assert not list(tmp_path.glob(".isc-save-*"))


def test_ordinary_save_does_not_confirm_overwrite(window, tmp_path, monkeypatch):
    new_set(window, tmp_path / "project.json")

    def unexpected(path):
        raise AssertionError("Ordinary Save must not prompt")

    monkeypatch.setattr(window, "_existing_choice", unexpected)
    assert window.save() and window.save()


@pytest.mark.parametrize(
    "caption,expected", [("Overwrite", "overwrite"), ("Rename…", "rename"), ("Cancel", "cancel")]
)
def test_overwrite_dialog_exposes_three_real_choices(window, tmp_path, caption, expected):
    from PySide6.QtCore import QTimer

    def choose():
        dialog = QApplication.activeModalWidget()
        for button in dialog.buttons():
            if button.text().replace("&", "") == caption:
                button.click()
                return
        raise AssertionError("Expected choice is missing")

    QTimer.singleShot(30, choose)
    QTimer.singleShot(
        3000, lambda: QApplication.activeModalWidget() and QApplication.activeModalWidget().reject()
    )
    assert MainWindow._existing_choice(window, tmp_path / "exists.json") == expected


def test_description_actions_are_absent_without_descriptions_and_do_not_edit_project(
    window, tmp_path
):
    identity = new_set(window, tmp_path / "without-descriptions.json")
    assert all(
        card.description_button is None and card.description is None
        for card in window.slot_cards.values()
    )
    assert window.save()
    assert not window.dirty
    # A description is presentation-only; toggling it never changes the model or input.
    from dataclasses import replace

    entry = window.document.project.templates[0]
    fields = tuple(
        replace(f, description=f"Help for {f.label}\nCopy this text.")
        for f in entry.template.fields
    )
    window.document.project.templates[0] = replace(
        entry, template=replace(entry.template, fields=fields)
    )
    window._render_set()
    QApplication.processEvents()
    before = project_data(window.document.project)
    card = window.slot_cards[SlotId(identity, "portrait", 1)]
    assert not card.description.isVisible()
    QTest.mouseClick(card.description_button, Qt.MouseButton.LeftButton)
    assert card.description.isVisible() and "Help for" in card.description.text()
    assert card.description.wordWrap()
    assert project_data(window.document.project) == before and not window.dirty
    assert not window.set_box.findChildren(QToolButton, "description-toggle")


@pytest.mark.parametrize("annotation", [None, 2, 999])
def test_template_registration_uses_contents_not_version_annotation(window, tmp_path, annotation):
    from isc.services.contracts import load_document

    source = TEMPLATE.read_text(encoding="utf-8")
    original = "template_schema_version = 4"
    source = source.replace(
        original, "" if annotation is None else f"template_schema_version = {annotation}"
    )
    template_path = tmp_path / "author-template.toml"
    template_path.write_text(source, encoding="utf-8")
    assert window.new_project(tmp_path / "annotation.json", "Template annotation")
    assert window.load_template(template_path)
    identity = window.add_set("synthetic-pack")
    assert identity and window.save()
    assert window.open_path(window.document.path)
    assert project_data(window.document.project)["templates"][0]["template"] == load_document(
        template_path
    )
    assert not window.messages


def test_template_validation_feedback_names_property_without_schema_dump(window, tmp_path):
    assert window.new_project(tmp_path / "validation.json", "Validation feedback")
    source = TEMPLATE.read_text(encoding="utf-8")
    source = source.replace("maximum = 1", 'maximum = "many"', 1)
    template_path = tmp_path / "invalid.toml"
    template_path.write_text(source, encoding="utf-8")
    assert not window.load_template(template_path)
    assert not window.document.project.templates and not window.dirty
    message = window.messages[-1]
    assert "cardinality.maximum" in message and "integer" in message
    assert "Failed validating" not in message and "schema[" not in message


@pytest.mark.parametrize(
    "kind,default", [("text", "007"), ("integer", 3), ("integer", 0), ("text", None)]
)
def test_manual_defaults_in_gui_only_initialise_new_slots(window, tmp_path, kind, default):
    source = TEMPLATE.read_text(encoding="utf-8")
    source = source.replace(
        'filename_pattern = "{name}_{mood}_{rank}_expression_{index}.{ext}"',
        'filename_pattern = "frame-{type_variable}.{ext}"',
    )
    source += (
        '\n[image_types.type_variable]\nlabel = "Frame value"\nkind = ' + json.dumps(kind) + "\n"
    )
    source += (
        "minimum = 0\nmaximum = 9\n" if kind == "integer" else "min_length = 2\nmax_length = 3\n"
    )
    if default is not None:
        source += "default = " + json.dumps(default) + "\n"
    authored = tmp_path / "defaults.toml"
    authored.write_text(source, encoding="utf-8")
    assert window.new_project(tmp_path / "defaults.json", "Default controls")
    assert window.load_template(authored)
    identity = window.add_set("synthetic-pack")
    window.set_toggle.setChecked(True)
    slots = [SlotId(identity, "expression", i) for i in range(1, 5)]
    initial = "" if default is None else str(default)
    assert all(window.slot_cards[slot].manual_control.text() == initial for slot in slots[:2])
    edited = "09" if kind == "text" else "5"
    window.slot_cards[slots[0]].manual_control.setText("")
    window.slot_cards[slots[1]].manual_control.setText(edited)
    window.count_controls["expression"].setValue(4)
    assert [window.slot_cards[slot].manual_control.text() for slot in slots] == [
        "",
        edited,
        initial,
        initial,
    ]
    window.add_set("synthetic-pack")
    window.navigator.setCurrentRow(0)
    window.refresh_sources()
    window._render_set()
    assert [window.slot_cards[slot].manual_control.text() for slot in slots] == [
        "",
        edited,
        initial,
        initial,
    ]
    window._assign_path(slots[1], image(tmp_path / "source.png"))
    wait_for_images(window)
    assignment = window._assignment(slots[1])
    assert assignment is not None
    assert window.save()
    before = project_data(window.document.project)
    assert window.open_path(window.document.path)
    wait_for_images(window)
    assert project_data(window.document.project) == before
    assert [window.slot_cards[slot].manual_control.text() for slot in slots] == [
        "",
        edited,
        initial,
        initial,
    ]
    assert window._assignment(slots[1]) == assignment


def test_image_type_description_is_shared_copyable_and_informational(window, tmp_path):
    assert window.new_project(tmp_path / "type-help.json", "Type help")
    assert window.load_template(TEMPLATE.parent / "wesnoth-1.18/wesnoth_spearman_javelin.toml")
    identity = window.add_set("wesnoth-spearman-javelin")
    QApplication.processEvents()
    assert window.type_descriptions.keys() == {"ranged"}
    description = window.type_descriptions["ranged"]
    assert len(window.grid_widget.findChildren(QLabel, "type-description-ranged")) == 1
    assert not description.isVisible() and description.wordWrap()
    assert "Frame 2 is reused" in description.text() and "\n" in description.text()
    for index in (1, 2, 3):
        card = window.slot_cards[SlotId(identity, "ranged", index)]
        assert description.text() not in card.description.text()
    before = project_data(window.document.project)
    QTest.mouseClick(window.type_description_buttons["ranged"], Qt.MouseButton.LeftButton)
    assert description.isVisible()
    description.setFocus()
    description.setSelection(0, len(description.text()))
    QTest.keyClick(description, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert QApplication.clipboard().text() == description.text()
    assert project_data(window.document.project) == before
    slot = SlotId(identity, "ranged", 1)
    window.slot_cards[slot].manual_control.setText("12345")
    window._assign_path(slot, image(tmp_path / "owned.png"))
    wait_for_images(window)
    assert "ranged12345.png" in window.slot_cards[slot].destination.text()
    assert "maximum 3" in window.slot_cards[slot].feedback.text()
    assert description.isVisible()
    assert window.save()
    assert window.open_path(window.document.path)
    assert window.type_descriptions["ranged"].text() == description.text()
    assert window.slot_cards[slot].manual_control.text() == "12345"


def wait_for_background(window):
    deadline = time.monotonic() + 20
    while window._background_jobs and time.monotonic() < deadline:
        QTest.qWait(20)
    assert not window._background_jobs
    wait_for_images(window)


def test_browser_mime_precedence_and_ambiguity(application, tmp_path):
    from isc.desktop.drops import interpret_drop
    from isc.services.web_import import WebInput

    mime = QMimeData()
    mime.setUrls([QUrl("https://example.invalid/page")])
    mime.setHtml(
        '<a href="https://example.invalid/page"><img src="https://example.invalid/original.png"></a>'
    )
    assert interpret_drop(mime) == WebInput(url="https://example.invalid/original.png")
    path = image(tmp_path / "own.png")
    payload = path.read_bytes()
    mime.setData("image/png", payload)
    assert interpret_drop(mime).payload == payload
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    assert interpret_drop(mime) == path
    mime = QMimeData()
    mime.setUrls([QUrl("https://example.invalid/one"), QUrl("https://example.invalid/two")])
    with pytest.raises(ValueError, match="multiple"):
        interpret_drop(mime)


def test_browser_byte_drop_background_assignment_and_provenance_reuse(window, tmp_path):
    from isc.services.web_import import WebInput

    identity = new_set(window, tmp_path / "browser.json")
    payload = image(tmp_path / "original.png").read_bytes()
    slot = SlotId(identity, "portrait", 1)
    window._import_web(
        slot,
        WebInput(payload=payload, original_name="image.png", url="https://example.invalid/one"),
    )
    assert window._assignment(slot) is None
    wait_for_background(window)
    assigned = window._assignment(slot)
    asset = next(a for a in window.document.project.assets if a.id == assigned.asset_id)
    assert asset.reference.kind == "managed" and asset.web_original
    from isc.services.persistence import reference_path

    assert reference_path(asset.reference, window.document.path).read_bytes() == payload
    other = SlotId(identity, "expression", 1)
    window._import_web(
        other,
        WebInput(payload=payload, original_name="other.png", url="https://example.invalid/two"),
    )
    wait_for_background(window)
    assert window._assignment(other).asset_id == assigned.asset_id
    asset = next(a for a in window.document.project.assets if a.id == assigned.asset_id)
    assert {o["original_name"] for o in asset.web_origins} == {"image.png", "other.png"}
    assert window.save()
    assert window.open_path(window.document.path)
    assert window._assignment(slot) == assigned


def test_browser_failed_cancelled_and_stale_results_keep_current_assignment(
    window, tmp_path, monkeypatch
):
    import threading

    import isc.desktop.window as desktop
    from isc.services.web_import import Cancelled, WebInput, prepare_web_import

    identity = new_set(window, tmp_path / "stale-import.json")
    slot = SlotId(identity, "portrait", 1)
    payload = image(tmp_path / "bytes.png").read_bytes()
    ready, release = threading.Event(), threading.Event()

    def delayed(project, path, source, cancel, progress):
        ready.set()
        while not release.wait(0.01):
            if cancel.is_set():
                raise Cancelled("cancelled")
        return prepare_web_import(project, path, source, cancel, progress)

    monkeypatch.setattr(desktop, "prepare_web_import", delayed)
    window._import_web(slot, WebInput(payload=payload))
    deadline = time.monotonic() + 5
    while not ready.is_set() and time.monotonic() < deadline:
        QTest.qWait(10)
    # A local assignment while acquisition is running invalidates the result.
    window._assign_path(slot, image(tmp_path / "local.png", "PNG", "green"))
    current = window._assignment(slot)
    release.set()
    wait_for_background(window)
    assert window._assignment(slot) == current
    assert not next(
        a for a in window.document.project.assets if a.id == current.asset_id
    ).web_original
    ready.clear()
    release.clear()
    monkeypatch.setattr(window, "_confirm_slot", lambda *args: True)
    window._import_web(slot, WebInput(payload=payload))
    for task, _dialog in list(window._background_jobs.values()):
        task.cancel.set()
    wait_for_background(window)
    assert window._assignment(slot) == current


def test_gui_review_export_partial_reexport_conflict_and_retention(window, tmp_path, monkeypatch):
    import isc.desktop.window as desktop
    from isc.services.web_import import WebInput

    identity = new_set(window, tmp_path / "export.json")
    window.document.project.web_original_retention = "archive"
    window.retention.setCurrentIndex(window.retention.findData("archive"))
    window._import_web(
        SlotId(identity, "portrait", 1),
        WebInput(payload=image(tmp_path / "src.png").read_bytes(), original_name="source.png"),
    )
    wait_for_background(window)
    reviews = []

    def approve(dialog):
        reviews.append(dialog.review)
        for item in dialog.review.items:
            if not item.blockers:
                dialog.actions[item.key].setCurrentIndex(
                    dialog.actions[item.key].findData(
                        "replace" if item.existing == "different" else "copy"
                    )
                )
        dialog.partial.setChecked(True)
        return QDialog.DialogCode.Accepted

    from PySide6.QtWidgets import QDialog

    monkeypatch.setattr(desktop.ExportReviewDialog, "exec", approve)
    window.export_dialog(selected=True)
    wait_for_background(window)
    assert window._export_result.outcomes
    assert any(o.status == "written" for o in window._export_result.outcomes)
    assert any("_originals" in o.destination for o in window._export_result.outcomes)
    assert not window._export_result.complete  # Unfilled active expression slots are reported.
    window.export_dialog(selected=False)
    wait_for_background(window)
    assert any(o.status == "identical" for o in window._export_result.outcomes)
    target = next(item.destination for item in reviews[-1].items if item.destination)
    target.write_bytes(b"different existing file")
    window.export_dialog(selected=True)
    wait_for_background(window)
    assert any(item.existing == "different" for item in reviews[-1].items)
    assert any(o.status == "written" for o in window._export_result.outcomes)


@pytest.mark.parametrize("mozilla", [False, True])
def test_native_browser_file_promise_never_becomes_missing_local_reference(
    application, tmp_path, mozilla
):
    from isc.desktop.drops import interpret_drop

    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / "not-materialised/image.png"))])
    mime.setHtml('<a href="http://127.0.0.1/landing"><img src="http://127.0.0.1/image.png"></a>')
    descriptor = (1).to_bytes(4, "little") + b"\x00" * 72 + "image.png\x00".encode("utf-16-le")
    mime.setData('application/x-qt-windows-mime;value="FileGroupDescriptorW"', descriptor)
    if mozilla:
        mime.setData("application/x-moz-file-promise-url", b"http://127.0.0.1/image.png")
    parsed = interpret_drop(mime)
    assert parsed.url == "http://127.0.0.1/image.png" and parsed.original_name == "image.png"
    assert parsed.payload is None
    payload = image(tmp_path / "encoded.png").read_bytes()
    mime.setData('application/x-qt-windows-mime;value="FileContents"', payload)
    assert interpret_drop(mime).payload == payload


@pytest.mark.parametrize("wide", [False, True])
def test_shell_file_descriptor_does_not_turn_local_url_into_browser_import(
    application, tmp_path, wide
):
    from isc.desktop.drops import interpret_drop

    path = image(tmp_path / "local image.png")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    filename = "local image.png\x00".encode("utf-16-le" if wide else "ascii")
    descriptor = (1).to_bytes(4, "little") + b"\x00" * 72 + filename
    name = "FileGroupDescriptorW" if wide else "FileGroupDescriptor"
    mime.setData(f'application/x-qt-windows-mime;value="{name}"', descriptor)
    assert interpret_drop(mime) == path


def test_qdir_payload_assigns_local_reference_without_managed_import(window, tmp_path):
    from isc.services.persistence import reference_path

    identity = new_set(window, tmp_path / "qdir.json")
    path = image(tmp_path / "local image.png")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    # Observed Q-Dir 7.83 transport, with synthetic file paths and image data.
    for name in (
        "Shell IDList Array",
        "UsingDefaultDragImage",
        "DragImageBits",
        "DragContext",
        "InShellDragLoop",
        "FileName",
        "FileContents",
        "FileNameW",
        "ZoneIdentifier",
    ):
        mime.setData(f'application/x-qt-windows-mime;value="{name}"', b"")
    descriptor = (1).to_bytes(4, "little") + b"\x00" * 72
    descriptor += "local image.png\x00".encode("utf-16-le")
    mime.setData('application/x-qt-windows-mime;value="FileGroupDescriptorW"', descriptor)
    slot = SlotId(identity, "portrait", 1)
    assert drop_mime(window.slot_cards[slot], mime).isAccepted()
    wait_for_images(window)
    assigned = window._assignment(slot)
    asset = next(a for a in window.document.project.assets if a.id == assigned.asset_id)
    assert asset.reference.kind == "local"
    assert reference_path(asset.reference, window.document.path) == path
    assert not (tmp_path / "assets").exists()
    assert not window._background_jobs and not window.messages
