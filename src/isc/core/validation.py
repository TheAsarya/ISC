"""Semantic relationships and readiness, separate from JSON Schema structure.

No source path is opened, resolved, probed or decoded. Integrity issues describe
inconsistent definitions/references; readiness issues retain valid editing state.
"""

import re
from collections import Counter
from dataclasses import replace

from isc.core.issues import Issue, Location
from isc.core.models import NamingField, Project, Template
from isc.core.naming import PatternError, check_filename_pattern, check_pattern, placeholders
from isc.core.paths import output_root_problem, reference_base_matches, relative_problem
from isc.core.slots import effective_count


def _duplicates(ids, scope: str, location: Location) -> list[Issue]:
    return [
        Issue("duplicate_id", "integrity", f"Duplicate {scope} ID: {identity}", location)
        for identity, count in sorted(Counter(ids).items())
        if count > 1
    ]


def field_problems(definition: NamingField, value) -> list[str]:
    """Validate a supplied value without coercion; omitted values handled separately."""
    problems = []
    if definition.kind == "text":
        if not isinstance(value, str):
            return ["Expected text"]
        if definition.is_required and value == "":
            problems.append("Required text is empty")
        if definition.min_length is not None and len(value) < definition.min_length:
            problems.append(f"Text shorter than {definition.min_length}")
        if definition.max_length is not None and len(value) > definition.max_length:
            problems.append(f"Text longer than {definition.max_length}")
        if definition.pattern is not None:
            try:
                if re.fullmatch(definition.pattern, value) is None:
                    problems.append("Text does not fully match the declared regex")
            except re.error:
                pass  # The invalid definition itself is reported as an integrity issue.
    elif definition.kind == "choice":
        if value not in {choice.id for choice in definition.choices or ()}:
            problems.append("Value is not a declared choice ID")
    elif type(value) is not int or not definition.minimum <= value <= definition.maximum:
        problems.append("Integer value outside declared range or wrong value type")
    return problems


def validate_template(template: Template, location: Location | None = None) -> list[Issue]:
    location = replace(location or Location(), template_id=template.template_id)
    issues = []

    def error(code, message, loc=location):
        issues.append(Issue(code, "integrity", message, loc))

    for scope, values in [
        ("field", template.fields),
        ("group", template.groups),
        ("image type", template.image_types),
    ]:
        issues.extend(_duplicates((v.id for v in values), scope, location))
    field_ids = {f.id for f in template.fields}
    for definition in template.fields:
        loc = replace(location, field_id=definition.id)
        if definition.id in {"index", "ext", "set_id"}:
            error("reserved_field_id", "Field ID conflicts with a context placeholder", loc)
        if definition.kind == "text":
            if (
                definition.min_length is not None
                and definition.max_length is not None
                and definition.min_length > definition.max_length
            ):
                error("invalid_field_range", "min_length exceeds max_length", loc)
            if definition.pattern is not None:
                try:
                    re.compile(definition.pattern)
                except re.error as exc:
                    error("invalid_regex", str(exc), loc)
        elif definition.kind == "choice":
            issues.extend(_duplicates((c.id for c in definition.choices), "choice", loc))
        elif definition.minimum > definition.maximum:
            error("invalid_field_range", "minimum exceeds maximum", loc)
        if definition.default is not None:
            for message in field_problems(definition, definition.default):
                error("invalid_default", message, loc)

    groups = {g.id: g for g in template.groups}
    for group in template.groups:
        if group.parent_id is not None and group.parent_id not in groups:
            error("unknown_group", f"Unknown parent of group {group.id}: {group.parent_id}")
        seen = set()
        current = group.id
        while current in groups:
            if current in seen:
                error("group_cycle", f"Parent cycle reachable from group {group.id}")
                break
            seen.add(current)
            current = groups[current].parent_id

    for image_type in template.image_types:
        loc = replace(location, image_type_id=image_type.id)
        if image_type.group_id not in groups:
            error("unknown_group", f"Unknown group: {image_type.group_id}", loc)
        card = image_type.cardinality
        if not card.minimum <= card.default_count <= card.maximum:
            error("invalid_cardinality", "Require minimum <= default_count <= maximum", loc)
        # Structural schemas ensure nonnegative origins; all such origins are supported.
        try:
            check_filename_pattern(image_type.filename_pattern, field_ids)
        except PatternError as exc:
            error("invalid_filename_pattern", str(exc), loc)
        if problem := relative_problem(image_type.relative_output_path):
            error("invalid_template_path", problem, loc)
    return issues


