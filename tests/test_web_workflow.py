"""Controlled HTTP, byte-preserving export, publication safety and per-assignment retention."""

import io
import os
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

if os.environ.get("ISC_REQUIRE_RUNTIME_TESTS") != "1":
    pytest.importorskip("PIL", reason="Imaging extra required for export inspection")
from PIL import Image

from isc.core.models import PathReference, SlotId
from isc.core.operations import add_set, assign_asset, create_project, register_template
from isc.services.assets import assign_local_image
from isc.services.contracts import load_document
from isc.services.exporting import execute_export, prepare_export
from isc.services.persistence import load_project, reference_path, save_project
from isc.services.projects import parse_template, project_data
from isc.services.web_import import Cancelled, WebInput, download_image, prepare_web_import


@pytest.fixture
def png():
    buffer = io.BytesIO()
    Image.new("RGBA", (32, 24), "red").save(buffer, "PNG")
    return buffer.getvalue() + b"ISC synthetic trailing bytes preserved"


@pytest.fixture
def http_images(png):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/fail":
                self.send_error(404)
                return
            payload = b"<html>not an image</html>" if self.path == "/page" else png
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Content-Disposition", 'inline; filename="image.png"')
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()
    worker.join()


@pytest.fixture
def document(tmp_path):
    data = load_document(Path(__file__).resolve().parents[1] / "examples/synthetic_pack.toml")
    data["image_types"] = [data["image_types"][0]]
    data["image_types"][0]["filename_pattern"] = "{name}-{index}.{ext}"
    project = create_project("workflow", "Workflow", PathReference("project", "output"))
    # Most execution cases isolate normal copying; retention cases select their policy.
    project.web_original_retention = "keep"
    assert register_template(project, parse_template(data)).accepted
    assert add_set(project, "one", "synthetic-pack").accepted
    return save_project(project, tmp_path / "project.json")


def web_assign(document, png, set_id="one"):
    prepared = prepare_web_import(
        document.project, document.path, WebInput(payload=png, original_name="image.png")
    )
    asset = next(
        (a for a in document.project.assets if a.reference == prepared.asset.reference),
        prepared.asset,
    )
    if not any(a.id == asset.id for a in document.project.assets):
        document.project.assets.append(asset)
    assert assign_asset(document.project, SlotId(set_id, "portrait", 1), asset.id).accepted
    return asset


def decisions(review, differing="replace"):
    return {
        i.key: "skip" if i.blockers else differing if i.existing == "different" else "copy"
        for i in review.items
    }


def test_download_verified_managed_bytes_and_identical_content_reuse(document, png, http_images):
    imported = prepare_web_import(
        document.project, document.path, WebInput(url=http_images + "/image")
    )
    assert imported.asset.web_original and imported.asset.original_name == "image.png"
    assert imported.asset.web_origins[0]["source_url"] == http_images + "/image"
    document.project.assets.append(imported.asset)
    duplicate = prepare_web_import(
        document.project, document.path, WebInput(payload=png, original_name="another.png")
    )
    assert duplicate.asset.id == imported.asset.id
    assert reference_path(imported.asset.reference, document.path).read_bytes() == png
    assert len(list((document.path.parent / "assets/sha256").iterdir())) == 1
    assert duplicate.asset.web_origins[0]["original_name"] == "another.png"


def test_download_failures_cancellation_and_not_image_leave_assignment(document, http_images):
    original = project_data(document.project)
    for suffix in ("/fail", "/page"):
        with pytest.raises((ValueError, OSError)):
            prepare_web_import(document.project, document.path, WebInput(url=http_images + suffix))
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(Cancelled):
        download_image(WebInput(url=http_images + "/image"), cancel)
    assert project_data(document.project) == original
    assert not (document.path.parent / "assets").exists()


