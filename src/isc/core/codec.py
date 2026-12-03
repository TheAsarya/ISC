"""Lossless JSON-compatible data conversion, without validation or file access."""

from copy import deepcopy
from dataclasses import fields, is_dataclass

from isc.core.models import (
    Asset,
    AssetReference,
    Assignment,
    Cardinality,
    Choice,
    CropRect,
    FolderPolicy,
    FormatPreference,
    Group,
    ImageRequirements,
    ImageType,
    KnownMetadata,
    NamingField,
    Numbering,
    OutputSettings,
    PathReference,
    ProcessingPreferences,
    Project,
    SetInstance,
    SlotProcessing,
    SlotValue,
    Template,
    TemplateEntry,
    TemplateMetadata,
    TemplateProvenance,
    TypeVariable,
)


def to_data(value):
    """Return detached data, retaining omitted versus explicitly empty properties."""
    if is_dataclass(value):
        return {
            f.name: to_data(v) for f in fields(value) if (v := getattr(value, f.name)) is not None
        }
    if isinstance(value, dict):
        return {k: to_data(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [to_data(v) for v in value]
    return deepcopy(value)


def template_from_data(data: dict) -> Template:
    """Decode structurally validated data; never consult external template sources."""
    data = deepcopy(data)
    metadata = data.pop("metadata", None)
    if metadata is not None and "reference_urls" in metadata:
        metadata["reference_urls"] = tuple(metadata["reference_urls"])
    naming_fields = []
    for item in data.pop("fields"):
        if "choices" in item:
            item["choices"] = tuple(Choice(**choice) for choice in item["choices"])
        naming_fields.append(NamingField(**item))
    groups = tuple(Group(**item) for item in data.pop("groups"))
    image_types = []
    for item in data.pop("image_types"):
        item["cardinality"] = Cardinality(**item["cardinality"])
        item["numbering"] = Numbering(**item["numbering"])
        if "requirements" in item:
            item["requirements"] = ImageRequirements(**item["requirements"])
        if "type_variable" in item:
            item["type_variable"] = TypeVariable(**item["type_variable"])
        image_types.append(ImageType(**item))
    return Template(
        **data,
        metadata=TemplateMetadata(**metadata) if metadata is not None else None,
        fields=tuple(naming_fields),
        groups=groups,
        image_types=tuple(image_types),
    )


def project_from_data(data: dict) -> Project:
    """Preserve inconsistent references and WIP values for explicit validation."""
    data = deepcopy(data)
    templates = [
        TemplateEntry(
            template=template_from_data(t["template"]),
            provenance=TemplateProvenance(**t["provenance"]) if "provenance" in t else None,
        )
        for t in data.pop("templates")
    ]
    output = data.pop("output")
    output = OutputSettings(
        root=PathReference(**output["root"]),
        default_set_folder=FolderPolicy(**output["default_set_folder"]),
        output_format=FormatPreference(**output["output_format"]),
        processing=ProcessingPreferences(**output["processing"]),
    )
    assets = []
    for item in data.pop("assets"):
        item["reference"] = AssetReference(**item["reference"])
        if "original_reference" in item:
            item["original_reference"] = AssetReference(**item["original_reference"])
        item["known_metadata"] = KnownMetadata(**item["known_metadata"])
        if "web_origins" in item:
            item["web_origins"] = tuple(item["web_origins"])
        assets.append(Asset(**item))
    sets = []
    for item in data.pop("sets"):
        item["assignments"] = [Assignment(**a) for a in item["assignments"]]
        item["output_folder"] = FolderPolicy(**item["output_folder"])
        if "manual_values" in item:
            item["manual_values"] = [SlotValue(**v) for v in item["manual_values"]]
        if "slot_processing" in item:
            item["slot_processing"] = [
                SlotProcessing(**{**v, "crop": CropRect(**v["crop"])})
                if "crop" in v
                else SlotProcessing(**v)
                for v in item["slot_processing"]
            ]
        sets.append(SetInstance(**item))
    return Project(**data, templates=templates, output=output, assets=assets, sets=sets)
