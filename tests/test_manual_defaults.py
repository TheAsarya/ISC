"""Literal defaults initialise only newly created manual slots, never hydrated data."""

from copy import deepcopy
from pathlib import Path

import pytest
from jsonschema import ValidationError

from isc.core.codec import to_data
from isc.core.models import Asset, AssetReference, KnownMetadata, PathReference, SlotId
from isc.core.operations import (
    add_set,
    assign_asset,
    change_count,
    create_project,
    register_asset,
    register_template,
    update_manual_value,
)
from isc.core.planning import ExtensionResolution, build_plan
from isc.core.slots import generate_slots
from isc.core.validation import validate_template
from isc.services.contracts import load_document
from isc.services.persistence import load_project, save_project
from isc.services.projects import parse_project, parse_template, project_data

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
OMITTED = object()


def definition(kind="text", default=OMITTED):
    data = load_document(EXAMPLES / "synthetic_pack.toml")
    image_type = next(t for t in data["image_types"] if t["id"] == "expression")
    variable = (
        {
            "label": "Frame code",
            "kind": "text",
            "pattern": "[0-9]+",
            "min_length": 2,
            "max_length": 3,
        }
        if kind == "text"
        else {"label": "Frame number", "kind": "integer", "minimum": 0, "maximum": 9}
    )
    if default is not OMITTED:
        variable["default"] = default
    image_type.update(
        type_variable=variable,
        filename_pattern="frame-{type_variable}.{ext}",
        relative_output_path=".",
        cardinality={"minimum": 0, "maximum": 6, "default_count": 3, "index_origin": 4},
    )
    return data


def new_manual_project(kind="text", default=OMITTED):
    template = parse_template(definition(kind, default))
    assert not validate_template(template)
    project = create_project("defaults", "Manual defaults", PathReference("project", "output"))
    assert register_template(project, template).accepted
    assert add_set(project, "one", template.template_id).accepted
    return project


def values(project):
    return {
        v.index: v.value
        for v in project.sets[0].manual_values or ()
        if v.image_type_id == "expression"
    }


@pytest.mark.parametrize("kind,default", [("text", "007"), ("integer", 3), ("integer", 0)])
def test_literal_defaults_for_multiple_initial_slots_and_count_increases(kind, default):
    data = definition(kind, default)
    assert to_data(parse_template(data)) == data
    project = new_manual_project(kind, default)
    assert values(project) == {4: default, 5: default, 6: default}
    original_slots = generate_slots(project.sets[0], project.templates[0].template)
    assert change_count(project, "one", "expression", 5).accepted
    assert values(project) == dict.fromkeys(range(4, 9), default)
    assert set(original_slots) < set(generate_slots(project.sets[0], project.templates[0].template))
    assert not project.sets[0].assignments
    assert project_data(parse_project(project_data(project))) == project_data(project)


@pytest.mark.parametrize("kind,default,edited", [("text", "007", "02"), ("integer", 3, 8)])
def test_edits_and_both_clear_forms_survive_growth_roundtrip_and_persistence(
    tmp_path, kind, default, edited
):
    project = new_manual_project(kind, default)
    assert update_manual_value(project, SlotId("one", "expression", 4), edited).accepted
    assert update_manual_value(project, SlotId("one", "expression", 5), "").accepted
    assert update_manual_value(project, SlotId("one", "expression", 6), None).accepted
    assert change_count(project, "one", "expression", 5).accepted
    assert values(project) == {4: edited, 5: "", 6: "", 7: default, 8: default}
    before = project_data(project)
    loaded = load_project(save_project(project, tmp_path / "saved.json").path).project
    assert project_data(loaded) == before
    assert values(loaded) == {4: edited, 5: "", 6: "", 7: default, 8: default}
    assert change_count(loaded, "one", "expression", 5).accepted  # Even a no-op cannot refill.
    assert values(loaded) == values(project)
    # Defaults never backfill a loaded project with no saved values at all.
    before["sets"][0].pop("manual_values")
    hydrated = parse_project(before)
    assert hydrated.sets[0].manual_values is None
    assert change_count(hydrated, "one", "expression", 6).accepted
    assert values(hydrated) == {9: default}