def test_local_reference_does_not_duplicate_and_export_is_idempotent(document, png, tmp_path):
    source = tmp_path / "original.png"
    source.write_bytes(png)
    os.utime(source, (1000000000, 1000000000))
    assign_local_image(document.project, document.path, SlotId("one", "portrait", 1), source)
    assert not (tmp_path / "assets").exists()
    review = prepare_export(document)
    assert not review.items[0].blockers and review.items[0].all_warnings  # Dimensions advisory.
    result = execute_export(review, decisions(review))
    assert result.complete and result.outcomes[0].status == "written"
    destination = review.items[0].destination
    assert destination.read_bytes() == source.read_bytes() == png
    assert destination.stat().st_mtime_ns == source.stat().st_mtime_ns
    before = destination.stat().st_mtime_ns
    review = prepare_export(document)
    result = execute_export(review, decisions(review))
    assert result.complete and result.outcomes[0].status == "identical"
    assert destination.stat().st_mtime_ns == before
    assert document.project.assets[0].reference.kind == "local"


@pytest.mark.parametrize("policy", ["keep", "archive", "discard"])
def test_retention_policies_persist_references_before_managed_removal(document, png, policy):
    document.project.web_original_retention = policy
    asset = web_assign(document, png)
    document = save_project(document.project, document.path)
    managed = reference_path(asset.reference, document.path)
    review = prepare_export(document)
    result = execute_export(review, decisions(review))
    assert result.complete
    assert managed.exists() == (policy == "keep")
    reopened = load_project(result.document.path)
    assigned = reopened.project.sets[0].assignments[0].asset_id
    bound = next(a for a in reopened.project.assets if a.id == assigned)
    target = reference_path(bound.reference, reopened.path)
    assert target.read_bytes() == png
    if policy == "archive":
        assert "_originals" in target.parts and review.items[0].archive == target
    repeated = prepare_export(reopened)
    assert not repeated.items[0].blockers
    unchanged = target.stat().st_mtime_ns
    again = execute_export(repeated, decisions(repeated))
    assert again.complete and all(o.status == "identical" for o in again.outcomes)
    assert target.stat().st_mtime_ns == unchanged
    if policy != "keep":
        target.unlink()
        missing = load_project(reopened.path)
        assert missing.project.sets[0].assignments[0].asset_id == assigned
        assert (
            next(a for a in missing.project.assets if a.id == assigned).known_metadata.width == 32
        )


def test_shared_original_honours_every_set_policy(document, png):
    asset = web_assign(document, png)
    add_set(document.project, "two", "synthetic-pack")
    assign_asset(document.project, SlotId("two", "portrait", 1), asset.id)
    document.project.sets[0].overrides["web_original_retention"] = "discard"
    document.project.sets[1].overrides["web_original_retention"] = "keep"
    document = save_project(document.project, document.path)
    original = reference_path(asset.reference, document.path)
    review = prepare_export(document, {"one"})
    result = execute_export(review, decisions(review))
    assert original.exists() and result.complete
    document = result.document
    document.project.sets[1].overrides["web_original_retention"] = "discard"
    document = save_project(document.project, document.path)
    review = prepare_export(document, {"two"})
    result = execute_export(review, decisions(review))
    assert result.complete and not original.exists()
    assert all(a.reference.kind == "exported" for a in result.document.project.assets)


def test_failed_project_save_retains_original_after_successful_copy(document, png, monkeypatch):
    import isc.services.exporting as exporting

    document.project.web_original_retention = "discard"
    asset = web_assign(document, png)
    document = save_project(document.project, document.path)
    before = document.path.read_bytes()
    review = prepare_export(document)

    def fail(*args, **kwargs):
        raise OSError("save failure")

    monkeypatch.setattr(exporting, "save_project", fail)
    result = execute_export(review, decisions(review))
    assert result.outcomes[0].status == "written" and not result.complete
    assert result.retention_errors and document.path.read_bytes() == before
    assert reference_path(asset.reference, document.path).read_bytes() == png


def test_missing_source_partial_scope_and_unused_fields_do_not_blanket_block(document, png):
    data = project_data(document.project)
    data["templates"][0]["template"]["fields"].append(
        {"id": "unused", "label": "Unused", "kind": "text"}
    )
    from isc.services.projects import parse_project

    document.project = parse_project(data)
    web_assign(document, png)
    add_set(document.project, "missing", "synthetic-pack")
    review = prepare_export(document)
    with pytest.raises(ValueError):
        execute_export(review, decisions(review))
    result = execute_export(review, decisions(review), partial=True)
    assert {o.status for o in result.outcomes} == {"written", "omitted"} and not result.complete
    selected = prepare_export(document, {"one"})
    assert execute_export(selected, decisions(selected)).complete