def validate_project(project: Project) -> list[Issue]:
    location = Location(project_id=project.project_id)
    issues = []

    def issue(code, message, loc=location, category="integrity"):
        issues.append(Issue(code, category, message, loc))

    for scope, identities in [
        ("template", (entry.template.template_id for entry in project.templates)),
        ("set", (instance.id for instance in project.sets)),
        ("asset", (asset.id for asset in project.assets)),
    ]:
        issues.extend(_duplicates(identities, scope, location))
    for entry in project.templates:
        loc = replace(location, template_id=entry.template.template_id)
        issues.extend(validate_template(entry.template, loc))
    templates = {entry.template.template_id: entry.template for entry in project.templates}
    asset_ids = {asset.id for asset in project.assets}
    for asset in project.assets:
        ref = asset.reference
        if not reference_base_matches(ref.base, ref.path):
            issue("invalid_reference_base", f"Asset {asset.id}: path disagrees with base")
    root = project.output.root
    if not reference_base_matches(root.base, root.path):
        issue("invalid_output_root", "Output root path disagrees with its base")
    if problem := output_root_problem(root.path):
        issue("invalid_output_root", problem)
    policy = project.output.default_set_folder
    if policy.mode == "pattern":
        # Syntax and context-independent substitutions must also be checked in empty projects.
        try:
            placeholders(policy.pattern)
        except PatternError as exc:
            issue("invalid_folder_pattern", str(exc))

    for instance in project.sets:
        loc = replace(location, set_id=instance.id, template_id=instance.template_id)
        if not instance.display_name.strip():
            issue("invalid_display_name", "Enter a set display name", loc, "readiness")
        template = templates.get(instance.template_id)
        if template is None:
            issue("unknown_template", "Set template reference does not resolve", loc)
            continue
        image_types = {t.id: t for t in template.image_types}
        field_defs = {f.id: f for f in template.fields}
        for field_id in instance.fields.keys() - field_defs.keys():
            issue(
                "unknown_field",
                "Entered field is not defined by template",
                replace(loc, field_id=field_id),
            )
        for definition in template.fields:
            field_loc = replace(loc, field_id=definition.id)
            if definition.id not in instance.fields:
                if definition.is_required:
                    issue("missing_field", "Required field is omitted", field_loc, "readiness")
                continue
            value = instance.fields[definition.id]
            for message in field_problems(definition, value):
                code = (
                    "missing_field" if value == "" and definition.is_required else "invalid_field"
                )
                issue(code, message, field_loc, "readiness")
        referenced_types = (
            instance.repeat_counts.keys() | instance.overrides.get("image_types", {}).keys()
        )
        for identity in referenced_types - image_types.keys():
            issue(
                "unknown_image_type",
                "Count/override refers to unknown image type",
                replace(loc, image_type_id=identity),
            )
        if policy.mode == "pattern" and instance.output_folder.mode == "inherit":
            try:
                check_pattern(policy.pattern, field_defs.keys() | {"set_id"})
            except PatternError as exc:
                issue("invalid_folder_pattern", str(exc), loc)
        if instance.output_folder.mode == "custom":
            if problem := relative_problem(instance.output_folder.path):
                issue("invalid_set_folder", problem, loc, "readiness")
        occupied = set()
        valid_assigned = Counter()
        for assignment in instance.assignments:
            slot = (assignment.image_type_id, assignment.index)
            slot_loc = replace(loc, image_type_id=slot[0], index=slot[1])
            if slot in occupied:
                issue("duplicate_assignment", "More than one assignment for a slot", slot_loc)
            occupied.add(slot)
            if assignment.asset_id not in asset_ids:
                issue("unknown_asset", f"Unknown asset ID: {assignment.asset_id}", slot_loc)
            image_type = image_types.get(assignment.image_type_id)
            if image_type is None:
                issue("unknown_image_type", "Assignment refers to unknown image type", slot_loc)
                continue
            origin = image_type.cardinality.index_origin
            count = effective_count(instance, image_type)
            if not origin <= assignment.index < origin + count:
                issue("inactive_assignment", "Assignment index is outside active slots", slot_loc)
            elif assignment.asset_id in asset_ids:
                valid_assigned[assignment.image_type_id, assignment.index] = 1
        for image_type in template.image_types:
            type_loc = replace(loc, image_type_id=image_type.id)
            card = image_type.cardinality
            count = effective_count(instance, image_type)
            if not card.minimum <= count <= card.maximum:
                issue("invalid_count", "Active count is outside template bounds", type_loc)
            assigned = sum(1 for type_id, _ in valid_assigned if type_id == image_type.id)
            if assigned < card.minimum:
                issue(
                    "incomplete_image_type",
                    f"{assigned} assigned active slots; minimum is {card.minimum}",
                    type_loc,
                    "readiness",
                )
    return issues
