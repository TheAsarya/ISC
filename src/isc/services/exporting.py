"""Fresh-source export review, conservative filesystem execution and web retention.

Copy-only; core naming plans never authorise these writes. No source renaming/conversion.
"""

import hashlib
import os
import shutil
import stat
import tempfile
import uuid
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass, field, replace
from pathlib import Path

from isc.core.issues import Location
from isc.core.models import AssetReference
from isc.core.paths import relative_problem
from isc.core.planning import build_plan
from isc.services.imaging import image_issues, inspect_image
from isc.services.managed import _check_node, _publish_exclusive, _verify_target
from isc.services.persistence import ProjectDocument, path_reference, reference_path, save_project
from isc.services.web_import import Cancelled, check_cancel


@dataclass(frozen=True)
class FileState:
    device: int
    inode: int
    size: int
    modified: int
    changed: int
    digest: str


def file_state(path):
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Not a regular file: {path}")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        after = os.fstat(stream.fileno())
    current = path.stat()

    def signature(s):
        return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

    # Windows path stat and handle fstat expose different ctime meanings. Compare
    # handle identity/size/mtime, and compare the path's own ctime before/after.
    if (
        signature(info)[:4] != signature(opened)[:4]
        or signature(opened) != signature(after)
        or signature(after)[:4] != signature(current)[:4]
        or signature(info) != signature(current)
    ):
        raise ValueError(f"File changed during verification: {path}")
    return FileState(*signature(current), digest)


def optional_state(path):
    try:
        return file_state(path)
    except FileNotFoundError:
        return None


def reject_links(path):
    for node in [*reversed(path.absolute().parents), path.absolute()]:
        try:
            info = node.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"Output paths must not use links/reparse points: {node}")


def same_path(left, right):
    if str(left.resolve(strict=False)).casefold() == str(right.resolve(strict=False)).casefold():
        return True
    try:
        return os.path.samefile(left, right)
    except (OSError, ValueError):
        return False


def checked_destination(root, relative, document, *, exported_source=None):
    if problem := relative_problem(relative, allow_dot=False):
        raise ValueError(problem)
    root = root.absolute()
    target = root / relative
    reject_links(target)
    resolved_root, resolved = root.resolve(strict=False), target.resolve(strict=False)
    if not resolved.is_relative_to(resolved_root) or resolved == resolved_root:
        raise ValueError("Destination escapes the output root")
    managed = document.path.parent / "assets"
    if resolved.is_relative_to(managed.resolve(strict=False)):
        raise ValueError("Export must not overwrite project managed storage")
    if same_path(target, document.path):
        raise ValueError("Destination aliases a source or project file")
    for asset in document.project.assets:
        for ref in (asset.reference, asset.original_reference):
            if ref is not None:
                source = reference_path(ref, document.path)
                if same_path(target, source):
                    # A rebound exported original may already be its exact destination.
                    # This exception authorises verification/skip only, never a write.
                    if (
                        ref is asset.reference
                        and ref.kind == "exported"
                        and exported_source is not None
                        and str(target.absolute()).casefold()
                        == str(source.absolute()).casefold()
                        == str(exported_source.absolute()).casefold()
                    ):
                        continue
                    raise ValueError("Destination aliases a source or project file")
    return target


def retention_policy(project, instance):
    override = instance.overrides.get("web_original_retention", "inherit")
    return project.web_original_retention if override == "inherit" else override


@dataclass
class ExportItem:
    slot: object
    asset_id: str | None
    source: Path | None
    destination: Path | None
    relative: str | None
    source_state: FileState | None = None
    destination_state: FileState | None = None
    warnings: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    duplicate_claim: bool = False
    existing: str = "new"
    retention: str = "keep"
    archive: Path | None = None
    archive_relative: str | None = None
    archive_state: FileState | None = None

    @property
    def key(self):
        return f"{self.slot.set_id}/{self.slot.image_type_id}/{self.slot.index}"


@dataclass
class ExportReview:
    document: ProjectDocument
    root: Path
    items: list[ExportItem]
    project_state: FileState | None


@dataclass(frozen=True)
class ExportOutcome:
    key: str
    status: str
    destination: str
    message: str = ""


