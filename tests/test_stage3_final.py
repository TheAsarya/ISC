"""Final Stage 3 core contracts; no filesystem/image operations."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest
from jsonschema import ValidationError

from isc.core.codec import to_data
from isc.core.models import FolderPolicy, NamingField, PathReference, SlotId
from isc.core.operations import (
    add_set,
    assign_asset,
    change_count,
    create_project,
    register_template,
    rename_set,
    update_manual_value,
)
from isc.core.planning import ExtensionResolution, build_plan
from isc.core.slots import generate_slots
from isc.core.validation import field_problems, validate_template
from isc.services.contracts import load_document, validate
from isc.services.projects import parse_project, parse_template, project_data

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def manual_project(kind="text"):
    data = load_document(EXAMPLES / "example_project_01.json")
    template = data["templates"][0]["template"]
    typ = next(t for t in template["image_types"] if t["id"] == "expression")
    assert typ["id"] == "expression"
    typ.update(filename_pattern="{name}_{type_variable}.{ext}")
    typ["type_variable"] = (
        {
            "label": "Variant code",
            "kind": "text",
            "pattern": "[0-9]+",
            "min_length": 2,
            "max_length": 3,
        }
        if kind == "text"
        else {"label": "Variant number", "kind": "integer", "minimum": 0, "maximum": 9}
    )
    return parse_project(data)


@pytest.mark.parametrize(
    "metadata",
    [
        None,
        {},
        {"verification": "Documentary check only; no game run"},
        {"game": "An optional description"},
    ],
)
def test_descriptive_metadata_is_optional_and_roundtrips(metadata):
    data = load_document(EXAMPLES / "synthetic_pack.toml")
    if metadata is None:
        data.pop("metadata")
    else:
        data["metadata"] = metadata
    template = parse_template(data)
    assert not validate_template(template)
    assert to_data(template) == data
    if metadata is not None:
        data["metadata"]["verification"] = 7
        with pytest.raises(ValidationError):
            validate("template", data)


@pytest.mark.parametrize("kind,value,rendered", [("text", "007", "007"), ("integer", 7, "7")])
def test_manual_values_are_independent_saveable_and_protect_counts(kind, value, rendered):
    project = manual_project(kind)
    slot = SlotId("alpha", "expression", 2)
    before = deepcopy(project.sets[0].assignments)
    assert update_manual_value(project, slot, value).accepted
    entries = build_plan(
        project, {asset.id: ExtensionResolution("PNG") for asset in project.assets}
    ).entries
    entry = next(e for e in entries if e.slot == slot)
    assert entry.destination_preview == f"alpha/art/alpha_{rendered}.png"
    assert project.sets[0].assignments == before
    assert project_data(parse_project(project_data(project))) == project_data(project)
    assert assign_asset(project, slot, None).accepted
    rejected = change_count(project, "alpha", "expression", 1)
    assert not rejected.accepted and rejected.affected_slots == (slot,)
    assert change_count(project, "alpha", "expression", 4).accepted
    assert project.sets[0].manual_values[0].value == value
    assert update_manual_value(project, slot, None).accepted
    assert change_count(project, "alpha", "expression", 1, confirm=True).accepted


@pytest.mark.parametrize(
    "kind,value",
    [
        ("text", None),
        ("text", ""),
        ("text", "x"),
        ("text", "1234"),
        ("integer", "bad"),
        ("integer", 10),
        ("integer", -1),
    ],
)
def test_invalid_manual_values_are_readiness_not_save_failures(kind, value):
    project = manual_project(kind)
    slot = SlotId("alpha", "expression", 1)
    assert update_manual_value(project, slot, value).accepted
    restored = parse_project(project_data(project))
    entry = next(e for e in build_plan(restored).entries if e.slot == slot)
    usable = value is not None and value != "" and (kind == "text" or type(value) is int)
    assert (entry.destination_preview is not None) == usable
    code = "manual_constraint" if usable else "invalid_manual_value"
    errors = [i for i in entry.issues if i.code == code]
    assert errors and all(i.category == "readiness" for i in errors)
    assert "expression" in errors[0].location.image_type_id
    assert errors[0].location.index == 1 and "Variant" in errors[0].message


def test_duplicate_manual_values_use_destinations_not_value_uniqueness():
    project = manual_project()
    for index in (1, 2):
        update_manual_value(project, SlotId("alpha", "expression", index), "01")
        assign_asset(project, SlotId("alpha", "expression", index), "local-a")
    plan = build_plan(project, {"local-a": ExtensionResolution("PNG")})
    assert len([i for i in plan.issues if i.code == "destination_collision"]) == 2
    entry = project.templates[0]
    types = list(entry.template.image_types)
    types[0] = replace(types[1], id="portrait", filename_pattern="portrait_{type_variable}.{ext}")
    project.templates[0] = replace(
        entry, template=replace(entry.template, image_types=tuple(types))
    )
    update_manual_value(project, SlotId("alpha", "portrait", 1), "01")
    update_manual_value(project, SlotId("alpha", "expression", 2), "02")
    assert not [
        i
        for i in build_plan(project, {"local-a": ExtensionResolution("PNG")}).issues
        if i.code == "destination_collision"
    ]


@pytest.mark.parametrize(
    "mutation,code",
    [
        (
            lambda t: t["image_types"][0].update(filename_pattern="{type_variable}.{ext}"),
            "invalid_type_variable",
        ),
        (lambda t: t["fields"][0].update(id="set_name"), "reserved_field_id"),
        (lambda t: t["fields"][0].update(id="type_variable"), "reserved_field_id"),
    ],
)
def test_placeholder_scope_is_explicit(mutation, code):
    data = load_document(EXAMPLES / "synthetic_pack.toml")
    mutation(data)
    assert code in {i.code for i in validate_template(parse_template(data))}


def test_declaration_order_not_identifiers_or_editable_values():
    project = manual_project()
    template = project.templates[0].template
    slots = generate_slots(project.sets[0], template)
    assert [s.image_type_id for s in slots] == ["portrait", "expression", "expression"]
    assert [e.slot for e in build_plan(project).entries if e.slot.set_id == "alpha"] == list(slots)
    update_manual_value(project, slots[1], "99")
    update_manual_value(project, slots[2], "01")
    assert generate_slots(project.sets[0], template) == slots


def test_set_name_default_rename_component_checks_and_explicit_policies():
    template = parse_template(load_document(EXAMPLES / "synthetic_pack.toml"))
    project = create_project("name-test", "Names", PathReference("project", "output"))
    assert project.output.default_set_folder.pattern == "{set_name}"
    register_template(project, template)
    add_set(project, "stable", "synthetic-pack")
    before = build_plan(project)
    rename_set(project, "stable", "Named set")
    assert all(e.destination_preview.startswith("Named set/") for e in build_plan(project).entries)
    assert [e.slot for e in before.entries] == [e.slot for e in build_plan(project).entries]
    rename_set(project, "stable", "bad/nested")
    assert all(e.destination_preview is None for e in build_plan(project).entries)
    project.output = replace(
        project.output, default_set_folder=FolderPolicy("pattern", pattern="{set_id}")
    )
    assert all(e.destination_preview.startswith("stable/") for e in build_plan(project).entries)
    project.sets[0].output_folder = FolderPolicy("custom", path="explicit")
    assert all(e.destination_preview.startswith("explicit/") for e in build_plan(project).entries)


@pytest.mark.parametrize(
    "definition,value,fragments",
    [
        (
            NamingField("a", "Display code", "text", min_length=3, max_length=4, pattern="[A-Z]+"),
            "x",
            ["Display code", "length 1", "minimum 3", "fully match", "[A-Z]+"],
        ),
        (
            NamingField("a", "Number", "integer", minimum=1, maximum=3),
            4,
            ["Number", "4", "1–3"],
        ),
        (NamingField("a", "Required title", "text"), "", ["Required title", "required"]),
    ],
)
def test_field_feedback_names_constraint_and_value(definition, value, fragments):
    messages = "\n".join(field_problems(definition, value))
    assert all(fragment in messages for fragment in fragments)


def test_missing_variable_definition_is_a_single_contextual_issue():
    from isc.core.validation import validate_project

    data = load_document(EXAMPLES / "example_project_01.json")
    image_type = data["templates"][0]["template"]["image_types"][0]
    image_type["cardinality"].update(maximum=4, default_count=4)
    image_type["filename_pattern"] = "{index}_{type_variable}.{ext}"
    project = parse_project(data)
    definitions = validate_template(project.templates[0].template)
    assert len(definitions) == 1
    error = definitions[0]
    assert error.code == "invalid_type_variable" and error.location.image_type_id == "portrait"
    assert "Portrait" in error.message and "portrait" in error.message
    assert "add a type_variable definition" in error.message
    assert len([i for i in validate_project(project) if i.code == "invalid_type_variable"]) == 1
    plan = build_plan(project)
    assert len([i for i in plan.issues if i.code == "invalid_type_variable"]) == 1
    assert not [
        i
        for i in plan.issues
        if i.code
        in {"invalid_filename_pattern", "invalid_naming_pattern", "unresolved_naming_value"}
    ]


def test_index_and_variable_substitutions_coexist_and_preserve_assignments():
    project = manual_project()
    entry = project.templates[0]
    types = tuple(
        replace(t, filename_pattern="frame-{index}-{type_variable}.{ext}")
        if t.id == "expression"
        else t
        for t in entry.template.image_types
    )
    project.templates[0] = replace(entry, template=replace(entry.template, image_types=types))
    assert not validate_template(project.templates[0].template)
    for index in (1, 2):
        update_manual_value(project, SlotId("alpha", "expression", index), "01")
        assign_asset(project, SlotId("alpha", "expression", index), "local-a")
    before = deepcopy(project.sets[0].assignments)
    plan = build_plan(project, {"local-a": ExtensionResolution("PNG")})
    frames = [
        e for e in plan.entries if e.slot.set_id == "alpha" and e.slot.image_type_id == "expression"
    ]
    assert [e.relative_destination for e in frames] == [
        "alpha/art/frame-01-01.png",
        "alpha/art/frame-02-01.png",
    ]
    assert not [i for i in plan.issues if i.code == "destination_collision"]
    update_manual_value(project, SlotId("alpha", "expression", 1), "99")
    assert project.sets[0].assignments == before
    assert [e.slot for e in build_plan(project).entries] == [e.slot for e in plan.entries]


@pytest.mark.parametrize(
    "kind,value", [("text", "x"), ("text", "12345"), ("integer", 15), ("integer", -1)]
)
def test_representable_constraint_violations_warn_without_blocking_destinations(kind, value):
    project = manual_project(kind)
    slot = SlotId("alpha", "expression", 1)
    update_manual_value(project, slot, value)
    assign_asset(project, slot, "local-a")
    entry = next(
        e
        for e in build_plan(project, {"local-a": ExtensionResolution("PNG")}).entries
        if e.slot == slot
    )
    assert entry.relative_destination == f"alpha/art/alpha_{value}.png"
    assert any(i.code == "manual_constraint" for i in entry.issues)
    assert entry.lexically_ready
    assert project_data(parse_project(project_data(project))) == project_data(project)


@pytest.mark.parametrize("value", ["../outside", "bad/name", "bad\\name", "bad:name", "bad*name"])
def test_advisory_constraints_never_disable_unsafe_path_guards(value):
    project = manual_project()
    slot = SlotId("alpha", "expression", 1)
    update_manual_value(project, slot, value)
    assign_asset(project, slot, "local-a")
    entry = next(
        e
        for e in build_plan(project, {"local-a": ExtensionResolution("PNG")}).entries
        if e.slot == slot
    )
    assert not entry.lexically_ready
    assert any(i.code in {"invalid_destination", "invalid_naming_pattern"} for i in entry.issues)


def test_unused_variable_definition_preserves_controls_values_without_naming_requirement():
    from isc.core.validation import validate_project

    project = manual_project()
    entry = project.templates[0]
    types = tuple(
        replace(t, filename_pattern="frame-{index}.{ext}") if t.id == "expression" else t
        for t in entry.template.image_types
    )
    project.templates[0] = replace(entry, template=replace(entry.template, image_types=types))
    assert not validate_template(project.templates[0].template)
    assert not [
        i
        for i in validate_project(project)
        if i.code in {"invalid_type_variable", "invalid_manual_value"}
    ]
    before = deepcopy(project.sets[0].assignments)
    update_manual_value(project, SlotId("alpha", "expression", 1), "007")
    assert project.sets[0].assignments == before
    assert next(
        e for e in build_plan(project).entries if e.slot == SlotId("alpha", "expression", 1)
    ).destination_preview.endswith("frame-01.{ext}")
    assert project_data(parse_project(project_data(project))) == project_data(project)
