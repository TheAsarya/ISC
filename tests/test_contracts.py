"""Exercise structural contracts, including retained unresolved assignments."""

import copy
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

from isc.__main__ import main
from isc.services.contracts import KINDS, load_document, schema_for, validate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def project():
    return load_document(EXAMPLES / "example_project_01.json")


@pytest.mark.parametrize("kind", KINDS)
def test_schemas_are_valid_and_fixtures_conform(kind):
    Draft202012Validator.check_schema(schema_for(kind))
    filename = {
        "project": "example_project_01.json",
        "template": "synthetic_pack.toml",
        "application": "application.toml",
    }[kind]
    validate(kind, load_document(EXAMPLES / filename))


def test_template_snapshot_matches_authored_definition(project):
    assert project["templates"][0]["snapshot"] == load_document(EXAMPLES / "synthetic_pack.toml")


def test_embedded_contract_matches_standalone_template_schema():
    embedded = schema_for("project")["properties"]["templates"]["items"]["properties"]["snapshot"]
    assert embedded == schema_for("template")


def test_new_empty_project_is_structurally_valid(project):
    project.update(templates=[], sets=[], assets=[])
    validate("project", project)


def test_missing_sources_do_not_invalidate_or_remove_assignments(project, tmp_path):
    # Project relocation into an empty directory leaves every source unresolved.
    import json

    path = tmp_path / "project.json"
    path.write_text(json.dumps(project), encoding="utf-8")
    restored = load_document(path)
    validate("project", restored)
    assert restored["assets"] == project["assets"]
    assert restored["sets"] == project["sets"]
    assert not (tmp_path / "missing/lost.png").exists()


@pytest.mark.parametrize(
    "folder",
    [
        {"mode": "inherit"},
        {"mode": "root"},
        {"mode": "custom", "path": "nested/set"},
    ],
)
def test_explicit_folder_modes(project, folder):
    project["sets"][0]["output_folder"] = folder
    validate("project", project)


@pytest.mark.parametrize(
    "folder",
    [
        {},
        {"mode": "custom"},
        {"mode": "root", "path": "surprise"},
        {"mode": "custom", "path": "../escape"},
        {"mode": "custom", "path": "C:/absolute"},
        {"mode": "custom", "path": "/absolute"},
        {"mode": "custom", "path": "nested\\windows"},
    ],
)
def test_ambiguous_or_nonrelative_set_folders_rejected(project, folder):
    project["sets"][0]["output_folder"] = folder
    with pytest.raises(ValidationError):
        validate("project", project)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda p: p.update(schema_version=1),
        lambda p: p["sets"][0].pop("display_name"),
        lambda p: p["sets"][0].update(display_name=""),
        lambda p: p["templates"][0].update(id="legacy-outer-id"),
        lambda p: p["templates"][0].update(version="legacy-outer-version"),
        lambda p: p["templates"][0].update(source="legacy-outer-source"),
        lambda p: p.update(unknown_setting=True),
        lambda p: p["output"]["output_format"].update(active=True),
        lambda p: p["sets"][0]["assignments"][0].update(index=-1),
        lambda p: p["sets"][0]["assignments"][0].pop("asset_id"),
        lambda p: p["assets"][1]["reference"].update(sha256="not-a-digest"),
        lambda p: p["assets"][1]["reference"].update(path="../evictable-cache/image.png"),
        lambda p: p["assets"][1]["reference"].update(kind="temporary"),
        lambda p: p["templates"][0]["snapshot"].update(preserve_originals=True),
    ],
)
def test_malformed_projects_rejected(project, mutation):
    mutation(project)
    with pytest.raises(ValidationError):
        validate("project", project)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda t: t.update(output_format="png"),
        lambda t: t.update(operation="rename"),
        lambda t: t["fields"][1].pop("choices"),
        lambda t: t["image_types"][0].update(filename_pattern="image.png"),
        lambda t: t["image_types"][0]["cardinality"].update(minimum=-1),
        lambda t: t["image_types"][0]["cardinality"].update(maximum="many"),
    ],
)
def test_malformed_templates_rejected(mutation):
    template = copy.deepcopy(load_document(EXAMPLES / "synthetic_pack.toml"))
    mutation(template)
    with pytest.raises(ValidationError):
        validate("template", template)


def test_source_renaming_not_enabled_in_application_contract():
    settings = load_document(EXAMPLES / "application.toml")
    settings["operation"] = "rename"
    with pytest.raises(ValidationError):
        validate("application", settings)


def test_inactive_future_overrides_are_structurally_valid(project):
    project["sets"][1]["overrides"] = {
        "output_format": {"active": False, "format": "webp"},
        "image_types": {"portrait": {"output_format": {"active": False, "format": "png"}}},
    }
    validate("project", project)


@pytest.mark.parametrize(
    "key,value", [("collision_policy", "append-counter"), ("schema_version", "1")]
)
def test_malformed_application_preferences_rejected(key, value):
    settings = load_document(EXAMPLES / "application.toml")
    settings[key] = value
    with pytest.raises(ValidationError):
        validate("application", settings)


def test_uri_format_rules_are_enforced_by_the_schema_engine(project):
    project["assets"][1]["provenance_url"] = "not a URI"
    with pytest.raises(ValidationError):
        validate("project", project)


def test_desktop_entry_point_delegates_without_importing_gui_in_core_tests(monkeypatch):
    import sys
    from types import SimpleNamespace

    called = []
    monkeypatch.setitem(sys.modules, "PIL", SimpleNamespace())
    monkeypatch.setitem(
        sys.modules, "isc.desktop.app", SimpleNamespace(main=lambda argv: called.append(argv) or 7)
    )
    assert main(["example.json"]) == 7
    assert called == [["example.json"]]


def test_missing_desktop_dependencies_explain_install_command(monkeypatch, capsys):
    import builtins

    original = builtins.__import__

    def importing(name, *args, **kwargs):
        if name == "PIL":
            raise ImportError("imaging extra is unavailable")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", importing)
    assert main([]) == 1
    assert "uv sync --locked --extra desktop --extra imaging" in capsys.readouterr().out
