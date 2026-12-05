"""Review details, real clipboard interaction and new-versus-saved policy defaults."""

import json
import os
from dataclasses import replace
from pathlib import Path

import pytest

if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PySide6")
    pytest.importorskip("PIL")

from PIL import Image
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from isc.core.models import FolderPolicy, PathReference, SlotId
from isc.core.operations import (
    add_set,
    change_count,
    change_folder,
    create_project,
    register_template,
)
from isc.desktop.export_dialog import ExportReviewDialog
from isc.desktop.window import MainWindow
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.exporting import prepare_export, retention_policy
from isc.services.persistence import load_project, save_project
from isc.services.projects import parse_template


@pytest.fixture(scope="session")
def application():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def document(tmp_path):
    project = create_project("details", "Details", PathReference("project", "export root"))
    template = parse_template(
        load_document(
            Path(__file__).resolve().parents[1]
            / "examples/bg2-enhanced/bg2_enhanced_player_portraits.toml"
        )
    )
    assert register_template(project, template).accepted
    for identity in ("one", "two"):
        assert add_set(project, identity, template.template_id).accepted
        for kind in ("medium", "small"):
            assert change_count(project, identity, kind, 0).accepted
    assert change_folder(project, "one", FolderPolicy("custom", path="Lyra portraits")).accepted
    source = tmp_path / "own image.png"
    Image.new("RGB", (210, 330), "blue").save(source)
    path = tmp_path / "project.json"
    assign_local_image(project, path, SlotId("one", "large", 1), source)
    return save_project(project, path)


