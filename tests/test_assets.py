"""Source storage tests require no Qt or Pillow and never touch user images."""

import hashlib
import stat
from pathlib import Path

import pytest

from isc.core.models import PathReference, SlotId
from isc.core.operations import add_set, create_project, register_template
from isc.services.assets import AssetError, assign_local_image
from isc.services.contracts import load_document
from isc.services.managed import import_bytes, import_managed_file
from isc.services.projects import parse_template, project_data


@pytest.fixture
def context(tmp_path):
    path = tmp_path / "project.json"
    project = create_project("storage-test", "Storage test", PathReference("project", "output"))
    template = parse_template(
        load_document(Path(__file__).resolve().parents[1] / "examples/template.toml")
    )
    register_template(project, template, "template.toml")
    add_set(project, "one", template.id)
    return project, path


def test_local_files_are_referenced_and_same_names_coexist_with_shared_assignments(
    context, tmp_path
):
    project, path = context
    a = tmp_path / "a" / "image.png"
    b = tmp_path / "b" / "image.png"
    for source, payload in [(a, b"a"), (b, b"b")]:
        source.parent.mkdir()
        source.write_bytes(payload)
    first = assign_local_image(project, path, SlotId("one", "portrait", 1), a)
    second = assign_local_image(project, path, SlotId("one", "expression", 1), b)
    shared = assign_local_image(project, path, SlotId("one", "expression", 2), a)
    assert first.id != second.id and first.id == shared.id
    assert first.original_name == second.original_name == "image.png"
    assert len(project.assets) == 2
    assert not (tmp_path / "assets").exists()
    assert a.read_bytes() == b"a" and b.read_bytes() == b"b"


def test_failed_local_assignment_does_not_register_an_orphan_asset(context, tmp_path):
    project, path = context
    before = project_data(project)
    with pytest.raises(AssetError):
        assign_local_image(project, path, SlotId("one", "portrait", 99), tmp_path / "missing.png")
    assert project_data(project) == before


def test_managed_bytes_are_durable_verified_deduplicated_and_keep_provenance(context, tmp_path):
    project, path = context
    payload = b"synthetic encoded payload\x00\xff"
    first = import_bytes(
        project, path, payload, "image.png", provenance_url="https://example.invalid/x"
    )
    second = import_bytes(project, path, payload, "different-name.png")
    assert second.id == first.id and len(project.assets) == 1
    target = tmp_path / first.reference.path
    assert target.read_bytes() == payload
    assert target.name == hashlib.sha256(payload).hexdigest()
    assert first.provenance_url == "https://example.invalid/x"
    assert [p for p in target.parent.iterdir()] == [target]


def test_managed_file_is_explicit_copy_without_changing_original(context, tmp_path):
    project, path = context
    original = tmp_path / "explicit.png"
    original.write_bytes(b"encoded-image-bytes")
    asset = import_managed_file(project, path, original)
    assert (tmp_path / asset.reference.path).read_bytes() == original.read_bytes()
    assert original.read_bytes() == b"encoded-image-bytes"


def test_corrupt_digest_target_is_not_overwritten_or_registered(context, tmp_path):
    project, path = context
    payload = b"expected bytes"
    target = tmp_path / "assets" / "sha256" / hashlib.sha256(payload).hexdigest()
    target.parent.mkdir(parents=True)
    target.write_bytes(b"unexpected corruption")
    before = project_data(project)
    with pytest.raises(AssetError, match="not overwritten"):
        import_bytes(project, path, payload, "image.png")
    assert target.read_bytes() == b"unexpected corruption"
    assert project_data(project) == before


def test_failed_import_removes_temporary_bytes_and_leaves_project_unchanged(
    context, tmp_path, monkeypatch
):
    project, path = context
    before = project_data(project)

    def fail(*args, **kwargs):
        raise OSError("simulated publication failure")

    monkeypatch.setattr("isc.services.managed._publish_exclusive", fail)
    with pytest.raises(OSError):
        import_bytes(project, path, b"payload", "image.png")
    assert project_data(project) == before
    assert list((tmp_path / "assets" / "sha256").iterdir()) == []


def test_reparse_attribute_is_rejected_without_writing_outside(context, tmp_path, monkeypatch):
    from isc.services import managed

    project, path = context
    real_lstat = Path.lstat

    class Reparse:
        st_mode = stat.S_IFDIR
        st_file_attributes = 0x400

    def lstat(candidate, *args, **kwargs):
        return (
            Reparse()
            if candidate == tmp_path / "assets"
            else real_lstat(candidate, *args, **kwargs)
        )

    monkeypatch.setattr(Path, "lstat", lstat)
    with pytest.raises(AssetError, match="reparse"):
        managed.import_bytes(project, path, b"payload", "image.png")
    assert project.assets == []
    assert not (tmp_path / "assets" / "sha256").exists()


def test_symlinked_managed_directory_is_rejected(context, tmp_path):
    project, path = context
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (tmp_path / "assets").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip(
            "Host lacks directory-symlink privilege; reparse rejection is tested separately"
        )
    with pytest.raises(AssetError, match="symlinks"):
        import_bytes(project, path, b"payload", "image.png")
    assert list(outside.iterdir()) == [] and project.assets == []


def test_racing_existing_target_is_verified_and_never_replaced(context, tmp_path, monkeypatch):
    from isc.services.managed import _publish_exclusive

    project, path = context

    def competing_link(source, destination):
        Path(destination).write_bytes(b"unexpected race target")
        return _publish_exclusive(source, destination)

    monkeypatch.setattr("isc.services.managed._publish_exclusive", competing_link)
    with pytest.raises(AssetError):
        import_bytes(project, path, b"payload", "image.png")
    targets = list((tmp_path / "assets" / "sha256").iterdir())
    assert len(targets) == 1 and targets[0].read_bytes() == b"unexpected race target"
    assert project.assets == []


def test_invalid_managed_metadata_is_rejected_before_publication(context, tmp_path):
    from jsonschema import ValidationError

    project, path = context
    with pytest.raises(ValidationError):
        import_bytes(project, path, b"payload", "image.png", provenance_url="not a URI")
    assert not (tmp_path / "assets").exists()
    assert project.assets == []
