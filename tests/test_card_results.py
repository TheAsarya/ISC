"""Card-state actions and literal, structured export reporting under Qt."""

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
from PySide6.QtWidgets import QApplication, QMessageBox

from isc.core.models import CropRect, PathReference, SlotId, SlotProcessing
from isc.core.operations import add_set, create_project, register_template, update_manual_value
from isc.core.processing import set_slot_processing
from isc.desktop.export_results import (
    COLORS,
    ExportResultsDialog,
    image_summary,
    image_totals,
    result_report,
)
from isc.desktop.window import MainWindow
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.exporting import ExportItem, ExportOutcome, ExportResult, ExportReview
from isc.services.persistence import ProjectDocument, load_project, save_project
from isc.services.projects import parse_template, project_data


@pytest.fixture(scope="session")
def application():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(application, tmp_path):
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    template = replace(
        template,
        image_types=tuple(
            replace(
                t,
                cardinality=replace(
                    t.cardinality, index_origin=5, minimum=2, default_count=3, maximum=4
                ),
            )
            if t.id == "expression"
            else t
            for t in template.image_types
        ),
    )
    project = create_project("cards", "Cards", PathReference("project", "output"))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    source = tmp_path / "source.png"
    Image.new("RGBA", (400, 200), (80, 140, 200, 128)).save(source)
    path = tmp_path / "project.json"
    assign_local_image(project, path, SlotId("one", "portrait", 1), source)
    assign_local_image(project, path, SlotId("one", "expression", 5), source)
    doc = save_project(project, path)
    main = MainWindow(settings=QSettings(str(tmp_path / "prefs.ini"), QSettings.Format.IniFormat))
    main.set_document(doc)
    main.show()
    end = time.monotonic() + 10
    while main._jobs and time.monotonic() < end:
        QTest.qWait(20)
    assert not main._jobs
    main.source_timer.stop()
    application.processEvents()
    yield main, source
    main.dirty = False
    main.close()
    main.deleteLater()
    application.processEvents()


def forbid_work(monkeypatch, main):
    import isc.desktop.processing_dialog as desktop
    import isc.services.processing as processing

    def forbidden(*a, **k):
        pytest.fail("Card display/action requested expensive image work")

    monkeypatch.setattr(processing.RENDERS, "render", forbidden)
    monkeypatch.setattr(processing.REMOVER, "remove", forbidden)
    monkeypatch.setattr(desktop, "preview_output", forbidden)
    monkeypatch.setattr(main, "_request_inspection", forbidden)
    monkeypatch.setattr(main, "refresh_sources", forbidden)


def test_saved_manual_crop_badge_updates_in_both_layouts_without_preview(
    window, monkeypatch, application
):
    main, source = window
    forbid_work(monkeypatch, main)
    slot = SlotId("one", "portrait", 1)
    instance = main.document.project.sets[0]
    instance.overrides["processing"] = {"active": True, "resize": "crop"}
    main.update_feedback()
    assert not main.slot_cards[slot].crop_indicator.isVisible()
    for mode in (0, 1):
        main.workspace_mode.setCurrentIndex(mode)
        set_slot_processing(instance, SlotProcessing("portrait", 1, CropRect(0.25, 0, 0.5, 1)))
        main.update_feedback()
        application.processEvents()
        card = main.slot_cards[slot]
        assert card.crop_indicator.isVisible()
        assert card.crop_indicator.toolTip() == "Manual crop configured — Hide crop rectangle"
        assert not card.crop_indicator.icon().isNull()
        assert "manually cropped" in card.processing_info.text()
        set_slot_processing(instance, SlotProcessing("portrait", 1))
        main.update_feedback()
        assert not card.crop_indicator.isVisible()
    set_slot_processing(instance, SlotProcessing("portrait", 1, CropRect(0.25, 0, 0.5, 1)))
    reopened = load_project(save_project(main.document.project, main.document.path).path)
    main.document = reopened
    main.inspections.clear()
    main._render_slots()
    application.processEvents()
    assert main.slot_cards[slot].crop_indicator.isVisible()
    main.update_feedback()
    assert main.slot_cards[slot].crop_indicator.isVisible()  # No inspection or preview needed.
    assert source.exists()