def test_duplicate_claims_require_one_explicit_writer(document, png):
    asset = web_assign(document, png)
    add_set(document.project, "two", "synthetic-pack")
    document.project.sets[1].display_name = document.project.sets[0].display_name
    assign_asset(document.project, SlotId("two", "portrait", 1), asset.id)
    review = prepare_export(document)
    assert all(i.duplicate_claim for i in review.items)
    with pytest.raises(ValueError, match="Duplicate"):
        execute_export(review, decisions(review))
    chosen = decisions(review)
    chosen[review.items[1].key] = "skip"
    result = execute_export(review, chosen, partial=True)
    assert [o.status for o in result.outcomes] == ["written", "skipped"]


@pytest.mark.parametrize("interruption", ["copy_failure", "source_changed", "destination_changed"])
def test_failed_or_concurrent_writes_preserve_existing_output(
    document, png, monkeypatch, interruption
):
    import isc.services.exporting as exporting

    web_assign(document, png)
    review = prepare_export(document)
    target = review.items[0].destination
    target.parent.mkdir(parents=True)
    target.write_bytes(b"old output")
    review = prepare_export(document)
    actual_copy = exporting.shutil.copy2
    if interruption == "source_changed":
        review.items[0].source.write_bytes(png + b"changed")
    else:

        def interrupted(source, temporary):
            if interruption == "copy_failure":
                Path(temporary).write_bytes(b"partial")
                raise OSError("interrupted")
            actual_copy(source, temporary)
            target.write_bytes(b"concurrent output")

        monkeypatch.setattr(exporting.shutil, "copy2", interrupted)
    result = execute_export(review, decisions(review))
    assert result.outcomes[0].status == "failed"
    assert target.read_bytes() == (
        b"concurrent output" if interruption == "destination_changed" else b"old output"
    )
    assert not list(target.parent.glob(".isc-export-*"))


def test_source_and_project_alias_protection(document, png, tmp_path):
    source = tmp_path / "art/example-01.png"
    source.parent.mkdir()
    source.write_bytes(png)
    assign_local_image(document.project, document.path, SlotId("one", "portrait", 1), source)
    document.project.output = replace(
        document.project.output,
        root=PathReference("project", "."),
        default_set_folder=replace(
            document.project.output.default_set_folder, mode="root", pattern=None
        ),
    )
    review = prepare_export(document)
    assert review.items[0].blockers and "Conflict" in review.items[0].blockers[0]
    document.project.output = replace(
        document.project.output, root=PathReference("project", "assets")
    )
    assert prepare_export(document).items[0].blockers
    assert source.read_bytes() == png


def test_cancel_between_files_retains_shared_original_for_unfinished_assignments(document, png):
    asset = web_assign(document, png)
    add_set(document.project, "two", "synthetic-pack")
    assign_asset(document.project, SlotId("two", "portrait", 1), asset.id)
    document.project.web_original_retention = "discard"
    document = save_project(document.project, document.path)
    review = prepare_export(document)
    cancel = threading.Event()

    def progress(value, message):
        if value >= 50:
            cancel.set()

    result = execute_export(review, decisions(review), cancel=cancel, progress=progress)
    assert [o.status for o in result.outcomes] == ["written", "cancelled"]
    assert reference_path(asset.reference, document.path).exists()
    assert not result.complete


def test_download_cancel_during_transfer_never_publishes_managed_original(document, http_images):
    cancel = threading.Event()

    def progress(value, message):
        cancel.set()

    with pytest.raises(Cancelled):
        prepare_web_import(
            document.project, document.path, WebInput(url=http_images + "/image"), cancel, progress
        )
    assert not document.project.assets
    assert not (document.path.parent / "assets").exists()


