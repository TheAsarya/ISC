"""Local originals are referenced. Durable managed byte imports never rename originals."""

import os
import uuid
from copy import deepcopy
from pathlib import Path

from isc.core.models import Asset, AssetReference, KnownMetadata, Project, SlotId
from isc.core.operations import assign_asset, register_asset
from isc.services.persistence import path_reference, reference_path


class AssetError(ValueError):
    pass


def prepare_local_asset(project: Project, project_file: Path, source: Path) -> Asset:
    absolute = source.absolute()
    if absolute.is_dir():
        raise AssetError("Choose a single image file, not a directory")
    for asset in project.assets:
        if asset.reference.kind == "local":
            try:
                existing = reference_path(asset.reference, project_file)
                if os.path.normcase(str(existing)) == os.path.normcase(os.path.abspath(absolute)):
                    return asset
            except ValueError:
                continue
    ref = path_reference(absolute, project_file)
    return Asset(
        "asset-" + uuid.uuid4().hex,
        absolute.name,
        AssetReference("local", ref.base, ref.path),
        KnownMetadata(),
    )


def assign_local_image(project: Project, project_file: Path, slot: SlotId, source: Path) -> Asset:
    """Commit metadata and assignment together; no copy or image decoding takes place."""
    candidate = deepcopy(project)
    asset = prepare_local_asset(candidate, project_file, source)
    if not any(existing.id == asset.id for existing in candidate.assets):
        result = register_asset(candidate, asset)
        if not result.accepted:
            raise AssetError(result.issues[0].message)
    result = assign_asset(candidate, slot, asset.id)
    if not result.accepted:
        raise AssetError("; ".join(issue.message for issue in result.issues))
    project.assets = candidate.assets
    project.sets = candidate.sets
    return asset