def test_processing_status_refreshes_without_inspection_or_render(window, monkeypatch):
    main, _ = window
    forbid_work(monkeypatch, main)
    instance = main.document.project.sets[0]
    card = main.slot_cards[SlotId("one", "portrait", 1)]
    for mode, warning in (("fit", True), ("crop", False), ("pad", False)):
        instance.overrides["processing"] = {"active": True, "resize": mode}
        main.update_feedback()
        assert bool("Predicted height" in card.feedback.text()) == warning
        assert mode in card.processing_info.text()
        assert "Oriented source: 400×200" in card.status_details.text()
    instance.overrides["processing"] = {
        "active": True,
        "resize": "crop",
        "width": 1000,
        "height": 1000,
    }
    main.update_feedback()
    assert "Upscaling is disabled" in card.feedback.text()
    assert "Predicted width 200" in card.feedback.text()


def test_clear_occupied_then_remove_only_empty_last_above_minimum(window, monkeypatch, application):
    main, source = window
    forbid_work(monkeypatch, main)
    before = source.read_bytes()
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    first = SlotId("one", "expression", 5)
    last = SlotId("one", "expression", 7)
    assert "Clear assignment" in main.slot_cards[first].clear_button.accessibleName()
    main.slot_cards[first].clear_button.click()
    assert main._assignment(first) is None and first in main.slot_cards and last in main.slot_cards
    assert not main.slot_cards[first].clear_button.isEnabled()
    assert "Remove slot" in main.slot_cards[last].clear_button.accessibleName()
    retained = project_data(main.document.project)["sets"][0]
    for mode in (0, 1):
        main.workspace_mode.setCurrentIndex(mode)
        assert main.slot_cards[last].clear_button.isEnabled()
    main.slot_cards[last].clear_button.click()
    application.processEvents()
    assert last not in main.slot_cards and first in main.slot_cards
    assert not main.slot_cards[SlotId("one", "expression", 6)].clear_button.isEnabled()
    assert source.read_bytes() == before
    after = project_data(main.document.project)["sets"][0]
    retained["repeat_counts"] = after["repeat_counts"]
    assert retained == after


def test_empty_slot_generated_defaults_vs_edited_processing_cancel_and_confirm(window, monkeypatch):
    main, source = window
    forbid_work(monkeypatch, main)
    main._add_slot("badge")
    slot = SlotId("one", "badge", 1)
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *a: pytest.fail("Untouched default requires no confirmation"),
    )
    main.slot_cards[slot].clear_button.click()
    assert slot not in main.slot_cards
    main._add_slot("badge")
    update_manual_value(main.document.project, slot, "99")
    set_slot_processing(
        main.document.project.sets[0], SlotProcessing("badge", 1, CropRect(0, 0, 0.5, 1))
    )
    main.update_feedback()
    questions = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: questions.append(a[2]) or QMessageBox.StandardButton.No
    )
    before = project_data(main.document.project)
    main.slot_cards[slot].clear_button.click()
    assert project_data(main.document.project) == before
    assert "identifier='99'" in questions[-1] and "processing=" in questions[-1]
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    main.slot_cards[slot].clear_button.click()
    assert slot not in main.slot_cards and source.exists()
    instance = main.document.project.sets[0]
    assert not [v for v in instance.manual_values or () if v.image_type_id == "badge"]
    assert not [v for v in instance.slot_processing or () if v.image_type_id == "badge"]


