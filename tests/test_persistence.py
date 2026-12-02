"""Atomic persistence preserves WIP and source meaning, without image dependencies."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest

from isc.core.codec import to_data
from isc.core.models import AssetReference
from isc.services.contracts import load_document
from isc.services.persistence import (
    PersistenceError,
    load_project,
    path_reference,
    reference_path,
    save_project,
)
from isc.services.projects import parse_project, project_data


@pytest.fixture
def project():
    data = load_document(Path(__file__).resolve().parents[1] / "examples/example_project_01.json")
    data["sets"][0]["fields"].pop("name")
    return parse_project(data)


def test_incomplete_project_missing_sources_metadata_and_snapshots_roundtrip(tmp_path, project):
    project.project_name = "Collection — déjà vu"
    before = project_data(project)
    path = tmp_path / "project.json"
    saved = save_project(project, path)
    assert saved.path == path
    assert project_data(load_project(path).project) == before
    assert "déjà vu" in path.read_text(encoding="utf-8")
    assert not list(tmp_path.glob(".isc-save-*"))
    assert project_data(project) == before


def test_failed_atomic_publication_keeps_previous_file_and_model(tmp_path, project, monkeypatch):
    path = tmp_path / "project.json"
    save_project(project, path)
    previous = path.read_bytes()
    project.project_name = "Unsaved new name"
    before = project_data(project)

    def fail(*args):
        raise PermissionError("simulated denied replace")

    monkeypatch.setattr("isc.services.persistence.os.replace", fail)
    with pytest.raises(PermissionError):
        save_project(project, path)
    assert path.read_bytes() == previous
    assert project_data(project) == before
    assert not list(tmp_path.glob(".isc-save-*"))


def test_save_as_rebases_local_exported_and_output_paths_without_checking_existence(
    tmp_path, project
):
    old = tmp_path / "old" / "project.json"
    new = tmp_path / "new" / "renamed.json"
    old.parent.mkdir()
    new.parent.mkdir()
    project.assets = [a for a in project.assets if a.reference.kind != "managed"]
    project.assets.append(
        replace(
            project.assets[0],
            id="exported",
            reference=AssetReference("exported", "project", "output/final.png"),
        )
    )
    for instance in project.sets:
        instance.assignments = [a for a in instance.assignments if a.asset_id != "browser-a"]
    original = project_data(project)
    references = {a.id: reference_path(a.reference, old) for a in project.assets}
    output = reference_path(project.output.root, old)
    save_project(project, old)
    saved = save_project(project, new, previous_path=old)
    assert {a.id: reference_path(a.reference, new) for a in saved.project.assets} == references
    assert reference_path(saved.project.output.root, new) == output
    assert project_data(project) == original
    assert saved.project.templates == project.templates
    assert json.loads(old.read_text(encoding="utf-8")) == original


def test_managed_relocation_rejected_before_writing_but_same_folder_save_as_allowed(
    tmp_path, project
):
    old = tmp_path / "old.json"
    save_project(project, old)
    new = tmp_path / "new" / "new.json"
    new.parent.mkdir()
    before = copy.deepcopy(project)
    with pytest.raises(PersistenceError, match="managed assets"):
        save_project(project, new, previous_path=old)
    assert not new.exists() and not list(new.parent.iterdir())
    assert project == before
    save_project(project, tmp_path / "same-folder.json", previous_path=old)


def test_cross_drive_reference_falls_back_to_explicit_absolute(tmp_path, monkeypatch):
    def cross_drive(*args):
        raise ValueError("different drives")

    monkeypatch.setattr("isc.services.persistence.os.path.relpath", cross_drive)
    source = tmp_path / "original.png"
    ref = path_reference(source, tmp_path / "project.json")
    assert ref.base == "absolute" and Path(ref.path) == source


def test_file_context_not_current_working_directory(tmp_path, monkeypatch):
    project_file = tmp_path / "project" / "project.json"
    monkeypatch.chdir(tmp_path)
    ref = AssetReference("local", "project", "../original.png")
    assert reference_path(ref, project_file) == tmp_path / "original.png"
    assert to_data(ref)["path"] == "../original.png"
