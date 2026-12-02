"""Deterministic naming and Windows lexical plans without source inspection."""

from dataclasses import replace
from pathlib import Path

import pytest

from isc.core.models import FolderPolicy, SlotId
from isc.core.naming import PatternError, check_pattern, render
from isc.core.operations import change_folder, update_field
from isc.core.paths import component_problem, relative_problem
from isc.core.planning import ExtensionResolution, build_plan
from isc.core.validation import validate_project
from isc.services.contracts import load_document
from isc.services.projects import parse_project


@pytest.fixture
def project():
    return parse_project(
        load_document(Path(__file__).resolve().parents[1] / "examples/example_project_01.json")
    )


def resolutions(project):
    return {asset.id: ExtensionResolution("PNG", ".PNG") for asset in project.assets}


def codes(issues):
    return {issue.code for issue in issues}


def portrait(plan, set_id="alpha"):
    return next(e for e in plan.entries if e.slot == SlotId(set_id, "portrait", 1))


def test_deterministic_preview_padding_and_explicit_extension(project):
    first = build_plan(project, resolutions(project))
    assert first == build_plan(project, resolutions(project))
    entry = portrait(first)
    assert entry.relative_destination == "alpha/art/alpha_calm_1_portrait_01.PNG"
    assert entry.asset_id == "local-a"
    assert entry.source == project.assets[0].reference
    assert entry.lexically_ready
    assert first.output_root == project.output.root
    project.sets.reverse()
    project.assets.reverse()
    assert build_plan(project, resolutions(project)) == first


def test_unresolved_extension_is_local_to_affected_assets(project):
    extensions = {"browser-a": ExtensionResolution("PNG")}
    plan = build_plan(project, extensions)
    unknown = portrait(plan)
    assert unknown.relative_destination is None
    assert unknown.destination_preview == "alpha/art/alpha_calm_1_portrait_01.{ext}"
    assert "unresolved_extension" in codes(unknown.issues)
    known = next(e for e in plan.entries if e.slot == SlotId("alpha", "expression", 1))
    assert known.relative_destination.endswith("_01.png") and known.lexically_ready
    # Existing known_metadata.format=PNG and source names do not supply trustworthy resolution.
    assert all(e.relative_destination is None for e in build_plan(project).entries)


@pytest.mark.parametrize(
    "format,extension,expected",
    [
        ("JPEG", ".jfif", "jfif"),
        ("JPEG", "JPEG", "JPEG"),
        ("JPEG", None, "jpg"),
        ("PNG", ".PNG", "PNG"),
        ("PNG", "jpg", None),
        ("unknown", None, None),
        ("PNG", "png/evil", None),
        ("AVIF", "avif", "avif"),
    ],
)
def test_extension_aliases_preserved_without_claiming_decode(format, extension, expected):
    assert ExtensionResolution(format, extension).resolved() == expected


@pytest.mark.parametrize("pattern", ["fixed.{ext}.png", "{ext}-fixed.{ext}"])
def test_extension_placeholder_cannot_hide_a_different_suffix(project, pattern):
    template = project.templates[0]
    types = tuple(
        replace(t, filename_pattern=pattern) if t.id == "portrait" else t
        for t in template.template.image_types
    )
    project.templates[0] = replace(template, template=replace(template.template, image_types=types))
    entry = portrait(build_plan(project, resolutions(project)))
    assert "invalid_filename_pattern" in codes(entry.issues)
    assert entry.relative_destination is None
    assert not entry.lexically_ready


def test_inactive_conversion_is_never_applied(project):
    project.output = replace(
        project.output, output_format=replace(project.output.output_format, format="webp")
    )
    project.sets[0].overrides = {
        "output_format": {"active": False, "format": "png"},
        "image_types": {"portrait": {"output_format": {"active": False, "format": "webp"}}},
    }
    extensions = {asset.id: ExtensionResolution("JPEG", ".jfif") for asset in project.assets}
    assert all(
        e.relative_destination.endswith(".jfif") for e in build_plan(project, extensions).entries
    )


@pytest.mark.parametrize(
    "mode,expected",
    [
        (FolderPolicy("inherit"), "alpha/art/"),
        (FolderPolicy("root"), "art/"),
        (FolderPolicy("custom", path="nested/custom"), "nested/custom/art/"),
    ],
)
def test_set_folder_modes(project, mode, expected):
    assert change_folder(project, "alpha", mode).accepted
    assert portrait(build_plan(project, resolutions(project))).relative_destination.startswith(
        expected
    )