@dataclass
class ExportResult:
    outcomes: list[ExportOutcome]
    document: ProjectDocument
    retention_errors: list[str] = field(default_factory=list)

    @property
    def complete(self):
        return (
            not self.retention_errors
            and bool(self.outcomes)
            and all(o.status in {"written", "identical"} for o in self.outcomes)
        )

    def summary(self):
        counts = Counter(o.status for o in self.outcomes)
        return (
            ("Complete" if self.complete else "Partial / incomplete")
            + ": "
            + ", ".join(f"{key} {value}" for key, value in counts.items())
        )


def prepare_export(document, set_ids=None, cancel=None, progress=lambda value, message: None):
    """Inspect every assigned source freshly, then select scope while retaining cross-set claims."""
    document = ProjectDocument(deepcopy(document.project), document.path)
    project = document.project
    resolutions, inspections, states, failures = {}, {}, {}, {}
    assets = {asset.id: asset for asset in project.assets}
    for index, asset in enumerate(project.assets):
        check_cancel(cancel)
        progress(int(index * 70 / max(1, len(project.assets))), f"Inspecting {asset.original_name}")
        try:
            source = reference_path(asset.reference, document.path)
            result = inspect_image(source).inspection
            if result.status != "ready" or result.extension is None:
                raise ValueError(result.message or "Source cannot be inspected")
            state = file_state(source)
            if result.signature is None or (
                result.signature.size,
                result.signature.mtime_ns,
                result.signature.ctime_ns,
            ) != (state.size, state.modified, state.changed):
                raise ValueError("Source changed during inspection")
            resolutions[asset.id], inspections[asset.id], states[asset.id] = (
                result.extension,
                result,
                state,
            )
        except (OSError, ValueError) as error:
            failures[asset.id] = str(error)
    plan = build_plan(project, resolutions)
    root = reference_path(project.output.root, document.path)
    instances = {s.id: s for s in project.sets}
    templates = {e.template.template_id: e.template for e in project.templates}
    claims = Counter(
        e.relative_destination.casefold()
        for e in plan.entries
        if e.asset_id and e.relative_destination
    )
    items = []
    for entry in plan.entries:
        if set_ids is not None and entry.slot.set_id not in set_ids:
            continue
        check_cancel(cancel)
        asset = assets.get(entry.asset_id)
        instance = instances[entry.slot.set_id]
        item = ExportItem(
            entry.slot,
            entry.asset_id,
            None,
            None,
            entry.relative_destination,
            retention=retention_policy(project, instance),
        )
        items.append(item)
        item.warnings = list(
            dict.fromkeys(
                i.message
                for i in entry.issues
                if i.code
                not in {"unassigned_slot", "unresolved_extension", "destination_collision"}
            )
        )
        if asset is None:
            item.blockers.append("No unambiguous source assignment")
            continue
        if (
            sum(a.id == asset.id for a in project.assets) != 1
            or sum(s.id == instance.id for s in project.sets) != 1
        ):
            item.blockers.append("Ambiguous stable source/set identity")
            continue
        item.source = reference_path(asset.reference, document.path)
        if asset.id in failures:
            item.blockers.append(failures[asset.id])
            continue
        item.source_state = states[asset.id]
        image_type = next(
            t
            for t in templates[instance.template_id].image_types
            if t.id == entry.slot.image_type_id
        )
        item.warnings.extend(
            i.message
            for i in image_issues(
                inspections[asset.id],
                image_type.requirements,
                Location(set_id=instance.id, image_type_id=image_type.id),
            )
        )
        if entry.relative_destination is None:
            item.blockers.append("A required filename/folder substitution is unresolved")
            continue
        # Domain warnings do not authorise unsafe names, and do not blanket-block unused fields.
        unsafe = [
            i.message
            for i in entry.issues
            if i.code
            in {
                "invalid_destination",
                "invalid_naming_pattern",
                "invalid_filename_pattern",
                "invalid_type_variable",
            }
        ]
        if unsafe:
            item.blockers.extend(unsafe)
            continue
        try:
            item.destination = checked_destination(
                root,
                entry.relative_destination,
                document,
                exported_source=item.source if asset.reference.kind == "exported" else None,
            )
            item.destination_state = optional_state(item.destination)
            if item.destination_state:
                item.existing = (
                    "identical"
                    if item.destination_state.digest == item.source_state.digest
                    else "different"
                )
            item.duplicate_claim = claims[entry.relative_destination.casefold()] > 1
            if item.duplicate_claim:
                item.warnings.append(
                    "Multiple project slots claim this destination; "
                    "explicitly select one writer or skip"
                )
            if (
                asset.web_original
                and asset.reference.kind == "managed"
                and item.retention == "archive"
            ):
                suffix = resolutions[asset.id].resolved()
                relative = "/".join(
                    p
                    for p in (
                        entry.set_folder,
                        "_originals",
                        f"{item.source_state.digest}.{suffix}",
                    )
                    if p and p != "."
                )
                archive = checked_destination(root, relative, document)
                state = optional_state(archive)
                if state is not None and state.digest != item.source_state.digest:
                    relative = relative[: -len(suffix) - 1] + "-" + uuid.uuid4().hex + "." + suffix
                    archive = checked_destination(root, relative, document)
                    state = None
                item.archive, item.archive_relative, item.archive_state = archive, relative, state
        except (OSError, ValueError) as error:
            item.blockers.append(str(error))
    progress(100, "Review ready; no output files written")
    return ExportReview(document, root, items, optional_state(document.path))


