"""Pure core behaviour, using synthetic data and explicit format assertions only."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest
from jsonschema import ValidationError

from isc.core.codec import to_data
from isc.core.models import (
    Asset,
    AssetReference,
    FolderPolicy,
    KnownMetadata,
    PathReference,
    SlotId,
    TemplateProvenance,
)
from isc.core.operations import (
    add_set,
    assign_asset,
    change_count,
    change_folder,
    create_project,
    register_asset,
    register_template,
    rename_set,
    update_field,
)
from isc.core.planning import ExtensionResolution, build_plan
from isc.core.slots import generate_slots
from isc.core.validation import validate_project, validate_template
from isc.services.contracts import load_document, validate
from isc.services.projects import parse_project, parse_template, project_data

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def data():
    return load_document(EXAMPLES / "example_project_01.json")


@pytest.fixture
def project(data):
    return parse_project(data)


@pytest.fixture
def template_data():
    return load_document(EXAMPLES / "synthetic_pack.toml")


def codes(issues):
    return {i.code for i in issues}


def resolutions(project, format="PNG", extension=".png"):
    # Explicit synthetic caller assertions, not claims about files on disk.
    return {asset.id: ExtensionResolution(format, extension) for asset in project.assets}


def test_current_project_semantics_and_detached_lossless_roundtrip(data, project):
    assert validate_project(project) == []
    assert project_data(project) == data
    detached = project_data(project)
    detached["assets"][0]["reference"]["path"] = "mutated"
    assert project_data(project) == data
    assert project_data(parse_project(json.loads(json.dumps(data)))) == data


def test_empty_project_creation_and_incomplete_set_are_saveable(template_data):
    template_data["fields"][0].pop("default")
    project = create_project("new-project", "Mutable label", PathReference("project", "../exports"))
    assert validate_project(project) == []
    validate("project", project_data(project))
    assert register_template(
        project, parse_template(template_data), TemplateProvenance(source="external/template.toml")
    ).accepted
    assert add_set(project, "stable-id", "synthetic-pack").accepted
    instance = project.sets[0]
    assert "name" not in instance.fields
    assert instance.fields == {"mood": "calm", "rank": 1}
    assert instance.repeat_counts["expression"] == 2
    issues = validate_project(project)
    assert codes(issues) == {"missing_field", "incomplete_image_type"}
    assert all(issue.category == "readiness" for issue in issues)
    restored = parse_project(project_data(project))
    assert project_data(restored) == project_data(project)
    assert not register_template(project, parse_template(template_data)).accepted
    assert not add_set(project, "stable-id", "synthetic-pack").accepted


def test_text_constraints_and_verification_metadata_roundtrip(template_data):
    definition = template_data["fields"][0]
    definition.pop("default")
    definition.update(required=True, pattern="[A-Z]+", min_length=2, max_length=4)
    template_data["metadata"].update(
        verification="verified",
        reference_urls=["https://example.invalid/synthetic-basis"],
        verification_notes="Test metadata only; no real game is verified",
    )
    template = parse_template(template_data)
    assert validate_template(template) == []
    assert to_data(template) == template_data
    definition["default"] = "AB"
    assert validate_template(parse_template(template_data)) == []
    definition["default"] = "a"
    assert "invalid_default" in codes(validate_template(parse_template(template_data)))
    definition["required"] = "yes"
    with pytest.raises(ValidationError):
        parse_template(template_data)


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, {"missing_field"}),
        ("", {"missing_field"}),
        ("AB", set()),
        ("A", {"invalid_field"}),
        ("ABCDE", {"invalid_field"}),
        ("xxABxx", {"invalid_field"}),
        (" AB ", {"invalid_field"}),
    ],
)
def test_required_text_constraints_preserve_exact_input(data, value, expected):
    field = data["templates"][0]["template"]["fields"][0]
    field.pop("default")
    field.update(required=True, pattern="[A-Z]+", min_length=2, max_length=4)
    project = parse_project(data)
    assert update_field(project, "alpha", "name", value).accepted
    issues = [
        i
        for i in validate_project(project)
        if i.location.set_id == "alpha" and i.location.field_id == "name"
    ]
    assert codes(issues) == expected
    assert all(i.category == "readiness" for i in issues)
    fields = project_data(project)["sets"][0]["fields"]
    if value is None:
        assert "name" not in fields
    else:
        assert fields["name"] == value


def test_optional_omission_vs_empty_and_defaults_not_reapplied(data):
    field = data["templates"][0]["template"]["fields"][0]
    field.update(required=False, pattern="[a-z]*")
    project = parse_project(data)
    update_field(project, "alpha", "name", None)
    assert validate_project(project) == []
    plan = build_plan(project, resolutions(project))
    assert any(
        i.code == "unresolved_naming_value" and i.location.set_id == "alpha" for i in plan.issues
    )
    update_field(project, "alpha", "name", "")
    assert validate_project(project) == []
    assert all(
        e.destination_preview is not None for e in build_plan(project, resolutions(project)).entries
    )
    assert project_data(project)["sets"][0]["fields"]["name"] == ""
    # Optional empty values still obey explicit length/regex constraints.
    field["min_length"] = 1
    data["sets"][0]["fields"]["name"] = ""
    assert "invalid_field" in codes(validate_project(parse_project(data)))


def test_optional_empty_default_is_valid_and_preserved(template_data):
    template_data["fields"][0].update(required=False, default="", pattern="[a-z]*")
    template = parse_template(template_data)
    assert validate_template(template) == []
    assert to_data(template) == template_data


@pytest.mark.parametrize(
    "mutation,code",
    [
        (lambda t: t["fields"].append(copy.deepcopy(t["fields"][0])), "duplicate_id"),
        (lambda t: t["groups"].append(copy.deepcopy(t["groups"][0])), "duplicate_id"),
        (lambda t: t["image_types"].append(copy.deepcopy(t["image_types"][0])), "duplicate_id"),
        (
            lambda t: t["fields"][1]["choices"].append(copy.deepcopy(t["fields"][1]["choices"][0])),
            "duplicate_id",
        ),
        (lambda t: t["fields"][1].update(default="unknown"), "invalid_default"),
        (lambda t: t["fields"][2].update(default=99), "invalid_default"),
        (lambda t: t["fields"][2].update(minimum=20), "invalid_field_range"),
        (lambda t: t["fields"][0].update(pattern="["), "invalid_regex"),
        (lambda t: t["fields"][0].update(min_length=8, max_length=2), "invalid_field_range"),
        (lambda t: t["fields"][0].update(id="ext"), "reserved_field_id"),
        (lambda t: t["groups"][0].update(parent_id="unknown"), "unknown_group"),
        (lambda t: t["groups"][0].update(parent_id="expressions"), "group_cycle"),
        (lambda t: t["image_types"][0].update(group_id="unknown"), "unknown_group"),
        (
            lambda t: t["image_types"][2]["cardinality"].update(default_count=9),
            "invalid_cardinality",
        ),
        (
            lambda t: t["image_types"][0].update(filename_pattern="{unknown}.{ext}"),
            "invalid_filename_pattern",
        ),
    ],
)
def test_template_semantic_integrity_errors(template_data, mutation, code):
    mutation(template_data)
    issues = validate_template(parse_template(template_data))
    assert code in codes(issues)
    assert all(
        i.category == "integrity" and i.location.template_id == "synthetic-pack" for i in issues
    )


@pytest.mark.parametrize(
    "mutation,code",
    [
        (lambda p: p["sets"].append(copy.deepcopy(p["sets"][0])), "duplicate_id"),
        (lambda p: p["assets"].append(copy.deepcopy(p["assets"][0])), "duplicate_id"),
        (lambda p: p["templates"].append(copy.deepcopy(p["templates"][0])), "duplicate_id"),
        (lambda p: p["templates"][0]["template"].update(template_id="other"), "unknown_template"),
        (lambda p: p["sets"][0].update(template_id="unknown"), "unknown_template"),
        (lambda p: p["sets"][0]["assignments"][0].update(asset_id="unknown"), "unknown_asset"),
        (
            lambda p: p["sets"][0]["assignments"][0].update(image_type_id="unknown"),
            "unknown_image_type",
        ),
        (lambda p: p["sets"][0]["repeat_counts"].update(unknown=1), "unknown_image_type"),
        (
            lambda p: p["sets"][0]["overrides"].update(
                image_types={"unknown": {"output_format": {"active": False, "format": "png"}}}
            ),
            "unknown_image_type",
        ),
        (
            lambda p: p["sets"][0]["assignments"].append(
                copy.deepcopy(p["sets"][0]["assignments"][0])
            ),
            "duplicate_assignment",
        ),
        (lambda p: p["sets"][0]["assignments"][0].update(index=0), "inactive_assignment"),
        (lambda p: p["sets"][0]["repeat_counts"].update(expression=9), "invalid_count"),
        (lambda p: p["sets"][0]["fields"].update(unknown="retained"), "unknown_field"),
        (
            lambda p: p["output"]["default_set_folder"].update(pattern="{unknown}"),
            "invalid_folder_pattern",
        ),
        (lambda p: p["output"]["root"].update(base="absolute"), "invalid_output_root"),
    ],
)
def test_project_integrity_errors_remain_losslessly_representable(data, mutation, code):
    mutation(data)
    project = parse_project(data)
    assert code in codes(validate_project(project))
    assert project_data(project) == data
    # Planning should report invalid structures, never discard data or repair them.
    assert code in codes(build_plan(project).issues)


def test_invalid_origins_are_structural_and_active_indices_semantic(data):
    card = data["templates"][0]["template"]["image_types"][2]["cardinality"]
    card["index_origin"] = -1
    with pytest.raises(ValidationError):
        parse_project(data)
    card["index_origin"] = 0
    project = parse_project(data)
    assert "inactive_assignment" in codes(validate_project(project))


def test_invalid_field_choices_and_integer_values_are_readiness(project):
    update_field(project, "alpha", "mood", "unknown")
    update_field(project, "alpha", "rank", 99)
    issues = validate_project(project)
    assert codes(issues) == {"invalid_field"}
    assert {i.location.field_id for i in issues} == {"mood", "rank"}
    assert all(i.category == "readiness" for i in issues)


def test_count_increase_reordering_and_reduction_are_identity_safe(project):
    before_assignments = copy.deepcopy(project.sets[0].assignments)
    before_slots = generate_slots(project.sets[0], project.templates[0].template)
    assert change_count(project, "alpha", "expression", 4).accepted
    assert set(before_slots) < set(generate_slots(project.sets[0], project.templates[0].template))
    assert project.sets[0].assignments == before_assignments
    entry = project.templates[0]
    project.templates[0] = replace(
        entry, template=replace(entry.template, image_types=entry.template.image_types[::-1])
    )
    reordered = generate_slots(project.sets[0], project.templates[0].template)
    assert [s.image_type_id for s in reordered] == ["expression"] * 4 + ["portrait"]
    before = project_data(project)
    rejected = change_count(project, "alpha", "expression", 1)
    assert not rejected.accepted
    assert rejected.affected_slots == (SlotId("alpha", "expression", 2),)
    assert project_data(project) == before
    assert not change_count(project, "alpha", "expression", 99).accepted
    assert project_data(project) == before
    assert assign_asset(project, rejected.affected_slots[0], None).accepted
    assert change_count(project, "alpha", "expression", 1).accepted
    assert SlotId("alpha", "expression", 1) in generate_slots(
        project.sets[0], project.templates[0].template
    )


def test_defaults_and_nonconsecutive_required_completion(project):
    project.sets[0].repeat_counts.pop("expression")
    assert SlotId("alpha", "expression", 2) in generate_slots(
        project.sets[0], project.templates[0].template
    )
    entry = project.templates[0]
    types = tuple(
        replace(t, cardinality=replace(t.cardinality, minimum=2, default_count=4))
        if t.id == "expression"
        else t
        for t in entry.template.image_types
    )
    project.templates[0] = replace(entry, template=replace(entry.template, image_types=types))
    assert change_count(project, "alpha", "expression", 4).accepted
    assign_asset(project, SlotId("alpha", "expression", 1), None)
    assign_asset(project, SlotId("alpha", "expression", 2), None)
    assign_asset(project, SlotId("alpha", "expression", 2), "local-a")
    assign_asset(project, SlotId("alpha", "expression", 4), "local-a")
    issues = [i for i in validate_project(project) if i.location.set_id == "alpha"]
    assert issues == []
    complete = next(
        c
        for c in build_plan(project).completion
        if (c.set_id, c.image_type_id) == ("alpha", "expression")
    )
    assert complete.assigned == 2 and complete.complete


def test_asset_assignment_replace_clear_and_failed_edits(project):
    slot = SlotId("alpha", "expression", 1)
    original_reference = to_data(project.assets[1].reference)
    assert assign_asset(project, slot, "local-a").accepted
    assert (
        next(
            a
            for a in project.sets[0].assignments
            if a.index == 1 and a.image_type_id == "expression"
        ).asset_id
        == "local-a"
    )
    assert assign_asset(project, slot, None).accepted
    assert assign_asset(project, slot, "browser-a").accepted
    before = project_data(project)
    assert not assign_asset(project, slot, "no-asset").accepted
    assert not assign_asset(project, SlotId("alpha", "expression", 99), "local-a").accepted
    assert not update_field(project, "alpha", "unknown", "x").accepted
    assert not change_folder(project, "alpha", FolderPolicy("custom", path="../bad")).accepted
    assert project_data(project) == before
    assert to_data(project.assets[1].reference) == original_reference


def test_multiple_snapshots_assets_and_inactive_preferences_roundtrip(project, template_data):
    template_data.update(template_id="second-template", template_version="2.0.0")
    assert register_template(project, parse_template(template_data)).accepted
    assert add_set(project, "third", "second-template").accepted
    asset = Asset(
        "exported-a",
        "image.png",
        AssetReference("exported", "absolute", "C:/missing/image.png"),
        KnownMetadata(size_bytes=123, width=128, height=128, format="PNG"),
        "https://example.invalid/original",
    )
    assert register_asset(project, asset).accepted
    assert not register_asset(project, asset).accepted
    assert assign_asset(project, SlotId("third", "portrait", 1), "exported-a").accepted
    project.sets[0].overrides = {
        "output_format": {"active": False, "format": "webp"},
        "image_types": {"portrait": {"output_format": {"active": False, "format": "jpeg"}}},
    }
    encoded = project_data(project)
    assert project_data(parse_project(json.loads(json.dumps(encoded)))) == encoded
    assert not any(i.category == "integrity" for i in validate_project(project))
    # Incoming external definition edits cannot change registered snapshots.
    template_data["image_types"][0]["filename_pattern"] = "changed.{ext}"
    assert "changed" not in project.templates[-1].template.image_types[0].filename_pattern


def test_snapshot_source_is_never_read(data):
    data["templates"][0]["provenance"]["source"] = "https://example.invalid/changed-template.toml"
    project = parse_project(data)
    assert validate_project(project) == []
    plan = build_plan(project, resolutions(project))
    assert plan.entries[0].destination_preview.startswith("alpha/art/alpha_calm_")
    assert project_data(project) == data


def test_set_display_names_are_independent_duplicate_labels_not_identity(project):
    before = project_data(project)
    plan = build_plan(project, resolutions(project))
    assert rename_set(project, "alpha", "Portrait collection").accepted
    assert rename_set(project, "beta", "Portrait collection").accepted
    assert [s.display_name for s in project.sets] == ["Portrait collection"] * 2
    assert build_plan(project, resolutions(project)) == plan
    after = project_data(project)
    for old, new in zip(before["sets"], after["sets"], strict=True):
        assert old | {"display_name": new["display_name"]} == new
    assert project_data(parse_project(after)) == after
    assert not rename_set(project, "unknown", "Anything").accepted
    assert not rename_set(project, "alpha", "   ").accepted
    assert project_data(project) == after


def test_first_unused_set_number_is_generated_without_using_template_fields(template_data):
    project = create_project("names", "Names", PathReference("project", "output"))
    template = parse_template(template_data)
    assert register_template(project, template).accepted
    assert add_set(project, "one", template.template_id).accepted
    assert add_set(project, "two", template.template_id).accepted
    assert [s.display_name for s in project.sets] == ["Set 1", "Set 2"]
    assert rename_set(project, "one", "User label").accepted
    assert add_set(project, "three", template.template_id).accepted
    assert project.sets[-1].display_name == "Set 1"
    assert rename_set(project, "three", "Set 2").accepted
    assert add_set(project, "four", template.template_id).accepted
    assert project.sets[-1].display_name == "Set 1"


@pytest.mark.parametrize(
    "provenance",
    [
        None,
        {},
        {"source": "missing/external.toml"},
        {"version": "vendor build 7"},
        {"source": "https://example.invalid/informational", "version": "99.0.0"},
    ],
)
def test_embedded_template_identity_is_authoritative_and_provenance_is_optional_information(
    data, provenance
):
    entry = data["templates"][0]
    entry.pop("provenance")
    if provenance is not None:
        entry["provenance"] = provenance
    entry["template"]["template_id"] = "saved-template"
    entry["template"]["template_version"] = "2.3.4"
    for instance in data["sets"]:
        instance["template_id"] = "saved-template"
    project = parse_project(data)
    assert not validate_project(project)
    assert project_data(project) == data
    assert build_plan(project, resolutions(project)).entries
    assert not register_template(project, project.templates[0].template).accepted


def test_pure_core_roundtrip_retains_missing_source_paths(project):
    original = project_data(project)["assets"]
    for path in ["../external/image.png", "C:/unavailable/image.png", "/unavailable/image.png"]:
        asset = project.assets[0]
        project.assets[0] = replace(
            asset,
            reference=replace(
                asset.reference,
                path=path,
                base="absolute" if ":" in path or path.startswith("/") else "project",
            ),
        )
        assert not any(i.code == "invalid_reference_base" for i in validate_project(project))
        assert parse_project(project_data(project)).assets[0].reference.path == path
    assert project_data(project)["assets"][1:] == original[1:]


def test_scoped_project_headers_roundtrip_without_affecting_domain_names_or_destinations(data):
    project = parse_project(data)
    before = build_plan(project, resolutions(project))
    assert project.project_schema_version == 5
    assert project.project_id == data["project_id"]
    project.project_name = "Another collection name"
    encoded = project_data(project)
    assert encoded["project_name"] == "Another collection name"
    assert encoded["sets"][0]["fields"]["name"] == "alpha"
    assert encoded["sets"][0]["id"] == "alpha"
    assert build_plan(project, resolutions(project)) == before
    assert project_data(parse_project(encoded)) == encoded


def test_scoped_template_headers_resolve_through_embedded_definition(template_data):
    template = parse_template(template_data)
    project = create_project(
        project_id="manual-authoring",
        project_name="Manual authoring",
        output_root=PathReference("project", "output"),
    )
    assert template.template_schema_version == 4
    assert register_template(
        project, template, TemplateProvenance(version="source revision")
    ).accepted
    assert add_set(project, "one", template.template_id).accepted
    encoded = project_data(project)
    assert encoded["templates"][0]["template"] == template_data
    assert encoded["templates"][0]["provenance"] == {"version": "source revision"}
    assert project.sets[0].fields["name"] == template_data["fields"][0]["default"]
    assert not [i for i in validate_project(project) if i.category == "integrity"]