def test_project_root_folder_default_and_field_based_subfolders(project):
    project.output = replace(project.output, default_set_folder=FolderPolicy("root"))
    assert portrait(build_plan(project, resolutions(project))).relative_destination.startswith(
        "art/"
    )
    project.output = replace(
        project.output, default_set_folder=FolderPolicy("pattern", pattern="units/{name}/{set_id}")
    )
    update_field(project, "alpha", "name", "custom-name")
    assert portrait(build_plan(project, resolutions(project))).relative_destination.startswith(
        "units/custom-name/alpha/art/"
    )
    # A custom folder is literal, rather than a second pattern language.
    change_folder(project, "alpha", FolderPolicy("custom", path="{literal}"))
    assert portrait(build_plan(project, resolutions(project))).relative_destination.startswith(
        "{literal}/art/"
    )


def test_dot_and_hyphen_field_ids_are_exact_keys(project):
    entry = project.templates[0]
    fields = tuple(
        replace(f, id="unit.name-x") if f.id == "name" else f for f in entry.template.fields
    )
    types = tuple(
        replace(t, filename_pattern=t.filename_pattern.replace("{name}", "{unit.name-x}"))
        for t in entry.template.image_types
    )
    project.templates[0] = replace(
        entry, template=replace(entry.template, fields=fields, image_types=types)
    )
    for instance in project.sets:
        instance.fields["unit.name-x"] = instance.fields.pop("name")
    project.output = replace(
        project.output, default_set_folder=FolderPolicy("pattern", pattern="{unit.name-x}/{set_id}")
    )
    assert validate_project(project) == []
    assert (
        portrait(build_plan(project, resolutions(project))).relative_destination
        == "alpha/alpha/art/alpha_calm_1_portrait_01.PNG"
    )
    assert render("{unit.name-x}", {"unit.name-x": "literal"}) == "literal"


@pytest.mark.parametrize(
    "pattern",
    [
        "{name.upper}.{ext}",
        "{name[0]}.{ext}",
        "{name!r}.{ext}",
        "{index:03d}.{ext}",
        "{{name}}.{ext}",
        "{name.{ext}",
        "{name}.{ext}}",
        "{}.{ext}",
        "{set_id}.{ext}",
    ],
)
def test_unsupported_filename_patterns_are_rejected(pattern):
    with pytest.raises(PatternError):
        check_pattern(pattern, {"name", "index", "ext"})


@pytest.mark.parametrize("pattern", ["{index}", "{ext}", "{unknown}", "{name!s}"])
def test_context_specific_folder_placeholders(project, pattern):
    project.output = replace(
        project.output, default_set_folder=FolderPolicy("pattern", pattern=pattern)
    )
    plan = build_plan(project, resolutions(project))
    assert "invalid_folder_pattern" in codes(plan.issues)
    assert not portrait(plan).lexically_ready


def test_missing_naming_value_does_not_invent_default_or_block_other_set(project):
    update_field(project, "alpha", "name", None)
    plan = build_plan(project, resolutions(project))
    assert portrait(plan).destination_preview is None
    assert "missing_field" in codes(portrait(plan).issues)
    assert "unresolved_naming_value" in codes(portrait(plan).issues)
    assert portrait(plan, "beta").lexically_ready


@pytest.mark.parametrize(
    "name",
    [
        "CON",
        "con.png",
        "NUL.txt",
        "COM1.jpeg",
        "LPT9",
        "com¹.png",
        "AUX",
        "CONIN$",
        "bad?name",
        "bad:name",
        "bad|name",
        "bad\x01name",
        "trailing.",
        "trailing ",
        "../escape",
        "nested/file",
        "nested\\file",
        ".",
        "..",
        "",
    ],
)
def test_windows_component_restrictions(name):
    assert component_problem(name) is not None


@pytest.mark.parametrize(
    "path",
    [
        "../escape",
        "nested/../../escape",
        "/absolute",
        "C:/absolute",
        "C:drive-relative",
        "\\\\server\\share",
        "nested\\path",
        "nested//empty",
        "nested/NUL/image",
        "nested/trailing. ",
    ],
)
def test_windows_relative_restrictions(path):
    assert relative_problem(path) is not None


