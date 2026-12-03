"""Inspectable lexical destination plans; no decoding, existence checks or writes."""

from collections import defaultdict
from dataclasses import dataclass, field

from isc.core.issues import Issue, Location
from isc.core.models import AssetReference, PathReference, Project, SlotId
from isc.core.naming import (
    PatternError,
    check_filename_pattern,
    check_pattern,
    placeholders,
    render,
)
from isc.core.paths import component_problem, join_relative, relative_problem
from isc.core.processing import effective_recipe
from isc.core.slots import effective_count
from isc.core.validation import manual_value_usable, validate_project

FORMAT_EXTENSIONS = {
    "PNG": ("png",),
    "JPEG": ("jpg", "jpeg", "jfif", "jpe"),
    "WEBP": ("webp",),
    "GIF": ("gif",),
    "BMP": ("bmp",),
    "TIFF": ("tif", "tiff"),
    "TGA": ("tga",),
    "ICO": ("ico",),
    "AVIF": ("avif",),
}


@dataclass(frozen=True)
class ExtensionResolution:
    """Explicit service-supplied content format; optional existing suffix to preserve.

    This is an assertion by the caller, not evidence that core decoded any bytes.
    Omit this object when inspection has not established trustworthy information.
    """

    format: str
    extension: str | None = None

    def resolved(self) -> str | None:
        canonical_format = {"JPG": "JPEG", "JFIF": "JPEG"}.get(
            self.format.upper(), self.format.upper()
        )
        aliases = FORMAT_EXTENSIONS.get(canonical_format)
        if aliases is None:
            return None
        if self.extension is None:
            return aliases[0]
        suffix = self.extension.removeprefix(".")
        return suffix if suffix.lower() in aliases else None


@dataclass(frozen=True)
class Completion:
    set_id: str
    image_type_id: str
    active: int
    assigned: int
    minimum: int

    @property
    def complete(self) -> bool:
        """Assignment count only, not source availability or image validity."""
        return self.assigned >= self.minimum


@dataclass
class PlanEntry:
    slot: SlotId
    asset_id: str | None
    source: AssetReference | None
    relative_destination: str | None
    destination_preview: str | None
    issues: list[Issue] = field(default_factory=list)
    set_folder: str | None = None

    @property
    def lexically_ready(self) -> bool:
        return (
            self.asset_id is not None
            and self.relative_destination is not None
            and not any(i.code != "manual_constraint" for i in self.issues)
        )


@dataclass(frozen=True)
class DestinationPlan:
    project_id: str
    output_root: PathReference
    entries: tuple[PlanEntry, ...]
    completion: tuple[Completion, ...]
    issues: tuple[Issue, ...]


