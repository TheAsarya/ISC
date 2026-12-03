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


def test_embedded_template_matches_authored_definition(project):
    assert project["templates"][0]["template"] == load_document(EXAMPLES / "synthetic_pack.toml")


def test_embedded_contract_matches_standalone_template_schema():
    embedded = schema_for("project")["properties"]["templates"]["items"]["properties"]["template"]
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
        lambda p: p.update(project_schema_version="six"),
        lambda p: p["sets"][0].pop("display_name"),
        lambda p: p["sets"][0].update(display_name=""),
        lambda p: p.update(unknown_setting=True),
        lambda p: p["output"]["output_format"].update(active=True, format="dds"),
        lambda p: p["sets"][0]["assignments"][0].update(index=-1),
        lambda p: p["sets"][0]["assignments"][0].pop("asset_id"),
        lambda p: p["assets"][1]["reference"].update(sha256="not-a-digest"),
        lambda p: p["assets"][1]["reference"].update(path="../evictable-cache/image.png"),
        lambda p: p["assets"][1]["reference"].update(kind="temporary"),
        lambda p: p["templates"][0]["template"].update(preserve_originals=True),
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
    "key,value", [("collision_policy", "append-counter"), ("application_schema_version", "2")]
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


@pytest.mark.parametrize("annotation", [None, 1, 2, 3, 999])
def test_template_version_annotation_does_not_gate_content_and_preserves_omission(
    project, annotation
):
    from isc.core.codec import to_data
    from isc.core.validation import validate_template
    from isc.services.projects import parse_project, parse_template, project_data

    data = project["templates"][0]["template"]
    if annotation is None:
        data.pop("template_schema_version")
    else:
        data["template_schema_version"] = annotation
    template = parse_template(data)
    assert template.template_schema_version == annotation
    assert not validate_template(template)
    assert to_data(template) == data
    restored = parse_project(project)
    assert project_data(restored) == project
    assert restored.templates[0].template == template
    # An annotation cannot make malformed contents acceptable.
    data["image_types"][0]["cardinality"]["maximum"] = "many"
    with pytest.raises(ValidationError):
        validate("template", data)
    with pytest.raises(ValidationError):
        validate("project", project)


@pytest.mark.parametrize("annotation", ["2", 0, True])
def test_declared_template_annotation_still_has_a_structural_type(annotation):
    data = load_document(EXAMPLES / "synthetic_pack.toml")
    data["template_schema_version"] = annotation
    with pytest.raises(ValidationError):
        validate("template", data)


@pytest.mark.parametrize("annotation", [None, 1, 3, 6, 999])
def test_project_annotation_preserves_current_content_and_reports_real_errors(
    project, tmp_path, annotation
):
    from isc.services.contracts import describe_validation_error
    from isc.services.persistence import load_project, save_project
    from isc.services.projects import parse_project, project_data

    if annotation is None:
        project.pop("project_schema_version")
    else:
        project["project_schema_version"] = annotation
    model = parse_project(project)
    assert model.project_schema_version == annotation
    assert project_data(model) == project
    path = tmp_path / "roundtrip.json"
    saved = save_project(model, path)
    assert project_data(load_project(saved.path).project) == project
    # Existing missing references/assignments remain untouched by the annotation.
    assert load_document(path) == project
    project["sets"][0].pop("display_name")
    with pytest.raises(ValidationError) as caught:
        parse_project(project)
    message = describe_validation_error(caught.value)
    assert "sets[0]" in message and "display_name" in message and "required" in message
    assert "schema_version" not in message


@pytest.mark.parametrize("annotation", ["3", 0, -1, True, None])
def test_project_annotation_has_same_positive_integer_shape_as_template(project, annotation):
    project["project_schema_version"] = annotation
    with pytest.raises(ValidationError):
        validate("project", project)
