"""Typed in-memory data. Construction assumes structural validation at the boundary.

Optional ``None`` properties mean omitted JSON keys (the contracts disallow null).
Mutable project collections permit representing incomplete or inconsistent saved data;
validation reports it without dropping it. Identity is always explicitly supplied.
"""

from dataclasses import dataclass, field
from typing import Literal

type FieldValue = str | int


@dataclass(frozen=True)
class Choice:
    id: str
    label: str


@dataclass(frozen=True)
class NamingField:
    id: str
    label: str
    kind: Literal["text", "choice", "integer"]
    default: FieldValue | None = None
    required: bool | None = None
    pattern: str | None = None
    min_length: int | None = None
    max_length: int | None = None
    choices: tuple[Choice, ...] | None = None
    minimum: int | None = None
    maximum: int | None = None

    @property
    def is_required(self) -> bool:
        return self.required is not False


@dataclass(frozen=True)
class Group:
    id: str
    label: str
    parent_id: str | None = None


@dataclass(frozen=True)
class Cardinality:
    minimum: int
    maximum: int
    default_count: int
    index_origin: int


@dataclass(frozen=True)
class Numbering:
    padding: int


@dataclass(frozen=True)
class ImageRequirements:
    width: int | None = None
    height: int | None = None
    transparency: Literal["any", "required", "forbidden"] | None = None


@dataclass(frozen=True)
class ImageType:
    id: str
    label: str
    group_id: str
    filename_pattern: str
    relative_output_path: str
    cardinality: Cardinality
    numbering: Numbering
    requirements: ImageRequirements | None = None


@dataclass(frozen=True)
class TemplateMetadata:
    game: str
    edition: str
    asset_type: str
    verification: Literal["illustrative-unverified", "verified"]
    reference_urls: tuple[str, ...] | None = None
    verification_notes: str | None = None


@dataclass(frozen=True)
class Template:
    template_schema_version: int
    template_id: str
    template_version: str
    label: str
    metadata: TemplateMetadata
    fields: tuple[NamingField, ...]
    groups: tuple[Group, ...]
    image_types: tuple[ImageType, ...]


@dataclass(frozen=True)
class TemplateProvenance:
    source: str | None = None
    version: str | None = None


@dataclass(frozen=True)
class TemplateEntry:
    template: Template
    provenance: TemplateProvenance | None = None


@dataclass(frozen=True)
class PathReference:
    base: Literal["project", "absolute"]
    path: str


@dataclass(frozen=True)
class AssetReference:
    kind: Literal["local", "managed", "exported"]
    base: Literal["project", "absolute"]
    path: str
    sha256: str | None = None


@dataclass(frozen=True)
class KnownMetadata:
    size_bytes: int | None = None
    width: int | None = None
    height: int | None = None
    format: str | None = None


@dataclass(frozen=True)
class Asset:
    id: str
    original_name: str
    reference: AssetReference
    known_metadata: KnownMetadata
    provenance_url: str | None = None


@dataclass(frozen=True, order=True)
class SlotId:
    set_id: str
    image_type_id: str
    index: int


@dataclass(frozen=True)
class Assignment:
    image_type_id: str
    index: int
    asset_id: str


@dataclass(frozen=True)
class FolderPolicy:
    mode: Literal["inherit", "root", "custom", "pattern"]
    path: str | None = None
    pattern: str | None = None


@dataclass(frozen=True)
class FormatPreference:
    active: bool
    format: Literal["preserve", "png", "jpeg", "webp"]


@dataclass(frozen=True)
class ProcessingPreferences:
    active: bool


@dataclass(frozen=True)
class OutputSettings:
    root: PathReference
    default_set_folder: FolderPolicy
    output_format: FormatPreference
    processing: ProcessingPreferences


@dataclass
class SetInstance:
    id: str
    display_name: str
    template_id: str
    fields: dict[str, FieldValue]
    repeat_counts: dict[str, int]
    assignments: list[Assignment]
    output_folder: FolderPolicy
    # Inactive preferences are retained verbatim; no processing is performed.
    overrides: dict = field(default_factory=dict)


@dataclass
class Project:
    project_schema_version: int
    project_id: str
    project_name: str
    templates: list[TemplateEntry]
    output: OutputSettings
    assets: list[Asset]
    sets: list[SetInstance]
