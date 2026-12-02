"""Stable issue categories and locations for integrity and export readiness."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Location:
    project_id: str | None = None
    set_id: str | None = None
    template_id: str | None = None
    image_type_id: str | None = None
    index: int | None = None
    field_id: str | None = None


@dataclass(frozen=True)
class Issue:
    code: str
    category: Literal["integrity", "readiness"]
    message: str
    location: Location