def build_plan(
    project: Project, extensions: dict[str, ExtensionResolution] | None = None
) -> DestinationPlan:
    """Plan all sets using effective formats and explicit content resolutions.

    Asset resolutions describe originals; per-slot resolutions describe processed outputs.
    Relative destinations exclude the explicitly based output root, retained separately.
    Even a lexically-ready entry still needs Stage 3/6 inspection/execution checks.
    """
    extensions = extensions or {}
    semantic = validate_project(project)
    issues = list(semantic)
    entries = []
    completion = []
    templates = {entry.template.template_id: entry.template for entry in project.templates}
    assets = {asset.id: asset for asset in project.assets}
    for instance in sorted(project.sets, key=lambda item: item.id):
        template = templates.get(instance.template_id)
        if template is None:
            continue
        field_ids = {f.id for f in template.fields}
        for image_type in template.image_types:
            card = image_type.cardinality
            count = effective_count(instance, image_type)
            if not card.minimum <= count <= card.maximum or card.index_origin < 0:
                continue  # Integrity issue is retained; invalid counts are never coerced.
            assigned_indices = {
                a.index
                for a in instance.assignments
                if a.image_type_id == image_type.id
                and a.asset_id in assets
                and card.index_origin <= a.index < card.index_origin + count
            }
            completion.append(
                Completion(instance.id, image_type.id, count, len(assigned_indices), card.minimum)
            )
            for index in range(card.index_origin, card.index_origin + count):
                slot = SlotId(instance.id, image_type.id, index)
                location = Location(
                    project.project_id, instance.id, template.template_id, image_type.id, index
                )
                applicable = [
                    i
                    for i in semantic
                    if (
                        i.location.set_id in (None, instance.id)
                        and i.location.template_id in (None, template.template_id)
                        and i.location.image_type_id in (None, image_type.id)
                        and i.location.index in (None, index)
                    )
                ]
                matches = [
                    a
                    for a in instance.assignments
                    if (a.image_type_id, a.index) == (image_type.id, index)
                ]
                asset_id = matches[0].asset_id if len(matches) == 1 else None
                asset = assets.get(asset_id)
                entry = PlanEntry(
                    slot, asset_id, asset.reference if asset else None, None, None, applicable
                )
                entries.append(entry)

                def problem(code, message, entry=entry, location=location):
                    issue = Issue(code, "readiness", message, location)
                    entry.issues.append(issue)
                    issues.append(issue)

                if asset_id is None:
                    problem("unassigned_slot", "No unambiguous asset assigned to this slot")
                recipe = effective_recipe(project, instance, image_type, index)
                resolution = extensions.get(slot, extensions.get(asset_id))
                if slot not in extensions and recipe.format != "preserve":
                    resolution = ExtensionResolution(recipe.format.upper())
                extension = resolution.resolved() if resolution is not None else None
                if extension is None:
                    problem(
                        "unresolved_extension",
                        "No trustworthy matching format/extension resolution",
                    )
                values = dict(instance.fields)
                values.update(
                    index=str(index).zfill(image_type.numbering.padding), ext=extension or "{ext}"
                )
                try:
                    if any(
                        i.code in {"invalid_type_variable", "invalid_filename_pattern"}
                        for i in applicable
                    ):
                        continue  # Retain the single template error; do not cascade per slot.
                    check_filename_pattern(image_type.filename_pattern, field_ids)
                    if "type_variable" in placeholders(image_type.filename_pattern):
                        manual = [
                            v.value
                            for v in instance.manual_values or ()
                            if (v.image_type_id, v.index) == (image_type.id, index)
                        ]
                        if len(manual) != 1 or not manual_value_usable(
                            image_type.type_variable, manual[0]
                        ):
                            raise KeyError("type_variable")
                        if any(c in str(manual[0]) for c in "/\\"):
                            raise PatternError("Manual identifier injects a path separator")
                        values["type_variable"] = manual[0]
                    used_fields = placeholders(image_type.filename_pattern) & field_ids
                    for name in used_fields:
                        if name in values and any(c in str(values[name]) for c in "/\\"):
                            raise PatternError(f"Field {name} injects a path separator")
                    filename = render(image_type.filename_pattern, values)
                    folder_policy = instance.output_folder
                    if folder_policy.mode == "inherit":
                        folder_policy = project.output.default_set_folder
                    folder = ""
                    if folder_policy.mode == "custom":
                        folder = folder_policy.path
                    elif folder_policy.mode == "pattern":
                        check_pattern(folder_policy.pattern, field_ids | {"set_id", "set_name"})
                        folder_values = dict(
                            instance.fields, set_id=instance.id, set_name=instance.display_name
                        )
                        if "set_name" in placeholders(folder_policy.pattern):
                            if problem_text := component_problem(instance.display_name):
                                raise PatternError(
                                    f"Set name {instance.display_name!r}: {problem_text}"
                                )
                        for name in placeholders(folder_policy.pattern) & field_ids:
                            if name in folder_values and any(
                                c in str(folder_values[name]) for c in "/\\"
                            ):
                                raise PatternError(f"Folder field {name} injects a path separator")
                        folder = render(folder_policy.pattern, folder_values)
                    elif folder_policy.mode != "root":
                        raise PatternError("Unsupported effective folder mode")
                    entry.set_folder = folder
                    entry.destination_preview = join_relative(
                        folder, image_type.relative_output_path, filename
                    )
                    if extension is not None:
                        entry.relative_destination = entry.destination_preview
                    path_problem = (
                        component_problem(filename)
                        or (relative_problem(folder) if folder_policy.mode != "root" else None)
                        or relative_problem(image_type.relative_output_path)
                    )
                    if path_problem:
                        problem("invalid_destination", path_problem)
                except KeyError as exc:
                    problem(
                        "unresolved_naming_value", f"Omitted field needed for naming: {exc.args[0]}"
                    )
                except PatternError as exc:
                    problem("invalid_naming_pattern", str(exc))

    destinations = defaultdict(list)
    for entry in entries:
        if entry.asset_id is not None and entry.relative_destination is not None:
            destinations[entry.relative_destination.casefold()].append(entry)
    for destination, claims in sorted(destinations.items()):
        if len(claims) < 2:
            continue
        for entry in claims:
            issue = Issue(
                "destination_collision",
                "readiness",
                f"{len(claims)} slots claim case-insensitive destination {destination}",
                Location(
                    project.project_id,
                    entry.slot.set_id,
                    image_type_id=entry.slot.image_type_id,
                    index=entry.slot.index,
                ),
            )
            entry.issues.append(issue)
            issues.append(issue)
    return DestinationPlan(
        project.project_id, project.output.root, tuple(entries), tuple(completion), tuple(issues)
    )
