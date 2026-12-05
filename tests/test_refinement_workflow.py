"""Review/execution separation, explicit preview lifecycle and compact copyable UI."""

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
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from isc.core.models import (
    CropRect,
    FolderPolicy,
    PathReference,
    ProcessingPreferences,
    SlotId,
    SlotProcessing,
)
from isc.core.operations import add_set, change_folder, create_project, register_template
from isc.core.processing import effective_recipe, set_slot_processing
from isc.desktop.export_dialog import ExportReviewDialog
from isc.desktop.export_results import ExportResultsDialog, result_report
from isc.desktop.processing_dialog import FitPreview, ProcessingDialog, processing_jobs
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.exporting import (
    ExportItem,
    ExportOutcome,
    ExportResult,
    ExportReview,
    execute_export,
    prepare_export,
)
from isc.services.persistence import load_project, save_project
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
    project = create_project("focused", "Focused", PathReference("project", "output"))
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    source = tmp_path / "original.png"
    Image.new("RGBA", (200, 100), (210, 20, 30, 128)).save(source)
    path = tmp_path / "project.json"
    assign_local_image(project, path, SlotId("one", "portrait", 1), source)
    return save_project(project, path), source


def choices(review):
    return {
        i.key: "omit"
        if i.blockers
        else "replace"
        if i.existing in {"different", "unknown"}
        else "copy"
        for i in review.items
    }


def test_review_zero_geometry_encoding_or_render_and_selected_scope_isolation(
    document, monkeypatch
):
    import isc.services.exporting as exporting

    doc, source = document
    p = doc.project
    add_set(p, "two", p.sets[0].template_id)
    other = source.with_name("unrelated.png")
    Image.new("RGB", (5, 7), "green").save(other)
    assign_local_image(p, doc.path, SlotId("two", "portrait", 1), other)
    for instance in p.sets:
        change_folder(p, instance.id, FolderPolicy("root"))
    p.output = replace(
        p.output, processing=ProcessingPreferences(True, resize="crop", remove_background=True)
    )
    doc = save_project(p, doc.path)
    inspect = exporting.inspect_image
    seen = []

    def inspected(path, **kwargs):
        seen.append(path)
        return inspect(path, **kwargs)

    monkeypatch.setattr(exporting, "inspect_image", inspected)

    def forbidden(*a, **k):
        pytest.fail("pixel generation during review")

    monkeypatch.setattr(exporting.RENDERS, "render", forbidden)
    for name in ("resize", "thumbnail", "save", "crop"):
        monkeypatch.setattr(Image.Image, name, forbidden)
    review = prepare_export(doc, {"one"})
    assert seen == [source]
    assert all(i.slot.set_id == "one" for i in review.items)
    portrait = next(i for i in review.items if i.slot.image_type_id == "portrait")
    assert portrait.processed and portrait.output_digest is None and portrait.duplicate_claim
    assert not review.root.exists()


def test_processed_identity_unknown_single_generation_and_changed_target_safety(
    document, monkeypatch
):
    import isc.services.exporting as exporting
    from isc.services.processing import render_uncached

    doc, source = document
    doc.project.output = replace(
        doc.project.output,
        processing=ProcessingPreferences(True, resize="fit", width=50, height=50),
    )
    doc = save_project(doc.project, doc.path)
    calls = []

    def render(*args, **kwargs):
        calls.append(args[1])
        return render_uncached(*args, **kwargs)

    monkeypatch.setattr(exporting.RENDERS, "render", render)
    first = prepare_export(doc)
    assert not calls
    result = execute_export(first, choices(first), partial=True)
    assert len(calls) == 1 and result.outcomes[-1].status in {"written", "omitted"}
    target = next(i.destination for i in first.items if i.destination)
    state = target.stat()
    second = prepare_export(result.document)
    item = next(i for i in second.items if i.destination)
    assert item.existing == "unknown" and item.output_digest is None and len(calls) == 1
    repeated = execute_export(second, choices(second), partial=True)
    assert any(o.status == "identical" for o in repeated.outcomes) and len(calls) == 2
    assert target.stat().st_mtime_ns == state.st_mtime_ns
    stale = prepare_export(repeated.document)
    target.write_bytes(b"changed after review")
    failed = execute_export(stale, choices(stale), partial=True)
    assert any("changed since review" in o.message for o in failed.outcomes)
    assert target.read_bytes() == b"changed after review" and len(calls) == 2
    reviewed = prepare_export(repeated.document)
    refused = execute_export(reviewed, {i.key: "copy" for i in reviewed.items}, partial=True)
    assert any("explicit replacement" in o.message for o in refused.outcomes)
    assert target.read_bytes() == b"changed after review" and len(calls) == 3


