"""Practical packs exercise existing contracts; no game installs or artwork needed."""

from copy import deepcopy
from pathlib import Path

import pytest

from isc.core.models import Asset, AssetReference, KnownMetadata
from isc.core.operations import assign_asset, change_count, register_asset, update_field
from isc.core.planning import ExtensionResolution, build_plan
from isc.core.slots import generate_slots
from isc.core.validation import validate_project, validate_template
from isc.services.contracts import load_document
from isc.services.persistence import load_project
from isc.services.projects import parse_template, project_data

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
PACKS = [
    ("bg2-original", "lyra_portraits.json"),
    ("bg2-enhanced", "lyra_portraits.json"),
    ("wesnoth-1.18", "spearman_artwork.json"),
    ("sillytavern-1.19", "elara_expressions.json"),
]


def project_for(folder, filename="lyra_portraits.json"):
    return load_project(EXAMPLES / folder / filename).project


@pytest.mark.parametrize("folder,filename", PACKS)
def test_practical_templates_and_empty_projects_conform(folder, filename):
    authored = load_document(next((EXAMPLES / folder).glob("*.toml")))
    template = parse_template(authored)
    assert not validate_template(template)
    project = project_for(folder, filename)
    assert project_data(project)["templates"][0]["template"] == authored
    assert not project.assets and all(not s.assignments for s in project.sets)
    # Empty required artwork is deliberate WIP, not a malformed example or missing asset.
    assert all(i.code == "incomplete_image_type" for i in validate_project(project))
    plan = build_plan(project)
    assert not [i for i in plan.issues if i.category == "integrity"]
    assert not [i for i in plan.issues if i.code == "destination_collision"]
    extension = (
        ".bmp" if folder.startswith("bg2") else ".png" if folder.startswith("wesnoth") else ".{ext}"
    )
    assert all(e.destination_preview.endswith(extension) for e in plan.entries)
    assert project.output.output_format.format == "preserve"
    assert not project.output.output_format.active  # Template formats remain authoritative.


@pytest.mark.parametrize(
    "folder,expected",
    [
        ("bg2-original", {"small": (38, 60, "S"), "large": (110, 170, "L")}),
        (
            "bg2-enhanced",
            {"small": (54, 84, "S"), "medium": (169, 266, "M"), "large": (210, 330, "L")},
        ),
    ],
)
def test_bg_editions_keep_distinct_documented_dimensions_and_suffixes(folder, expected):
    project = project_for(folder)
    template = project.templates[0].template
    types = {t.id: t for t in template.image_types}
    stem_field = "portrait_stem" if folder == "bg2-enhanced" else "name"
    assert types.keys() == expected.keys()
    for type_id, (width, height, suffix) in expected.items():
        image_type = types[type_id]
        assert (image_type.requirements.width, image_type.requirements.height) == (width, height)
        assert image_type.filename_pattern == "{" + stem_field + "}" + suffix + ".{ext}"
    previews = {e.slot.image_type_id: e.destination_preview for e in build_plan(project).entries}
    assert previews == {key: f"Lyra/LYRA{value[2]}.bmp" for key, value in expected.items()}
    assert update_field(project, project.sets[0].id, stem_field, "ABCDEFG").accepted
    assert not [i for i in validate_project(project) if i.code == "invalid_field"]
    update_field(project, project.sets[0].id, stem_field, "ABCDEFGH")
    assert "invalid_field" in {i.code for i in validate_project(project)}


def test_wesnoth_pack_matches_three_distinct_source_frames_without_zero_padding():
    project = project_for("wesnoth-1.18", "spearman_artwork.json")
    instance = project.sets[0]
    plan = build_plan(project)
    ranged = [e for e in plan.entries if e.slot.image_type_id == "ranged"]
    assert [e.slot.index for e in ranged] == [1, 2, 3]
    assert [e.destination_preview for e in ranged] == [
        f"{instance.display_name}/units/human-loyalists/spearman-attack-ranged{i}.png"
        for i in (1, 2, 3)
    ]
    before = project_data(project)
    assert not change_count(project, instance.id, "ranged", 4).accepted
    assert project_data(project) == before
    assert change_count(project, instance.id, "portrait", 0).accepted
    assert len(build_plan(project).entries) == 4


def test_st_optional_variants_use_label_prefix_and_preserve_slot_identity():
    project = project_for("sillytavern-1.19", "elara_expressions.json")
    instance = project.sets[0]
    template = project.templates[0].template
    assert not validate_project(project)  # No invented mandatory emotions.
    original = set(generate_slots(instance, template))
    assert change_count(project, instance.id, "joy", 3).accepted
    assert original < set(generate_slots(instance, template))
    previews = [e.destination_preview for e in build_plan(project).entries]
    assert {f"Elara/joy-{i}.{{ext}}" for i in (1, 2, 3)} <= set(previews)
    for image_type in template.image_types:
        assert change_count(project, instance.id, image_type.id, 0).accepted
    assert not generate_slots(instance, template) and not validate_project(project)


@pytest.mark.parametrize("folder,filename", PACKS)
def test_practical_packs_plan_effective_encoding_without_doing_io(folder, filename):
    project = deepcopy(project_for(folder, filename))
    instance = project.sets[0]
    slot = generate_slots(instance, project.templates[0].template)[0]
    # Pure metadata-only planning: no source file is opened or invented image decoded.
    asset = Asset(
        "plan-input",
        "source.png",
        AssetReference("local", "project", "source.png"),
        KnownMetadata(),
    )
    assert register_asset(project, asset).accepted
    assert assign_asset(project, slot, asset.id).accepted
    entry = next(
        e
        for e in build_plan(project, {asset.id: ExtensionResolution("PNG")}).entries
        if e.slot == slot
    )
    assert entry.relative_destination.endswith(".bmp" if folder.startswith("bg2") else ".png")
    # This pure plan is not evidence of an encoder; generated-file tests verify actual bytes.
