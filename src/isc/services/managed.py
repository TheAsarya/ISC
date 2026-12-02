"""Durable project-local, content-addressed imports. No downloads or cleanup policy."""

import hashlib
import os
import stat
import tempfile
import uuid
from copy import deepcopy
from pathlib import Path

from isc.core.models import Asset, AssetReference, KnownMetadata, Project
from isc.core.operations import register_asset
from isc.services.assets import AssetError
from isc.services.projects import project_data


def _check_node(path: Path, *, directory: bool):
    info = path.lstat()
    reparse = getattr(info, "st_file_attributes", 0) & getattr(
        stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400
    )
    if stat.S_ISLNK(info.st_mode) or reparse:
        raise AssetError(f"Managed paths must not use symlinks or reparse points: {path}")
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise AssetError(f"Unexpected managed path type: {path}")


def managed_directory(project_file: Path) -> Path:
    root = project_file.absolute().parent.resolve(strict=True)
    directory = root
    for component in ("assets", "sha256"):
        directory = directory / component
        try:
            directory.mkdir()
        except FileExistsError:
            pass
        _check_node(directory, directory=True)
        if not directory.resolve(strict=True).is_relative_to(root):
            raise AssetError("Managed asset directory escapes the project")
    return directory


def _verify_target(target: Path, digest: str):
    _check_node(target, directory=False)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(target, flags)
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        current = target.lstat()
        if (opened.st_dev, opened.st_ino) != (current.st_dev, current.st_ino):
            raise AssetError("Managed target changed while being verified")
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    _check_node(target, directory=False)
    if actual != digest:
        raise AssetError(
            "Existing managed digest target is corrupt or unexpected; it was not overwritten"
        )


def _publish_exclusive(source: Path, target: Path):
    if os.name == "nt":
        # Windows rename is exclusive (existing destination raises FileExistsError).
        # This also works on Windows filesystems without hard-link support.
        os.rename(source, target)
    else:
        # POSIX rename would overwrite, so publish with an exclusive hard link instead.
        os.link(source, target)


def import_bytes(
    project: Project,
    project_file: Path,
    payload: bytes,
    original_name: str,
    *,
    provenance_url: str | None = None,
) -> Asset:
    digest = hashlib.sha256(payload).hexdigest()
    relative = "assets/sha256/" + digest
    existing = next(
        (
            asset
            for asset in project.assets
            if asset.reference.kind == "managed"
            and asset.reference.sha256 == digest
            and asset.reference.path == relative
        ),
        None,
    )
    asset = existing or Asset(
        "asset-" + uuid.uuid4().hex,
        original_name,
        AssetReference("managed", "project", relative, digest),
        KnownMetadata(size_bytes=len(payload)),
        provenance_url,
    )
    candidate = deepcopy(project)
    if existing is None:
        result = register_asset(candidate, asset)
        if not result.accepted:
            raise AssetError(result.issues[0].message)
    project_data(candidate)  # Reject malformed import metadata before touching storage.
    directory = managed_directory(project_file)
    target = directory / digest
    temporary_path = None
    try:
        if target.exists() or target.is_symlink():
            _verify_target(target, digest)
        else:
            descriptor, temporary = tempfile.mkstemp(prefix=".import-", dir=directory)
            temporary_path = Path(temporary)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            # Recheck parents immediately before exclusive publication. Unlike
            # replace(), this cannot overwrite an existing/racing digest target.
            if managed_directory(project_file) != directory:
                raise AssetError("Managed directory changed during import")
            try:
                _publish_exclusive(temporary_path, target)
            except FileExistsError:
                _verify_target(target, digest)
            _verify_target(target, digest)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    project.assets = candidate.assets
    return asset


def import_managed_file(
    project: Project, project_file: Path, source: Path, *, provenance_url: str | None = None
) -> Asset:
    before = source.stat()
    payload = source.read_bytes()
    after = source.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
    ):
        raise AssetError("Supplied managed file changed during import; retry")
    return import_bytes(project, project_file, payload, source.name, provenance_url=provenance_url)
