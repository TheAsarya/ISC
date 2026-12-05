"""Small explicit editing operations. Rejected operations leave state unchanged.

IDs are caller-supplied stable schema-valid identifiers, never derived from labels.
Readiness-invalid field values remain editable and serialisable. Clear a field with
``None`` (omit key), versus ``""`` (retain explicit empty text).
"""

from copy import deepcopy
from dataclasses import dataclass

from isc.core.issues import Issue, Location
from isc.core.models import (
    Asset,
    Assignment,
    FieldValue,
    FolderPolicy,
    FormatPreference,
    ImageType,
    OutputSettings,
    PathReference,
    ProcessingPreferences,
    Project,
    SetInstance,
    SlotId,
    SlotValue,
    Template,
    TemplateEntry,
    TemplateProvenance,
)
from isc.core.paths import relative_problem
from isc.core.slots import effective_count, generate_slots
from isc.core.validation import validate_template


@dataclass(frozen=True)
class EditResult:
    accepted: bool
    issues: tuple[Issue, ...] = ()
    affected_slots: tuple[SlotId, ...] = ()


def _reject(
    project,
    code,
    message,
    *,
    slot=None,
    set_id=None,
    image_type_id=None,
    field_id=None,
    affected=(),
):
    location = Location(
        project_id=project.project_id,
        set_id=slot.set_id if slot else set_id,
        image_type_id=slot.image_type_id if slot else image_type_id,
        index=slot.index if slot else None,
        field_id=field_id,
    )
    return EditResult(False, (Issue(code, "integrity", message, location),), tuple(affected))


def create_project(project_id: str, project_name: str, output_root: PathReference) -> Project:
    return Project(
        project_id,
        project_name,
        [],
        OutputSettings(
            deepcopy(output_root),
            FolderPolicy("pattern", pattern="{set_name}"),
            FormatPreference(False, "preserve"),
            ProcessingPreferences(False),
        ),
        [],
        [],
        project_schema_version=6,
    )


def register_template(
    project: Project, template: Template, provenance: TemplateProvenance | None = None
) -> EditResult:
    if any(entry.template.template_id == template.template_id for entry in project.templates):
        return _reject(
            project, "duplicate_id", "Template ID already registered; no implicit update"
        )
    issues = validate_template(template, Location(project_id=project.project_id))
    if issues:
        return EditResult(False, tuple(issues))
    project.templates.append(TemplateEntry(deepcopy(template), deepcopy(provenance)))
    return EditResult(True)


def register_asset(project: Project, asset: Asset) -> EditResult:
    """Register metadata/reference only; importing or checking bytes is later work."""
    if any(existing.id == asset.id for existing in project.assets):
        return _reject(project, "duplicate_id", "Asset ID already registered")
    project.assets.append(deepcopy(asset))
    return EditResult(True)


def _context(project: Project, set_id: str) -> tuple[SetInstance, Template] | None:
    instances = [instance for instance in project.sets if instance.id == set_id]
    if len(instances) != 1:
        return None
    instance = instances[0]
    entries = [
        entry for entry in project.templates if entry.template.template_id == instance.template_id
    ]
    if len(entries) != 1:
        return None
    return instance, entries[0].template


def _manual_defaults(image_type: ImageType, indices: range) -> list[SlotValue]:
    """Materialise one literal value per new slot; never derive it from its index."""
    variable = image_type.type_variable
    if variable is None or variable.default is None:
        return []
    return [SlotValue(image_type.id, index, variable.default, generated=True) for index in indices]


def add_set(project: Project, set_id: str, template_id: str) -> EditResult:
    if any(instance.id == set_id for instance in project.sets):
        return _reject(project, "duplicate_id", "Set ID already exists", set_id=set_id)
    entries = [entry for entry in project.templates if entry.template.template_id == template_id]
    if len(entries) != 1:
        return _reject(
            project, "unknown_template", "Template ID missing or ambiguous", set_id=set_id
        )
    template = entries[0].template
    issues = validate_template(template, Location(project_id=project.project_id, set_id=set_id))
    if issues:
        return EditResult(False, tuple(issues))
    used_names = {instance.display_name for instance in project.sets}
    number = 1
    while f"Set {number}" in used_names:
        number += 1
    manual_values = [
        value
        for image_type in template.image_types
        for value in _manual_defaults(
            image_type,
            range(
                image_type.cardinality.index_origin,
                image_type.cardinality.index_origin + image_type.cardinality.default_count,
            ),
        )
    ]
    project.sets.append(
        SetInstance(
            set_id,
            f"Set {number}",
            template_id,
            {f.id: f.default for f in template.fields if f.default is not None},
            {t.id: t.cardinality.default_count for t in template.image_types},
            [],
            FolderPolicy("inherit"),
            manual_values=manual_values or None,
        )
    )
    return EditResult(True)