def copy_all(control):
    control.setFocus()
    QTest.keyClick(control, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(control, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    QApplication.processEvents()
    return QApplication.clipboard().text()


def test_complete_paths_clipboard_long_paths_and_selection(application, document):
    review = prepare_export(document)
    dialog = ExportReviewDialog(review)
    dialog.show()
    application.processEvents()
    try:
        item = review.items[0]
        assert item.source.is_absolute() and item.destination.is_absolute()
        assert dialog.source_path.toPlainText() == str(item.source)
        assert dialog.destination_path.toPlainText() == str(
            document.path.parent / "export root/Lyra portraits/LYRAL.bmp"
        )
        assert copy_all(dialog.source_path) == str(item.source)
        assert copy_all(dialog.destination_path) == str(item.destination)
        # A reviewed long path remains copyable without requiring a wide table or OS write.
        long_parent = document.path.parent.joinpath(*(["a long folder " + "x" * 50] * 8))
        review.items[1] = replace(
            review.items[1],
            source=long_parent / "source.png",
            destination=long_parent / "output/set/portrait.png",
            archive=long_parent / "output/set/_originals/original.png",
            blockers=[],
        )
        dialog.table.setCurrentCell(1, 0)
        application.processEvents()
        assert copy_all(dialog.source_path) == str(review.items[1].source)
        assert copy_all(dialog.destination_path) == str(review.items[1].destination)
        assert copy_all(dialog.archive_path) == str(review.items[1].archive)
        assert dialog.table.columnWidth(1) == 180
        assert dialog.table.columnWidth(2) == 260
        dialog.table.setCurrentCell(0, 0)
        assert dialog.source_path.toPlainText() == str(item.source)
        assert dialog.archive_path.isHidden()
    finally:
        dialog.close()


def test_unresolved_details_explain_blocker_without_guessing_destination(application, document):
    review = prepare_export(document)
    dialog = ExportReviewDialog(review)
    dialog.table.setCurrentCell(1, 0)
    assert review.items[1].destination is None
    assert dialog.source_path.toPlainText() == "No source assigned"
    text = dialog.destination_path.toPlainText()
    assert "unresolved" in text and review.items[1].blockers[0] in text
    assert str(review.root) not in text
    assert dialog.entry_status.toPlainText().startswith("Blocked / omitted")
    dialog.close()


def test_available_entries_default_resets_and_can_be_disabled(application, document):
    review = prepare_export(document)
    first = ExportReviewDialog(review)
    assert first.partial.isChecked()
    first.partial.setChecked(False)
    first._accept_review()
    assert first.result() != QDialog.DialogCode.Accepted
    assert "omissions" in first.feedback.text()
    first.close()
    second = ExportReviewDialog(review)
    assert second.partial.isChecked()
    second._accept_review()
    assert second.result() == QDialog.DialogCode.Accepted
    second.close()
    complete_scope = replace(review, items=[review.items[0]])
    third = ExportReviewDialog(complete_scope)
    third.partial.setChecked(False)
    third._accept_review()
    assert third.result() == QDialog.DialogCode.Accepted
    third.close()


def test_review_status_tracks_skip_and_conflict_choices(application, document):
    review = prepare_export(document)
    review.items[0].existing = "different"
    dialog = ExportReviewDialog(review)
    item = review.items[0]
    assert "Needs conflict resolution" in dialog.entry_status.toPlainText()
    dialog._accept_review()
    assert dialog.result() != QDialog.DialogCode.Accepted  # Partial never resolves a collision.
    action = dialog.actions[item.key]
    action.setCurrentIndex(action.findData("copy"))
    dialog._accept_review()
    assert dialog.result() != QDialog.DialogCode.Accepted
    action.setCurrentIndex(action.findData("skip"))
    assert dialog.entry_status.toPlainText() == "Skipped by choice"
    assert "Skipped by choice" in dialog.table.item(0, 4).text()
    action.setCurrentIndex(action.findData("replace"))
    assert "replace differing file explicitly" in dialog.entry_status.toPlainText()
    dialog.close()


def test_repeatable_explicit_bulk_actions_and_scroll_stability(application, document):
    from isc.services.exporting import ExportItem, ExportReview

    root = document.path.parent / "output"
    items = [
        ExportItem(SlotId("one", "large", n), None, None, root / f"{n}.png", f"{n}.png")
        for n in range(7)
    ]
    items[1].existing = "different"
    items[2].existing = "unknown"
    items[3].blockers = ["Missing source"]
    items[4].existing = "identical"
    items[5].duplicate_claim = items[6].duplicate_claim = True
    items[6].destination = items[5].destination
    dialog = ExportReviewDialog(ExportReview(document, root, items, None))
    dialog.resize(780, 740)
    dialog.show()
    application.processEvents()
    try:
        dialog.table.setCurrentCell(2, 5)
        bar = dialog.table.horizontalScrollBar()
        assert bar.maximum() > 0
        bar.setValue(bar.maximum())
        position = bar.value()

        def bulk(value, expected, changed, already):
            dialog.bulk_action.setCurrentIndex(dialog.bulk_action.findData(value))
            QTest.mouseClick(dialog.apply_all, Qt.MouseButton.LeftButton)
            application.processEvents()
            assert [dialog.actions[i.key].currentData() for i in items] == expected
            assert dialog.table.currentRow() == 2 and bar.value() == position
            assert f"{changed} changed; {already} eligible already" in dialog.feedback.text()
            assert "excluded" in dialog.feedback.text() and "blocked" in dialog.feedback.text()
            for row, _item in enumerate(items):
                assert dialog._status(row) in dialog.table.item(row, 4).text()

        skipped = ["skip", "skip", "skip", "omit", "skip", "skip", "skip"]
        bulk("skip", skipped, 6, 0)
        bulk("skip", skipped, 0, 6)
        bulk("replace", ["skip", "replace", "replace", "omit", "skip", "skip", "skip"], 2, 0)
        copied = ["copy", "replace", "replace", "omit", "copy", "skip", "skip"]
        bulk("copy", copied, 2, 0)
        bulk("copy", copied, 0, 2)
        bulk("skip", skipped, 4, 2)
        # Individual edits remain usable on successive rows without snapping to column zero.
        for row, action in [(0, "copy"), (1, "replace"), (2, "replace")]:
            control = dialog.actions[items[row].key]
            control.setCurrentIndex(control.findData(action))
            application.processEvents()
            assert dialog.table.currentRow() == row and bar.value() == position
            assert control.currentData() == action
            assert dialog._status(row) in dialog.entry_status.toPlainText()
    finally:
        dialog.close()


def test_conflict_diagnostics_are_copyable(application, document):
    from isc.services.exporting import checked_destination

    source = document.path.parent / "own image.png"
    with pytest.raises(ValueError) as caught:
        checked_destination(source.parent, source.name, document)
    review = prepare_export(document)
    review.items[0].destination = source
    review.items[0].blockers = [str(caught.value)]
    dialog = ExportReviewDialog(review)
    dialog.show()
    application.processEvents()
    try:
        text = copy_all(dialog.guidance)
        assert str(source) in text and "assigned source" in text
        assert "one/large/1" in text and "Asset:" in text
        assert copy_all(dialog.destination_path) == str(source)
        assert "Blocked / omitted" in copy_all(dialog.entry_status)
    finally:
        dialog.close()


def test_corrected_output_has_clean_counts_and_green_status(application, document):
    from isc.core.models import ProcessingPreferences
    from isc.desktop.export_results import image_totals, report_rows
    from isc.services.exporting import execute_export

    source = document.path.parent / "own image.png"
    Image.new("RGB", (600, 900), "blue").save(source)
    document.project.output = replace(
        document.project.output,
        processing=ProcessingPreferences(active=True, resize="crop", width=210, height=330),
    )
    review = prepare_export(document)
    decisions = {i.key: "omit" if i.blockers else "copy" for i in review.items}
    result = execute_export(review, decisions, partial=True)
    totals = image_totals(review, result)
    assert totals.clean == 1 and totals.warning_count == totals.warning_images == 0
    rows = report_rows(review, result)
    assert ("Status: written — clean success", "success") in rows
    assert any("Source observation: Width 600" in text and tone == "neutral" for text, tone in rows)
    assert not any("Width 600" in text and tone == "warning" for text, tone in rows)


@pytest.mark.parametrize("policy", ["keep", "archive", "discard"])
def test_new_project_archive_and_saved_policy_preservation(application, document, policy):
    project = document.project
    assert project.web_original_retention == "archive"
    assert all(retention_policy(project, instance) == "archive" for instance in project.sets)
    assert all(not instance.overrides for instance in project.sets)
    project.web_original_retention = policy
    assert add_set(project, "later", project.templates[0].template.template_id).accepted
    assert project.sets[-1].overrides == {}
    assert retention_policy(project, project.sets[-1]) == policy
    project.sets[1].overrides["web_original_retention"] = "keep"
    saved = save_project(project, document.path)
    reopened = load_project(saved.path)
    assert reopened.project.web_original_retention == policy
    assert retention_policy(reopened.project, reopened.project.sets[0]) == policy
    assert retention_policy(reopened.project, reopened.project.sets[1]) == "keep"
    window = MainWindow(
        settings=QSettings(str(document.path.parent / "settings.ini"), QSettings.Format.IniFormat)
    )
    try:
        assert window.open_path(saved.path)
        assert window.retention.currentData() == policy
        assert window.new_project(document.path.parent / "new.json", "New archive default")
        assert window.retention.currentData() == "archive"
        assert load_project(window.document.path).project.web_original_retention == "archive"
    finally:
        window.dirty = False
        window.close()


@pytest.mark.parametrize("annotation", [None, 3, 6, 999])
def test_gui_open_save_preserves_project_annotation(application, document, annotation):
    from isc.services.projects import project_data

    document.project.project_schema_version = annotation
    saved = save_project(document.project, document.path)
    before = project_data(saved.project)
    window = MainWindow(
        settings=QSettings(str(document.path.parent / "annotation.ini"), QSettings.Format.IniFormat)
    )
    try:
        assert window.open_path(saved.path)
        assert window.document.project.project_schema_version == annotation
        assert window.save()
        assert project_data(load_project(saved.path).project) == before
    finally:
        window.dirty = False
        window.close()


def test_gui_defaults_omitted_retention_without_losing_project_data(application, document):
    from isc.services.projects import project_data

    data = project_data(document.project)
    data.pop("web_original_retention")
    data["project_schema_version"] = 3
    document.path.write_text(json.dumps(data), encoding="utf-8")
    window = MainWindow(
        settings=QSettings(str(document.path.parent / "defaults.ini"), QSettings.Format.IniFormat)
    )
    try:
        assert window.open_path(document.path)
        assert window.retention.currentData() == "archive"
        assert all(
            retention_policy(window.document.project, instance) == "archive"
            for instance in window.document.project.sets
        )
        assert window.save()
        assert project_data(load_project(document.path).project) == {
            **data,
            "web_original_retention": "archive",
        }
    finally:
        window.dirty = False
        window.close()


def test_gui_invalid_preference_reports_property_without_schema_dump(
    application, document, monkeypatch
):
    from isc.services.projects import project_data

    data = project_data(document.project)
    data["web_original_retention"] = "archvie"
    broken = document.path.parent / "invalid.json"
    broken.write_text(json.dumps(data), encoding="utf-8")
    window = MainWindow(
        settings=QSettings(str(document.path.parent / "errors.ini"), QSettings.Format.IniFormat)
    )
    messages = []
    monkeypatch.setattr(window, "_message", messages.append)
    try:
        assert window.open_path(document.path)
        current = window.document
        assert not window.open_path(broken)
        assert window.document is current
        assert "web_original_retention" in messages[-1] and "archvie" in messages[-1]
        assert "Failed validating" not in messages[-1] and "schema[" not in messages[-1]
    finally:
        window.dirty = False
        window.close()
