"""Project-file context, atomic UTF-8 saves and explicit Save As rebasing."""

import json
import os
import tempfile
from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path

from isc.core.models import AssetReference, PathReference, Project
from isc.services.contracts import load_document
from isc.services.projects import parse_project, project_data


class PersistenceError(ValueError):
    pass


@dataclass
class ProjectDocument:
    project: Project
    path: Path

    def __post_init__(self):
        self.path = self.path.absolute()


def reference_path(reference: AssetReference | PathReference, project_file: Path) -> Path:
    """Resolve against an explicit file context, not process cwd; do not require existence."""
    path = Path(reference.path)
    if reference.base == "absolute":
        if not path.is_absolute():
            raise PersistenceError("Absolute reference belongs to a different platform")
        return path
    return Path(os.path.abspath(project_file.absolute().parent / path))


def path_reference(path: Path, project_file: Path) -> PathReference:
    """Prefer portable relative paths; a Windows cross-drive path stays absolute."""
    absolute = path.absolute()
    try:
        relative = os.path.relpath(absolute, project_file.absolute().parent)
    except ValueError:
        return PathReference("absolute", str(absolute))
    return PathReference("project", Path(relative).as_posix())


def load_project(path: Path) -> ProjectDocument:
    return ProjectDocument(parse_project(load_document(path)), path)


def rebased_project(project: Project, old_file: Path, new_file: Path) -> Project:
    clone = deepcopy(project)
    if old_file.absolute().parent == new_file.absolute().parent:
        return clone
    if any(
        ref.kind == "managed"
        for asset in clone.assets
        for ref in (asset.reference, asset.original_reference)
        if ref
    ):
        raise PersistenceError(
            "Save As to another folder is not supported while managed assets are referenced. "
            "Save in the current folder; portable managed-asset relocation is not implemented."
        )
    for index, asset in enumerate(clone.assets):
        if asset.reference.base == "project":
            ref = path_reference(reference_path(asset.reference, old_file), new_file)
            clone.assets[index] = replace(
                asset, reference=replace(asset.reference, base=ref.base, path=ref.path)
            )
    for index, asset in enumerate(clone.assets):
        if asset.original_reference is not None and asset.original_reference.base == "project":
            ref = path_reference(reference_path(asset.original_reference, old_file), new_file)
            clone.assets[index] = replace(
                asset,
                original_reference=replace(asset.original_reference, base=ref.base, path=ref.path),
            )
    if clone.output.root.base == "project":
        root = path_reference(reference_path(clone.output.root, old_file), new_file)
        clone.output = replace(clone.output, root=root)
    return clone


def save_project(
    project: Project, path: Path, *, previous_path: Path | None = None
) -> ProjectDocument:
    """Publish only after a complete write. Failure preserves old file and caller model."""
    target = path.absolute()
    candidate = (
        rebased_project(project, previous_path, target)
        if previous_path is not None
        else deepcopy(project)
    )
    payload = json.dumps(project_data(candidate), ensure_ascii=False, indent=2) + "\n"
    descriptor, temporary = tempfile.mkstemp(prefix=".isc-save-", suffix=".tmp", dir=target.parent)
    temporary_path = Path(temporary)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, target)
    finally:
        temporary_path.unlink(missing_ok=True)
    return ProjectDocument(candidate, target)