def result_fixture(tmp_path):
    project = create_project("results", "Results", PathReference("project", "output"))
    document = ProjectDocument(project, tmp_path / "report.json")
    statuses = [
        "written",
        "written",
        "identical",
        "identical",
        "skipped",
        "omitted",
        "failed",
        "cancelled",
    ]
    items = [
        ExportItem(
            SlotId("one", "portrait", i),
            None,
            tmp_path / "<source>.png",
            tmp_path / f"<output-{i}>.png",
            f"<output-{i}>.png",
        )
        for i in range(len(statuses))
    ]
    items[1].warnings = ["Nonfatal metadata warning"]
    items[3].warnings = ["Advisory A", "Advisory B", "Advisory A"]
    items[0].information = ["Routine processing information <literal>"]
    items[0].output_description = "PNG 128×128; resize crop"
    review = ExportReview(document, tmp_path, items, None)
    result = ExportResult(
        [
            ExportOutcome(item.key, status, str(item.destination), "diagnostic <literal> & text")
            for item, status in zip(items, statuses, strict=True)
        ],
        document,
    )
    return review, result


def test_summary_counts_reviewed_images_once_and_separates_auxiliary_failures(tmp_path):
    review, result = result_fixture(tmp_path)
    result.outcomes += [
        ExportOutcome(review.items[0].key + "/_original", "written", "archive.png"),
        ExportOutcome(review.items[2].key + "/_original", "failed", "broken.png", "Archive error"),
    ]
    result.retention_errors = ["References could not be saved; originals retained"]
    totals = image_totals(review, result)
    assert (
        totals.reviewed,
        totals.without_errors,
        totals.clean,
        totals.warning_images,
        totals.warning_count,
    ) == (8, 4, 2, 2, 3)
    text = result_report(review, result)
    assert text.startswith("4 of 8 images processed without errors.")
    assert "Newly exported: 2; verified identical: 2" in text
    assert "successes with warnings: 2 (3 warnings)" in text
    assert "Partial / incomplete" in text and "Archive/retention errors" in text
    assert "Archive error" in text and result.retention_errors[0] in text
    result.outcomes = []
    assert image_summary(review, result).startswith("0 of 8")
    assert "not reported: 8" in image_summary(review, result)