def test_scope_progress_counts_skips_omissions_and_cancellation(document):
    doc, _ = document
    review = prepare_export(doc)
    updates = []
    decisions = {i.key: "omit" if i.blockers else "skip" for i in review.items}
    result = execute_export(
        review, decisions, partial=True, progress=lambda n, text: updates.append((n, text))
    )
    assert len([o for o in result.outcomes if not o.key.endswith("/_original")]) == len(
        review.items
    )
    for index in range(1, len(review.items) + 1):
        assert any(f"Exporting image {index}/{len(review.items)}" in text for _, text in updates)
    assert updates[-1][0] == 100 and not review.root.exists()
    cancel = Event()
    cancel.set()
    result = execute_export(review, choices(review), partial=True, cancel=cancel)
    assert all(o.status == "cancelled" for o in result.outcomes)


@pytest.mark.parametrize("accept", [False, True])
def test_dialog_close_never_waits_for_running_preview_and_late_delivery_is_safe(
    application, document, monkeypatch, accept
):
    import isc.desktop.processing_dialog as desktop

    doc, source = document
    before = project_data(doc.project)
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source)
    wait(lambda: dialog.canvas.isEnabled())
    entered = Event()
    release = Event()
    real = desktop.preview_output

    def blocked(*args, **kwargs):
        entered.set()
        release.wait(8)
        return real(*args, **kwargs)

    monkeypatch.setattr(desktop, "preview_output", blocked)
    dialog.canvas.crop = CropRect(0.1, 0.1, 0.7, 0.7)
    dialog.use_crop.setChecked(True)
    dialog.request_preview()
    wait(entered.is_set)
    start = time.monotonic()
    dialog._accept() if accept else dialog.reject()
    assert time.monotonic() - start < 0.3
    assert dialog.result() == (
        QDialog.DialogCode.Accepted if accept else QDialog.DialogCode.Rejected
    )
    dialog.deleteLater()
    application.processEvents()
    assert project_data(doc.project) == before
    assert processing_jobs().tasks
    release.set()
    wait(lambda: not processing_jobs().tasks)
    application.processEvents()  # Queued late delivery cannot touch a deleted dialog.


def test_explicit_preview_stale_cached_and_whole_output_fit(application, document, monkeypatch):
    import isc.desktop.processing_dialog as desktop

    doc, source = document
    real = desktop.preview_output
    calls = []

    def counted(*a, **k):
        calls.append(a[1])
        return real(*a, **k)

    monkeypatch.setattr(desktop, "preview_output", counted)
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source)
    wait(lambda: dialog.canvas.isEnabled())
    assert not calls and dialog.output_state == "Original"
    dialog.canvas.crop = CropRect(0.1, 0.1, 0.7, 0.7)
    dialog.use_crop.setChecked(True)
    QTest.qWait(300)
    assert not calls and dialog.output_state == "Stale output"
    dialog.request_preview()
    wait(lambda: dialog.output_state == "Current output")
    assert len(calls) == 1
    saved = save_project(dialog.project, doc.path)
    dialog.reject()
    other = ProcessingDialog(saved, SlotId("one", "portrait", 1), source)
    assert other.output_state == "Current output" and len(calls) == 1
    other.reject()
    display = FitPreview()
    display.resize(400, 300)
    display.show()
    pixmap = QPixmap(100, 1000)
    pixmap.fill(Qt.GlobalColor.red)
    display.set_source_pixmap(pixmap)
    application.processEvents()
    result = display.pixmap()
    assert result.height() <= display.contentsRect().height()
    assert result.width() <= display.contentsRect().width()
    assert result.height() / result.width() == pytest.approx(10, rel=0.04)
    display.close()


