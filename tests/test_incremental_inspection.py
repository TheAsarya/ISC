"""Incremental inspection and reviewed-export lifecycle, with real generated local sources."""

import os
import time
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PIL")
pytest.importorskip("PySide6")
from PIL import Image
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from isc.core.models import PathReference, SlotId
from isc.core.operations import add_set, assign_asset, create_project, register_template
from isc.desktop.window import MainWindow
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.exporting import prepare_export
from isc.services.persistence import save_project
from isc.services.projects import parse_template
from isc.services.thumbnails import PreviewCache
from isc.services.web_import import WebInput, prepare_web_import


@pytest.fixture(scope="session")
def application():
    return QApplication.instance() or QApplication([])


def wait(predicate, timeout=15):
    deadline = time.monotonic() + timeout
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


@pytest.fixture
def document(tmp_path):
    project = create_project("incremental", "Incremental", PathReference("project", "output"))
    template = parse_template(load_document(Path("examples/synthetic_pack.toml")))
    register_template(project, template)
    add_set(project, "one", template.template_id)
    add_set(project, "two", template.template_id)
    source = tmp_path / "source.png"
    Image.new("RGBA", (31, 23), (20, 100, 200, 190)).save(source)
    path = tmp_path / "project.json"
    assign_local_image(project, path, SlotId("one", "portrait", 1), source)
    original = project.assets[0]
    alias = replace(original, id="shared-reference")
    project.assets.append(alias)
    assign_asset(project, SlotId("two", "portrait", 1), alias.id)
    return save_project(project, path), source


@pytest.fixture
def window(application, tmp_path):
    main = MainWindow(settings=QSettings(str(tmp_path / "preferences.ini"), QSettings.IniFormat))
    main.source_timer.stop()
    yield main
    main.source_timer.stop()
    main.dirty = False
    main.close()
    main.deleteLater()
    application.processEvents()


def test_shared_pending_and_unchanged_results_survive_save(window, document, monkeypatch):
    from isc.services import thumbnails

    doc, source = document
    entered, release = Event(), Event()
    real = thumbnails.inspect_image
    calls = []

    def inspect(*args, **kwargs):
        calls.append(args[0])
        entered.set()
        assert release.wait(5)
        return real(*args, **kwargs)

    monkeypatch.setattr(thumbnails, "inspect_image", inspect)
    window.set_document(doc)
    try:
        wait(entered.is_set)
        assert len(window._jobs) == 1 and len(window._requests) == 2
        generation = window._generation
        for _ in range(5):
            window.refresh_sources()
        assert len(window._jobs) == 1
    finally:
        release.set()
    wait(lambda: not window._requests)
    assert len(calls) == 1 and len(window.inspections) == 2
    before = dict(window.inspections)
    key = window.slot_cards[SlotId("one", "portrait", 1)].preview.pixmap().cacheKey()
    assert window.save()
    window.refresh_sources()
    window._check_changed_sources()
    assert window.inspections == before and window._generation == generation
    assert len(calls) == 1 and not window._requests
    assert window.slot_cards[SlotId("one", "portrait", 1)].preview.pixmap().cacheKey() != 0
    assert key != 0 and source.exists()
    # Genuine external change is inspected once, shared by both asset IDs.
    Image.new("RGBA", (41, 27), "red").save(source)
    window._check_changed_sources()
    wait(lambda: not window._requests)
    assert len(calls) == 2 and all(r.width == 41 for r in window.inspections.values())


def test_evicted_thumbnail_keeps_known_metadata_and_reload_only(tmp_path, monkeypatch):
    from isc.services import thumbnails

    path = tmp_path / "large.png"
    Image.new("RGB", (80, 90), "blue").save(path)
    real, calls = thumbnails.inspect_image, []
    monkeypatch.setattr(
        thumbnails, "inspect_image", lambda *a, **k: calls.append(a[0]) or real(*a, **k)
    )
    cache = PreviewCache(maximum_bytes=1)
    first = cache.get(path)
    assert cache.peek(first.inspection.signature) is None
    second = cache.get(path)
    assert second.inspection is first.inspection and second.png and len(calls) == 1
    metadata_only = cache.get(path, preview=False)
    assert metadata_only.inspection is first.inspection and len(calls) == 1


def test_export_preparation_reuses_metadata_but_rechecks_content(document, monkeypatch):
    from isc.services import exporting

    doc, source = document
    cache = PreviewCache()
    result = cache.get(source).inspection
    monkeypatch.setattr(exporting, "inspect_image", lambda *a, **k: pytest.fail("reinspection"))
    inspections = {a.id: result for a in doc.project.assets}
    review = prepare_export(doc, inspections=inspections)
    assert len([i for i in review.items if i.source]) == 2
    assert all(i.source_state.digest for i in review.items if i.source_state)


def test_review_does_not_discard_pending_results_or_refresh_on_cancel(
    window, document, monkeypatch
):
    from isc.desktop import window as desktop
    from isc.services import thumbnails

    entered, release = Event(), Event()
    real, calls = thumbnails.inspect_image, []

    def inspect(*a, **k):
        calls.append(a[0])
        entered.set()
        assert release.wait(5)
        return real(*a, **k)

    monkeypatch.setattr(thumbnails, "inspect_image", inspect)
    window.set_document(document[0])
    wait(entered.is_set)
    generation, request = window._generation, dict(window._requests)

    def review(dialog):
        wait(lambda: not window._requests)
        assert not window.actions_by_name["New project…"].isEnabled()
        return QDialog.Rejected

    monkeypatch.setattr(desktop.ExportReviewDialog, "exec", review)
    QTimer.singleShot(100, release.set)
    window.export_dialog()
    assert window._exclusive_operation and window._generation == generation
    assert window._requests == request
    wait(lambda: not window._exclusive_operation)
    assert len(window.inspections) == 2 and len(calls) == 1
    window._check_changed_sources()
    assert not window._requests and len(calls) == 1


def test_retention_reinspects_only_affected_reference(window, document, monkeypatch):
    from isc.desktop import window as desktop
    from isc.services import thumbnails

    doc, source = document
    web = prepare_web_import(
        doc.project, doc.path, WebInput(payload=source.read_bytes(), original_name="web.png")
    )
    doc.project.assets.append(web.asset)
    assign_asset(doc.project, SlotId("two", "portrait", 1), web.asset.id)
    doc.project.web_original_retention = "discard"
    window.set_document(doc)
    wait(lambda: not window._requests)
    first_id = doc.project.sets[0].assignments[0].asset_id
    before = window.inspections[first_id]
    generation = window._generation
    real, calls = thumbnails.inspect_image, []
    monkeypatch.setattr(
        thumbnails, "inspect_image", lambda *a, **k: calls.append(a[0]) or real(*a, **k)
    )

    class Review:
        def __init__(self, review, *args):
            self.review = review
            self.policy = SimpleNamespace(currentData=lambda: "review")
            self.partial = SimpleNamespace(isChecked=lambda: True)

        def exec(self):
            return QDialog.Accepted

        def decisions(self):
            return {i.key: "copy" if not i.blockers else "omit" for i in self.review.items}

    monkeypatch.setattr(desktop, "ExportReviewDialog", Review)
    monkeypatch.setattr(desktop.ExportResultsDialog, "exec", lambda *a: QDialog.Accepted)
    window.export_dialog()
    wait(lambda: not window._exclusive_operation and not window._requests, timeout=45)
    assert window._generation == generation and window.inspections[first_id] is before
    assert len(calls) == 1 and source.read_bytes()