def test_export_result_styles_only_status_and_messages_and_copies_literal_text(
    application, tmp_path
):
    review, result = result_fixture(tmp_path)
    result.retention_errors = ["Retention failed <&>"]
    dialog = ExportResultsDialog(review, result)
    dialog.show()
    application.processEvents()
    try:
        for text, tone in [
            ("Status: written — clean success", "success"),
            ("Status: written — success with warnings", "warning"),
            ("Status: failed", "error"),
            ("Status: skipped", "neutral"),
            ("Processing: PNG 128×128; resize crop", "neutral"),
            ("Information: Routine processing information <literal>", "neutral"),
            ("Retention failed <&>", "error"),
        ]:
            cursor = dialog.report.document().find(text)
            assert not cursor.isNull()
            assert cursor.charFormat().foreground().color().name() == COLORS[tone]
        dialog.report.setFocus()
        QTest.keyClick(dialog.report, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(dialog.report, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        assert QApplication.clipboard().text() == result_report(review, result)
        assert "<output-0>.png" in dialog.report.toPlainText()
        assert "\ufffc" not in dialog.report.toPlainText()
        dialog.resize(600, 400)
        application.processEvents()
        assert dialog.report.verticalScrollBar().maximum() > 0
    finally:
        dialog.reject()


def test_card_metadata_status_and_expanded_details_do_not_overlap_preview(window, application):
    main, _ = window
    for mode in (0, 1):
        main.workspace_mode.setCurrentIndex(mode)
        card = main.slot_cards[SlotId("one", "portrait", 1)]
        card.status_details_button.setChecked(True)
        QTest.qWait(40)
        application.processEvents()
        assert card.preview.geometry().bottom() < card.source.geometry().top()
        assert card.source.geometry().bottom() < card.destination.geometry().top()
        assert card.destination.geometry().bottom() < card.feedback.geometry().top()
        assert card.status_details.geometry().bottom() < card.height()
        assert main.grid_widget.minimumHeight() >= main.grid.minimumSize().height()


@pytest.mark.parametrize("status", ["written", "identical"])
@pytest.mark.parametrize("warning", [False, True])
def test_complete_success_summary_preserves_explicit_warning_count(tmp_path, status, warning):
    review, result = result_fixture(tmp_path)
    review.items = review.items[:1]
    review.items[0].warnings = ["Nonfatal warning"] if warning else []
    result.outcomes = [ExportOutcome(review.items[0].key, status, str(review.items[0].destination))]
    summary = image_summary(review, result)
    assert summary.startswith("1 of 1 images processed without errors.")
    assert "Complete." in summary
    totals = image_totals(review, result)
    assert totals.clean == int(not warning) and totals.warning_count == int(warning)
    result.outcomes.append(
        ExportOutcome(
            review.items[0].key + "/_original", "failed", "archive.png", "archive failure"
        )
    )
    assert "Partial / incomplete" in image_summary(review, result)
    assert "archive failure" in result_report(review, result)


def test_card_crop_outline_defaults_on_toggles_without_work_or_data_changes(
    window, monkeypatch, application
):
    main, _ = window
    slot = SlotId("one", "portrait", 1)
    crop = CropRect(0.25, 0.1, 0.5, 0.7)
    set_slot_processing(main.document.project.sets[0], SlotProcessing("portrait", 1, crop))
    main.update_feedback()
    forbid_work(monkeypatch, main)
    card = main.slot_cards[slot]
    before = project_data(main.document.project)
    dirty = main.dirty
    pixels = card.preview.pixmap().toImage()
    original_key = card.preview.pixmap().cacheKey()
    assert card.crop_indicator.isChecked() and card.preview.show_crop
    rect = card.preview.crop_rect()
    image = card.preview.image_rect()
    assert rect.x() == pytest.approx(image.x() + image.width() * 0.25)
    assert rect.y() == pytest.approx(image.y() + image.height() * 0.1)
    assert rect.width() == pytest.approx(image.width() * 0.5)
    card.preview.grab()  # Exercise the actual overlay painting.
    card.crop_indicator.click()
    assert card.preview.pixmap().cacheKey() == original_key
    assert not card.preview.show_crop and "Show crop rectangle" in card.crop_indicator.toolTip()
    for mode in (0, 1, 0):
        main.workspace_mode.setCurrentIndex(mode)
        main.update_feedback()
        main.resize(1000 + mode * 200, 750)
        QTest.qWait(20)
        assert not card.preview.show_crop and not card.crop_indicator.isChecked()
    card.crop_indicator.click()
    assert card.preview.show_crop and card.preview.manual_crop == crop
    assert card.preview.pixmap().toImage() == pixels
    assert project_data(main.document.project) == before and main.dirty == dirty
    set_slot_processing(main.document.project.sets[0], SlotProcessing("portrait", 1))
    main.update_feedback()
    assert not card.crop_indicator.isVisible() and not card.preview.show_crop
    set_slot_processing(main.document.project.sets[0], SlotProcessing("portrait", 1, crop))
    main.update_feedback()
    assert card.crop_indicator.isChecked() and card.preview.show_crop


@pytest.mark.parametrize("size", [(240, 120), (120, 240), (180, 180)])
def test_crop_outline_uses_actual_centered_thumbnail_and_device_pixels(application, size):
    from PySide6.QtGui import QPixmap

    from isc.desktop.slots import CardPreview

    preview = CardPreview()
    preview.resize(340, 300)
    pixmap = QPixmap(*size)
    pixmap.fill(Qt.GlobalColor.blue)
    pixmap.setDevicePixelRatio(2)
    preview.setPixmap(pixmap)
    preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
    preview.manual_crop = CropRect(0.2, 0.3, 0.4, 0.5)
    preview.show_crop = True
    preview.show()
    application.processEvents()
    image = preview.image_rect()
    assert image.width() == size[0] / 2 and image.height() == size[1] / 2
    rect = preview.crop_rect()
    assert rect.width() == image.width() * 0.4 and rect.height() == image.height() * 0.5
    before = preview.grab().toImage()
    preview.show_crop = False
    preview.update()
    after = preview.grab().toImage()
    assert before != after
    preview.clear()
    assert preview.crop_rect().isEmpty()
    preview.close()