def test_removal_inheritance_explicit_disabled_omissions_and_roundtrip(document):
    doc, _ = document
    p = doc.project
    s = p.sets[0]
    t = p.templates[0].template.image_types[0]

    def resolve():
        return effective_recipe(p, s, t, 1)

    p.output = replace(p.output, processing=ProcessingPreferences(True, remove_background=True))
    assert resolve().remove_background and not s.slot_processing
    s.overrides["processing"] = {"active": True, "remove_background": False}
    assert not resolve().remove_background
    s.overrides["image_types"] = {
        "portrait": {"processing": {"active": True, "remove_background": True}}
    }
    assert resolve().remove_background
    set_slot_processing(s, SlotProcessing("portrait", 1, remove_background=False))
    assert not resolve().remove_background
    reopened = load_project(save_project(p, doc.path).path).project
    assert project_data(reopened) == project_data(p)
    set_slot_processing(s, SlotProcessing("portrait", 1))
    assert resolve().remove_background
    assert "remove_background" not in project_data(p)["sets"][0]["slot_processing"][0]


def copy_all(widget):
    widget.setFocus()
    QTest.keyClick(widget, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(widget, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    QApplication.processEvents()
    return QApplication.clipboard().text()


def test_bulk_mixed_eligibility_copyable_guidance_and_results(application, document):
    doc, source = document
    root = doc.path.parent / "output"
    items = [
        ExportItem(SlotId("one", "portrait", n), None, source, root / f"{n}.png", f"{n}.png")
        for n in range(5)
    ]
    items[1].existing = "unknown"
    items[1].processed = True
    items[2].existing = "different"
    items[3].blockers = ["Missing source"]
    items[4].destination = items[0].destination
    items[4].duplicate_claim = True
    items[0].warnings = ["long copyable guidance " * 200]
    review = ExportReview(doc, root, items, None)
    dialog = ExportReviewDialog(review)
    dialog.show()
    application.processEvents()
    dialog.table.setCurrentCell(0, 0)
    dialog._apply_all()
    assert dialog.decisions()[items[0].key] == "copy"
    assert dialog.decisions()[items[1].key] == "review"
    assert dialog.decisions()[items[3].key] == "omit"
    assert dialog.decisions()[items[4].key] == "review"
    assert items[0].warnings[0] in copy_all(dialog.guidance)
    dialog.actions[items[0].key].setCurrentIndex(dialog.actions[items[0].key].findData("skip"))
    dialog._apply_all()
    assert all(dialog.decisions()[i.key] == "skip" for i in items if not i.blockers)
    assert dialog.partial.isChecked()
    dialog.reject()
    outcomes = [
        ExportOutcome(i.key, "failed", str(i.destination), "diagnostic " * 300) for i in items
    ]
    outcomes.append(
        ExportOutcome(
            items[0].key + "/_original", "failed", str(root / "_originals/a.png"), "archive error"
        )
    )
    result = ExportResult(outcomes, doc, ["retention diagnostic"])
    report = ExportResultsDialog(review, result)
    report.show()
    application.processEvents()
    text = copy_all(report.report)
    assert text == result_report(review, result)
    assert "Image 5/5" in text and "Original archives / retention" in text
    assert "retention diagnostic" in text and "archive error" in text
    assert "diagnostic " * 300 in text and str(items[0].destination) in text
    report.reject()


def test_plus_and_reduction_track_default_vs_equal_edited_values_after_reopen(
    application, document, monkeypatch
):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QMessageBox, QToolButton

    from isc.core.operations import update_manual_value
    from isc.desktop.window import MainWindow

    doc, _ = document
    window = MainWindow(
        settings=QSettings(str(doc.path.parent / "prefs.ini"), QSettings.Format.IniFormat)
    )
    messages = []
    monkeypatch.setattr(window, "_message", messages.append)
    window.set_document(doc)
    window.show()
    application.processEvents()
    try:
        button = window.findChild(QToolButton, "add-slot-badge")
        assert button and button.isEnabled()
        button.click()
        QTest.qWait(20)
        instance = window.document.project.sets[0]
        slot = SlotId(instance.id, "badge", 1)
        assert slot in window.slot_cards
        value = next(v for v in instance.manual_values if v.image_type_id == "badge")
        assert value.value == "01" and value.generated is True
        monkeypatch.setattr(
            QMessageBox,
            "question",
            lambda *a: pytest.fail("untouched default needs no confirmation"),
        )
        window._count_changed("badge", 0)
        assert slot not in window.slot_cards
        window._add_slot("badge")
        update_manual_value(
            window.document.project, slot, "01"
        )  # Equal value is still an explicit edit.
        saved = save_project(window.document.project, doc.path)
        reopened = load_project(saved.path)
        window.set_document(reopened)
        questions = []
        monkeypatch.setattr(
            QMessageBox,
            "question",
            lambda *a: questions.append(a[2]) or QMessageBox.StandardButton.No,
        )
        before = project_data(window.document.project)
        window._count_changed("badge", 0)
        assert project_data(window.document.project) == before and "badge/1" in questions[-1]
        monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
        window._count_changed("badge", 0)
        assert slot not in window.slot_cards and not source_deleted(
            window.document.project, doc.path
        )
        maximum = next(
            t.cardinality.maximum
            for t in doc.project.templates[0].template.image_types
            if t.id == "badge"
        )
        window._count_changed("badge", maximum)
        QTest.qWait(20)
        button = window.findChild(QToolButton, "add-slot-badge")
        assert not button.isEnabled()
    finally:
        window.dirty = False
        window.close()


def source_deleted(project, path):
    from isc.services.persistence import reference_path

    return any(not reference_path(a.reference, path).exists() for a in project.assets)


def test_original_remains_independent_when_removal_settings_change_during_load(
    application, document, monkeypatch
):
    import isc.desktop.processing_dialog as desktop

    doc, source = document
    entered = Event()
    release = Event()
    real = desktop.original_preview
    calls = []

    def delayed(*a, **k):
        calls.append(a[0])
        entered.set()
        release.wait(5)
        return real(*a, **k)

    monkeypatch.setattr(desktop, "original_preview", delayed)
    monkeypatch.setattr(
        desktop, "preview_output", lambda *a, **k: pytest.fail("implicit processed preview")
    )
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), source)
    wait(entered.is_set)
    dialog.remove_background.setChecked(True)
    release.set()
    wait(lambda: dialog.canvas.isEnabled())
    assert calls == [source]
    assert dialog.recipe().remove_background and dialog.output_state == "Stale output"
    dialog.reject()