def rename_set(project: Project, set_id: str, display_name: str) -> EditResult:
    """Change only the human label; duplicates are allowed and IDs stay stable."""
    instances = [instance for instance in project.sets if instance.id == set_id]
    if len(instances) != 1:
        return _reject(project, "invalid_edit_target", "Missing/ambiguous set", set_id=set_id)
    if not display_name.strip():
        return _reject(project, "invalid_display_name", "Enter a set display name", set_id=set_id)
    instances[0].display_name = display_name
    return EditResult(True)


def update_field(
    project: Project, set_id: str, field_id: str, value: FieldValue | None
) -> EditResult:
    context = _context(project, set_id)
    if context is None:
        return _reject(
            project, "invalid_edit_target", "Missing/ambiguous set or template", set_id=set_id
        )
    instance, template = context
    if field_id not in {f.id for f in template.fields}:
        return _reject(
            project, "unknown_field", f"Unknown field: {field_id}", set_id=set_id, field_id=field_id
        )
    if value is None:
        instance.fields.pop(field_id, None)
    else:
        instance.fields[field_id] = value
    return EditResult(True)


def assign_asset(project: Project, slot: SlotId, asset_id: str | None) -> EditResult:
    """Assign/replace an asset; None explicitly clears this slot, never other slots."""
    context = _context(project, slot.set_id)
    if context is None:
        return _reject(
            project, "invalid_edit_target", "Missing/ambiguous set or template", slot=slot
        )
    instance, template = context
    try:
        active = slot in generate_slots(instance, template)
    except ValueError:
        active = False
    if not active:
        return _reject(project, "inactive_slot", "Slot is not active", slot=slot)
    if asset_id is not None and sum(a.id == asset_id for a in project.assets) != 1:
        return _reject(project, "unknown_asset", "Asset ID missing or ambiguous", slot=slot)
    matches = [
        a
        for a in instance.assignments
        if (a.image_type_id, a.index) == (slot.image_type_id, slot.index)
    ]
    if len(matches) > 1:
        return _reject(
            project, "duplicate_assignment", "Resolve duplicate saved assignments first", slot=slot
        )
    replacement = (
        Assignment(slot.image_type_id, slot.index, asset_id) if asset_id is not None else None
    )
    if matches:
        position = instance.assignments.index(matches[0])
        if replacement is None:
            instance.assignments.pop(position)
        else:
            instance.assignments[position] = replacement
    elif replacement is not None:
        instance.assignments.append(replacement)
    if not matches or matches[0].asset_id != asset_id:
        from isc.core.processing import reset_crop

        reset_crop(instance, slot.image_type_id, slot.index)
    return EditResult(True)