def publish_copy(review, item, destination, relative, expected, *, replace_existing, cancel=None):
    """Sibling temporary copy with source/target rechecks and exclusive new-file publication."""
    check_cancel(cancel)
    asset = next(a for a in review.document.project.assets if a.id == item.asset_id)
    exported_source = item.source if asset.reference.kind == "exported" else None
    checked = checked_destination(
        review.root, relative, review.document, exported_source=exported_source
    )
    if checked != destination:
        raise ValueError("Destination changed")
    current = optional_state(destination)
    if file_state(item.source) != item.source_state:
        raise ValueError("Source changed since review; review again")
    if exported_source is not None and (
        str(destination.absolute()).casefold() == str(exported_source.absolute()).casefold()
    ):
        if current == expected and current and current.digest == item.source_state.digest:
            return "identical"
        raise ValueError("Exported source changed since review; review again")
    if current != expected:
        # Sharing a single verified archive across successful assignments is intentional.
        if current and current.digest == item.source_state.digest:
            return "identical"
        raise ValueError("Destination changed since review; review again")
    if current and current.digest == item.source_state.digest:
        return "identical"
    if current is not None and not replace_existing:
        raise ValueError("Different existing content requires explicit replacement")
    destination.parent.mkdir(parents=True, exist_ok=True)
    checked_destination(review.root, relative, review.document)
    descriptor, temporary = tempfile.mkstemp(
        prefix=".isc-export-", suffix=".tmp", dir=destination.parent
    )
    os.close(descriptor)
    temporary = Path(temporary)
    try:
        shutil.copy2(item.source, temporary)
        check_cancel(cancel)
        if (
            file_state(temporary).digest != item.source_state.digest
            or file_state(item.source) != item.source_state
        ):
            raise ValueError("Source changed or copied bytes failed verification")
        checked_destination(review.root, relative, review.document)
        if optional_state(destination) != expected:
            raise ValueError("Destination changed during copying")
        if expected is None:
            _publish_exclusive(temporary, destination)
        else:
            os.replace(temporary, destination)
        if file_state(destination).digest != item.source_state.digest:
            raise ValueError("Published output failed verification")
        return "written"
    finally:
        temporary.unlink(missing_ok=True)


def apply_retention(review, successful, result):
    """Rebind only successful web assignments, save first, then remove unneeded managed bytes."""
    candidate = deepcopy(review.document.project)
    affected, paths = set(), {}
    for item in successful:
        asset = next(a for a in candidate.assets if a.id == item.asset_id)
        if not asset.web_original or asset.reference.kind != "managed" or item.retention == "keep":
            continue
        target = item.archive if item.retention == "archive" else item.destination
        try:
            if file_state(target).digest != item.source_state.digest:
                raise ValueError("Replacement original is no longer verified")
            ref = path_reference(target, review.document.path)
            replacement = replace(
                asset,
                id="asset-" + uuid.uuid4().hex,
                reference=AssetReference("exported", ref.base, ref.path),
            )
            candidate.assets.append(replacement)
            instance = next(s for s in candidate.sets if s.id == item.slot.set_id)
            instance.assignments[:] = [
                replace(a, asset_id=replacement.id)
                if (a.image_type_id, a.index) == (item.slot.image_type_id, item.slot.index)
                else a
                for a in instance.assignments
            ]
            affected.add(asset.id)
            paths[asset.id] = (item.source, asset.reference.sha256)
        except (OSError, ValueError) as error:
            result.retention_errors.append(f"{item.key}: original retained: {error}")
    if not affected:
        return
    referenced = {a.asset_id for s in candidate.sets for a in s.assignments}
    candidate.assets[:] = [
        a for a in candidate.assets if a.id not in affected or a.id in referenced
    ]
    try:
        if optional_state(review.document.path) != review.project_state:
            raise ValueError("Project file changed externally during export")
        saved = save_project(candidate, review.document.path)
    except Exception as error:
        result.retention_errors.append(
            f"Project save failed; all working originals retained: {error}"
        )
        return
    result.document = saved
    retained_paths = {
        str(reference_path(ref, saved.path).resolve(strict=False)).casefold()
        for a in saved.project.assets
        for ref in (a.reference, a.original_reference)
        if ref
    }
    for path, digest in paths.values():
        if str(path.resolve(strict=False)).casefold() in retained_paths:
            continue
        try:
            if digest is None or path.name != digest or path.parent.name != "sha256":
                raise ValueError("Refused to remove an unexpected managed path")
            _verify_target(path, digest)
            _check_node(path.parent, directory=True)
            if not path.resolve(strict=True).is_relative_to(
                saved.path.parent.resolve(strict=True) / "assets" / "sha256"
            ):
                raise ValueError("Managed removal escapes project storage")
            path.unlink()
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as error:
            result.retention_errors.append(f"Managed source retained: {error}")