def test_installed_model_button_reports_ready_without_download_or_confirmation(
    application, document, monkeypatch
):
    import importlib.util

    from PySide6.QtWidgets import QMessageBox

    import isc.desktop.processing_dialog as desktop

    doc, _ = document
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object())
    monkeypatch.setattr(desktop, "verified_model", lambda *a: ("controlled verified fingerprint",))
    monkeypatch.setattr(
        desktop, "download_model", lambda *a, **k: pytest.fail("already installed download")
    )
    monkeypatch.setattr(QMessageBox, "question", lambda *a: pytest.fail("already installed prompt"))
    dialog = ProcessingDialog(doc, SlotId("one", "portrait", 1), None)
    dialog._prepare_model()
    wait(lambda: "Already installed and ready" in dialog.status.text())
    dialog.reject()


def test_count_confirmation_rejects_replaced_instance_data(application, document, monkeypatch):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QMessageBox

    from isc.core.operations import update_manual_value
    from isc.desktop.window import MainWindow

    doc, source = document
    window = MainWindow(
        settings=QSettings(str(doc.path.parent / "stale.ini"), QSettings.Format.IniFormat)
    )
    messages = []
    monkeypatch.setattr(window, "_message", messages.append)
    window.set_document(doc)
    try:
        window._add_slot("badge")
        slot = SlotId("one", "badge", 1)
        update_manual_value(window.document.project, slot, "edited")

        def changed(*args):
            assign_local_image(
                window.document.project, doc.path, slot, source
            )  # Replaces instances.
            return QMessageBox.StandardButton.Yes

        monkeypatch.setattr(QMessageBox, "question", changed)
        window._count_changed("badge", 0)
        instance = window.document.project.sets[0]
        assert instance.repeat_counts["badge"] == 1
        assert any(a.image_type_id == "badge" for a in instance.assignments)
        assert any("changed during confirmation" in m for m in messages)
        assert source.exists()
    finally:
        window.dirty = False
        window.close()
