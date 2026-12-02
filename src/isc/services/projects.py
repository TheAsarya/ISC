"""Structural validation boundary for model/data conversion; persistence is a separate adapter."""

from isc.core.codec import project_from_data, template_from_data, to_data
from isc.core.models import Project, Template
from isc.services.contracts import validate


def parse_project(data: dict) -> Project:
    validate("project", data)
    return project_from_data(data)


def parse_template(data: dict) -> Template:
    validate("template", data)
    return template_from_data(data)


def project_data(project: Project) -> dict:
    data = to_data(project)
    validate("project", data)
    return data