def execute_export(
    review, decisions, *, partial=False, cancel=None, progress=lambda value, message: None
):
    if any(
        value not in {"copy", "replace", "identical", "skip", "review", "omit"}
        for value in decisions.values()
    ):
        raise ValueError("Unknown export decision")
    if not partial and any(
        i.blockers or decisions.get(i.key) in {None, "review", "skip", "omit"} for i in review.items
    ):
        raise ValueError("Resolve every entry or explicitly review and enable partial export")
    writers = defaultdict(list)
    for item in review.items:
        if decisions.get(item.key) in {"copy", "replace", "identical"} and item.destination:
            writers[str(item.destination).casefold()].append(item)
    if any(len(group) > 1 for group in writers.values()):
        raise ValueError(
            "Duplicate destination claims need one explicit writer; skip the other claims"
        )
    result = ExportResult([], review.document)
    successful = []
    for index, item in enumerate(review.items):
        decision = decisions.get(item.key, "review")
        progress(int(index * 100 / max(1, len(review.items))), f"Exporting {item.key}")
        if cancel is not None and cancel.is_set():
            outcome = ExportOutcome(
                item.key, "cancelled", str(item.destination or ""), "Not written"
            )
        elif item.blockers:
            outcome = ExportOutcome(
                item.key, "omitted", str(item.destination or ""), "; ".join(item.blockers)
            )
        elif decision == "omit":
            outcome = ExportOutcome(
                item.key,
                "omitted",
                str(item.destination or ""),
                "Explicitly omitted from reviewed scope",
            )
        elif decision in {"skip", "review"}:
            outcome = ExportOutcome(
                item.key,
                "skipped",
                str(item.destination or ""),
                "Skipped by choice / unresolved review",
            )
        else:
            try:
                status = publish_copy(
                    review,
                    item,
                    item.destination,
                    item.relative,
                    item.destination_state,
                    replace_existing=decision == "replace",
                    cancel=cancel,
                )
                outcome = ExportOutcome(item.key, status, str(item.destination))
                if item.archive is not None:
                    try:
                        archive_status = publish_copy(
                            review,
                            item,
                            item.archive,
                            item.archive_relative,
                            item.archive_state,
                            replace_existing=False,
                            cancel=cancel,
                        )
                        result.outcomes.append(
                            ExportOutcome(
                                item.key + "/_original", archive_status, str(item.archive)
                            )
                        )
                    except Exception as error:
                        result.outcomes.append(
                            ExportOutcome(
                                item.key + "/_original",
                                "cancelled" if isinstance(error, Cancelled) else "failed",
                                str(item.archive),
                                str(error),
                            )
                        )
                        result.retention_errors.append(
                            f"{item.key}: archive incomplete; original retained: {error}"
                        )
                        result.outcomes.append(outcome)
                        continue
                successful.append(item)
            except Cancelled as error:
                outcome = ExportOutcome(item.key, "cancelled", str(item.destination), str(error))
            except Exception as error:
                outcome = ExportOutcome(item.key, "failed", str(item.destination), str(error))
        result.outcomes.append(outcome)
    apply_retention(review, successful, result)
    progress(100, result.summary())
    return result