@pytest.mark.parametrize(
    "pattern", ["CON.{ext}", "NUL.{ext}", "bad?.{ext}", "ok.{ext}.", "../escape.{ext}"]
)
def test_invalid_generated_filenames_are_reported_without_sanitising(project, pattern):
    template = project.templates[0]
    types = tuple(
        replace(t, filename_pattern=pattern) if t.id == "portrait" else t
        for t in template.template.image_types
    )
    project.templates[0] = replace(template, template=replace(template.template, image_types=types))
    entry = portrait(build_plan(project, resolutions(project)))
    assert codes(entry.issues) & {"invalid_destination", "invalid_filename_pattern"}
    assert not entry.lexically_ready


@pytest.mark.parametrize("value", ["nested/file", "nested\\file", "../escape"])
def test_separators_in_fields_cannot_inject_folder_paths(project, value):
    project.output = replace(
        project.output, default_set_folder=FolderPolicy("pattern", pattern="{name}")
    )
    update_field(project, "alpha", "name", value)
    plan = build_plan(project, resolutions(project))
    assert "invalid_naming_pattern" in codes(portrait(plan).issues)
    assert portrait(plan).relative_destination is None
    assert portrait(plan, "beta").lexically_ready


def test_separator_guard_also_applies_to_fields_used_only_in_folder(project):
    template = project.templates[0]
    types = tuple(
        replace(t, filename_pattern="fixed_{index}.{ext}") for t in template.template.image_types
    )
    project.templates[0] = replace(template, template=replace(template.template, image_types=types))
    project.output = replace(
        project.output, default_set_folder=FolderPolicy("pattern", pattern="{name}")
    )
    update_field(project, "alpha", "name", "nested/path")
    assert "invalid_naming_pattern" in codes(
        portrait(build_plan(project, resolutions(project))).issues
    )


def test_case_insensitive_collision_across_sets_even_for_same_asset(project):
    for instance in project.sets:
        change_folder(project, instance.id, FolderPolicy("root"))
    update_field(project, "alpha", "name", "Same")
    update_field(project, "beta", "name", "SAME")
    plan = build_plan(project, resolutions(project))
    first = portrait(plan)
    second = portrait(plan, "beta")
    assert first.asset_id == second.asset_id == "local-a"
    assert first.relative_destination.casefold() == second.relative_destination.casefold()
    assert "destination_collision" in codes(first.issues) & codes(second.issues)
    assert not first.lexically_ready and not second.lexically_ready
    assert first.relative_destination.endswith("_01.PNG")  # No invented counter.


def test_no_filesystem_or_network_work_during_core_planning(project, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Core attempted external I/O")

    import builtins
    import socket

    monkeypatch.setattr(builtins, "open", forbidden)
    monkeypatch.setattr(Path, "stat", forbidden)
    monkeypatch.setattr(socket, "socket", forbidden)
    plan = build_plan(project, resolutions(project))
    assert portrait(plan).lexically_ready


def test_empty_rendered_pattern_is_not_implicit_shared_root(project):
    template = project.templates[0]
    fields = tuple(
        replace(f, required=False) if f.id == "name" else f for f in template.template.fields
    )
    project.templates[0] = replace(template, template=replace(template.template, fields=fields))
    project.output = replace(
        project.output, default_set_folder=FolderPolicy("pattern", pattern="{name}")
    )
    update_field(project, "alpha", "name", "")
    assert validate_project(project) == []
    entry = portrait(build_plan(project, resolutions(project)))
    assert "invalid_destination" in codes(entry.issues)
    assert not entry.lexically_ready


@pytest.mark.parametrize(
    "path,base",
    [("C:drive-relative", "project"), ("\\root-relative", "project"), ("../relative", "absolute")],
)
def test_ambiguous_source_bases_are_integrity_errors(project, path, base):
    project.assets[0] = replace(
        project.assets[0], reference=replace(project.assets[0].reference, path=path, base=base)
    )
    assert "invalid_reference_base" in codes(validate_project(project))


@pytest.mark.parametrize("path", ["../NUL", "C:/invalid?/output", "../trailing. "])
def test_configured_output_root_has_lexical_checks(project, path):
    project.output = replace(
        project.output,
        root=replace(
            project.output.root, path=path, base="absolute" if path.startswith("C:") else "project"
        ),
    )
    entry = portrait(build_plan(project, resolutions(project)))
    assert "invalid_output_root" in codes(entry.issues)
    assert not entry.lexically_ready