@pytest.mark.parametrize("kind", ["text", "integer"])
def test_omitted_default_stays_omitted_and_never_fabricates_values(kind):
    data = definition(kind)
    assert to_data(parse_template(data)) == data
    project = new_manual_project(kind)
    assert project.sets[0].manual_values is None
    assert change_count(project, "one", "expression", 5).accepted
    assert values(project) == {} and project.sets[0].manual_values is None
    assert project_data(parse_project(project_data(project))) == project_data(project)


@pytest.mark.parametrize(
    "kind,bad",
    [("text", 3), ("integer", "3"), ("integer", True), ("text", None), ("integer", None)],
)
def test_wrong_default_types_are_rejected_by_existing_schema_boundary(kind, bad):
    with pytest.raises(ValidationError):
        parse_template(definition(kind, bad))


@pytest.mark.parametrize(
    "kind,bad", [("text", ""), ("text", "0"), ("text", "0000"), ("text", "12x"), ("integer", 10)]
)
def test_default_definition_checks_reuse_field_constraints(kind, bad):
    template = parse_template(definition(kind, bad))
    issues = [i for i in validate_template(template) if i.code == "invalid_default"]
    assert issues and all(i.category == "integrity" for i in issues)
    assert all(
        i.location.image_type_id == "expression" and i.location.field_id == "type_variable"
        for i in issues
    )
    project = create_project("invalid", "Invalid", PathReference("project", "output"))
    before = project_data(project)
    assert not register_template(project, template).accepted
    assert project_data(project) == before


def test_untouched_defaults_reduce_and_recreated_duplicates_keep_collision_reporting():
    project = new_manual_project("integer", 3)
    original = deepcopy(project.sets[0].manual_values)
    result = change_count(project, "one", "expression", 1)
    assert result.accepted
    assert change_count(project, "one", "expression", 3).accepted
    assert project.sets[0].manual_values == original
    asset = Asset(
        "source", "source.png", AssetReference("local", "project", "missing.png"), KnownMetadata()
    )
    assert register_asset(project, asset).accepted
    for index in (4, 5, 6):
        assert assign_asset(project, SlotId("one", "expression", index), "source").accepted
    plan = build_plan(project, {"source": ExtensionResolution("PNG")})
    frames = [e for e in plan.entries if e.slot.image_type_id == "expression"]
    assert len({e.relative_destination for e in frames}) == 1
    assert all(e.relative_destination.endswith("frame-3.png") for e in frames)
    assert all(any(i.code == "destination_collision" for i in e.issues) for e in frames)
    assert values(project) == {4: 3, 5: 3, 6: 3}  # No automatic conflict "fix".
    assignments = deepcopy(project.sets[0].assignments)
    update_manual_value(project, SlotId("one", "expression", 5), None)
    update_manual_value(project, SlotId("one", "expression", 6), "")
    assert not change_count(project, "one", "expression", 1).accepted  # Images still protect.
    for index in (5, 6):
        assign_asset(project, SlotId("one", "expression", index), None)
    assert not change_count(project, "one", "expression", 1).accepted  # Explicit clears are edits.
    assert change_count(project, "one", "expression", 1, confirm=True).accepted
    assert change_count(project, "one", "expression", 3).accepted
    assert values(project) == {4: 3, 5: 3, 6: 3}  # Removed/recreated slots are new creations.
    assert project.sets[0].assignments == [a for a in assignments if a.index == 4]


def test_automatic_numbering_stays_sequential_and_unaffected_by_manual_defaults():
    project = new_manual_project("text", "007")
    plan = build_plan(project)
    portrait = next(e for e in plan.entries if e.slot.image_type_id == "portrait")
    assert portrait.destination_preview.endswith("_portrait_01.{ext}")
    assert all(v.image_type_id == "expression" for v in project.sets[0].manual_values)
    assert change_count(project, "one", "expression", 4).accepted
    assert next(e for e in build_plan(project).entries if e.slot == portrait.slot) == portrait


def test_only_existing_text_integer_kinds_are_supported_for_manual_variables():
    data = definition()
    variable = next(t for t in data["image_types"] if t["id"] == "expression")["type_variable"]
    variable.update(kind="choice", choices=[{"id": "one", "label": "One"}], default="one")
    with pytest.raises(ValidationError):
        parse_template(data)