def change_count(
    project: Project, set_id: str, image_type_id: str, count: int, *, confirm=False
) -> EditResult:
    context = _context(project, set_id)
    if context is None:
        return _reject(
            project, "invalid_edit_target", "Missing/ambiguous set or template", set_id=set_id
        )
    instance, template = context
    types = [t for t in template.image_types if t.id == image_type_id]
    if len(types) != 1:
        return _reject(
            project,
            "unknown_image_type",
            "Image type missing or ambiguous",
            set_id=set_id,
            image_type_id=image_type_id,
        )
    image_type = types[0]
    card = image_type.cardinality
    previous_count = effective_count(instance, image_type)
    if not card.minimum <= count <= card.maximum:
        return _reject(
            project,
            "invalid_count",
            "Count outside template bounds",
            set_id=set_id,
            image_type_id=image_type_id,
        )
    affected = sorted(
        {
            SlotId(set_id, image_type_id, a.index)
            for a in instance.assignments
            if a.image_type_id == image_type_id
            and not card.index_origin <= a.index < card.index_origin + count
        }
    )
    affected = sorted(
        set(affected)
        | {
            SlotId(set_id, image_type_id, v.index)
            for v in instance.manual_values or ()
            if v.image_type_id == image_type_id
            and v.generated is not True
            and not card.index_origin <= v.index < card.index_origin + count
        }
    )
    affected = sorted(
        set(affected)
        | {
            SlotId(set_id, image_type_id, v.index)
            for v in instance.slot_processing or ()
            if v.image_type_id == image_type_id
            and (
                v.crop is not None
                or v.remove_background is not None
                or v.background_model is not None
                or v.ai_upscale is not None
                or v.upscale_model is not None
                or v.crop_order is not None
            )
            and not card.index_origin <= v.index < card.index_origin + count
        }
    )
    if affected and not confirm:
        return _reject(
            project,
            "occupied_count_reduction",
            "Confirm removal of assignments, edited identifiers or customised processing",
            set_id=set_id,
            image_type_id=image_type_id,
            affected=affected,
        )
    # The same operation computes the review and applies a confirmed removal atomically.
    instance.assignments[:] = [
        a
        for a in instance.assignments
        if a.image_type_id != image_type_id
        or card.index_origin <= a.index < card.index_origin + count
    ]
    if instance.slot_processing is not None:
        instance.slot_processing[:] = [
            v
            for v in instance.slot_processing
            if v.image_type_id != image_type_id
            or card.index_origin <= v.index < card.index_origin + count
        ]
    if instance.manual_values is not None:
        instance.manual_values[:] = [
            v
            for v in instance.manual_values
            if v.image_type_id != image_type_id
            or card.index_origin <= v.index < card.index_origin + count
        ]
    instance.repeat_counts[image_type_id] = count
    if count > previous_count:
        existing = {(value.image_type_id, value.index) for value in instance.manual_values or ()}
        added = [
            value
            for value in _manual_defaults(
                image_type, range(card.index_origin + previous_count, card.index_origin + count)
            )
            if (value.image_type_id, value.index) not in existing
        ]
        if added:
            if instance.manual_values is None:
                instance.manual_values = []
            instance.manual_values.extend(added)
    return EditResult(True)


def change_folder(project: Project, set_id: str, policy: FolderPolicy) -> EditResult:
    context = _context(project, set_id)
    if context is None:
        return _reject(
            project, "invalid_edit_target", "Missing/ambiguous set or template", set_id=set_id
        )
    if policy.mode not in {"inherit", "root", "custom"}:
        return _reject(project, "invalid_set_folder", "Unsupported set folder mode", set_id=set_id)
    if policy.mode == "custom" and (policy.path is None or relative_problem(policy.path)):
        return _reject(
            project,
            "invalid_set_folder",
            "Custom path is not a valid relative folder",
            set_id=set_id,
        )
    if policy.pattern is not None or (policy.mode != "custom" and policy.path is not None):
        return _reject(
            project, "invalid_set_folder", "Folder mode has incompatible properties", set_id=set_id
        )
    context[0].output_folder = deepcopy(policy)
    return EditResult(True)


def update_manual_value(project: Project, slot: SlotId, value: FieldValue | None) -> EditResult:
    """Keep raw WIP values independently of assignments and immutable slot identity."""
    context = _context(project, slot.set_id)
    if context is None:
        return _reject(project, "invalid_edit_target", "Missing set/template", slot=slot)
    instance, template = context
    image_type = next((t for t in template.image_types if t.id == slot.image_type_id), None)
    if image_type is None or image_type.type_variable is None:
        return _reject(
            project, "invalid_edit_target", "Image type has no type_variable definition", slot=slot
        )
    try:
        active = slot in generate_slots(instance, template)
    except ValueError:
        active = False
    if not active:
        return _reject(project, "inactive_slot", "Slot is not active", slot=slot)
    values = [
        v
        for v in instance.manual_values or ()
        if (v.image_type_id, v.index) != (slot.image_type_id, slot.index)
    ]
    values.append(SlotValue(slot.image_type_id, slot.index, value if value is not None else ""))
    instance.manual_values = values
    return EditResult(True)