def test_duplicate_names_distinct_bytes_and_managed_publication_failure(document, png, monkeypatch):
    import isc.services.managed as managed

    first = prepare_web_import(
        document.project, document.path, WebInput(payload=png, original_name="image.png")
    )
    document.project.assets.append(first.asset)
    second = prepare_web_import(
        document.project,
        document.path,
        WebInput(payload=png + b"different", original_name="image.png"),
    )
    assert first.asset.original_name == second.asset.original_name
    assert first.asset.reference.path != second.asset.reference.path
    before = project_data(document.project)

    def fail(*args):
        raise OSError("managed publication failed")

    monkeypatch.setattr(managed, "_publish_exclusive", fail)
    with pytest.raises(OSError, match="publication"):
        prepare_web_import(
            document.project,
            document.path,
            WebInput(payload=png + b"new", original_name="image.png"),
        )
    assert project_data(document.project) == before
    assert not list((document.path.parent / "assets/sha256").glob(".import-*"))


def test_archive_failure_preserves_working_original_and_reports_archive_entry(
    document, png, monkeypatch
):
    import isc.services.exporting as exporting

    document.project.web_original_retention = "archive"
    asset = web_assign(document, png)
    document = save_project(document.project, document.path)
    review = prepare_export(document)
    real_copy = exporting.shutil.copy2

    def fail_archive(source, destination):
        if "_originals" in Path(destination).parts:
            raise OSError("archive copy failed")
        return real_copy(source, destination)

    monkeypatch.setattr(exporting.shutil, "copy2", fail_archive)
    result = execute_export(review, decisions(review))
    assert {o.status for o in result.outcomes} == {"written", "failed"}
    assert reference_path(asset.reference, document.path).exists()
    assert result.retention_errors and not result.complete


def test_project_file_and_hardlink_aliases_are_never_replaced(document, png, tmp_path):
    from isc.services.exporting import checked_destination

    project_image = tmp_path / "pretend-image.png"
    document = save_project(document.project, project_image)
    with pytest.raises(ValueError, match="Conflict"):
        checked_destination(tmp_path, "pretend-image.png", document)
    source = tmp_path / "owned.png"
    source.write_bytes(png)
    assign_local_image(document.project, document.path, SlotId("one", "portrait", 1), source)
    alias = tmp_path / "alias.png"
    os.link(source, alias)
    with pytest.raises(ValueError, match="Conflict"):
        checked_destination(tmp_path, "alias.png", document)
    assert source.read_bytes() == png


def test_output_reparse_components_and_escape_are_rejected(document, tmp_path, monkeypatch):
    import stat
    from types import SimpleNamespace

    from isc.services.exporting import checked_destination

    root = tmp_path / "outside"
    root.mkdir()
    original = Path.lstat

    def linked(path, *args, **kwargs):
        if path == root:
            return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", linked)
    with pytest.raises(ValueError, match="links/reparse"):
        checked_destination(root, "safe.png", document)
    with pytest.raises(ValueError):
        checked_destination(tmp_path, "../escape.png", document)


@pytest.mark.parametrize("policy", ["archive", "discard"])
def test_retention_policies_never_remove_or_rebind_local_originals(document, png, tmp_path, policy):
    local = tmp_path / "local.png"
    local.write_bytes(png)
    document.project.web_original_retention = policy
    assign_local_image(document.project, document.path, SlotId("one", "portrait", 1), local)
    review = prepare_export(document)
    assert review.items[0].archive is None
    result = execute_export(review, decisions(review))
    assert result.complete and local.read_bytes() == png
    assert result.document.project.assets[0].reference.kind == "local"


def test_retained_asset_reference_prevents_managed_removal(document, png):
    asset = web_assign(document, png)
    document.project.web_original_retention = "discard"
    document.project.assets.append(replace(asset, id="explicitly-retained", web_original=False))
    document = save_project(document.project, document.path)
    review = prepare_export(document)
    result = execute_export(review, decisions(review))
    assert result.complete
    assert reference_path(asset.reference, document.path).exists()
    assert any(a.id == "explicitly-retained" for a in result.document.project.assets)


def test_new_identical_destination_does_not_hide_changed_source(document, png):
    asset = web_assign(document, png)
    review = prepare_export(document)
    item = review.items[0]
    item.destination.parent.mkdir(parents=True, exist_ok=True)
    item.destination.write_bytes(png)
    reference_path(asset.reference, document.path).write_bytes(png + b"changed")
    result = execute_export(review, decisions(review))
    assert not result.complete and result.outcomes[0].status == "failed"
    assert "Source changed" in result.outcomes[0].message
    assert item.destination.read_bytes() == png
