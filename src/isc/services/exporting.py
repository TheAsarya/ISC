"""Fresh-source export review, conservative filesystem execution and web retention.

Copy or verified pixel processing; core naming plans never authorise filesystem writes.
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

from isc.core.image_status import image_status
from isc.core.issues import Location
from isc.core.models import AssetReference
from isc.core.paths import relative_problem
from isc.core.planning import ExtensionResolution, build_plan
from isc.core.processing import effective_recipe, processing_geometry
from isc.services.imaging import Inspection, image_issues, inspect_image, source_signature
from isc.services.managed import _check_node, _publish_exclusive, _verify_target
from isc.services.persistence import ProjectDocument, path_reference, reference_path, save_project
from isc.services.processing import ENCODINGS, RENDERS, needs_pixels, will_process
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


def destination_context(document, item, *, primary=True):
    """The same ownership exception at review, preflight and final publication."""
    if not primary:
        return {}
    asset = next(a for a in document.project.assets if a.id == item.asset_id)
    return {
        "owner_asset_id": asset.id,
        "exported_source": item.source
        if asset.reference.kind == "exported" and asset.original_reference is None
        else None,
        "exported_output": reference_path(asset.reference, document.path)
        if asset.is_derivative and asset.original_reference
        else None,
    }


def checked_destination(
    root, relative, document, *, owner_asset_id=None, exported_source=None, exported_output=None
):
    root = root.absolute()
    target = root / relative

    def conflict(category, path, detail=""):
        raise ValueError(
            f"Conflict [{category}]\nDestination: {target.absolute()}"
            f"\nConflicting path: {path.absolute()}" + (f"\n{detail}" if detail else "")
        )

    if problem := relative_problem(relative, allow_dot=False):
        conflict("unsafe destination", root, problem)
    try:
        reject_links(target)
    except ValueError as error:
        conflict("link/reparse point", target, str(error))
    resolved_root, resolved = root.resolve(strict=False), target.resolve(strict=False)
    if not resolved.is_relative_to(resolved_root) or resolved == resolved_root:
        conflict("outside output root", root)
    managed = document.path.parent / "assets"
    managed_root = managed.resolve(strict=False)
    if resolved.is_relative_to(managed_root):
        conflict("project-managed storage", managed)
    if same_path(target, document.path):
        conflict("project file", document.path)
    assignments = defaultdict(list)
    for instance in document.project.sets:
        for assignment in instance.assignments:
            assignments[assignment.asset_id].append(
                f"{instance.id}/{assignment.image_type_id}/{assignment.index}"
            )
    for asset in document.project.assets:
        for ref in (asset.reference, asset.original_reference):
            if ref is None:
                continue
            source = reference_path(ref, document.path)
            owned_storage = source.resolve(strict=False).is_relative_to(managed_root)
            if asset.id not in assignments and not owned_storage:
                continue  # Historical metadata does not reserve unrelated output paths.
            if not same_path(target, source):
                continue
            same_owner = asset.id == owner_asset_id and not owned_storage
            if same_owner and ref is asset.reference and ref.kind == "exported":
                # Exact owned paths only, never a hardlink alias or another asset's source.
                exact = str(target.absolute()).casefold() == str(source.absolute()).casefold()
                if exact and asset.is_derivative and asset.original_reference and exported_output:
                    if (
                        str(target.absolute()).casefold()
                        == str(exported_output.absolute()).casefold()
                    ):
                        continue
                if exact and asset.original_reference is None and exported_source:
                    if (
                        str(target.absolute()).casefold()
                        == str(exported_source.absolute()).casefold()
                    ):
                        continue  # Verification/identical skip only; publisher forbids writes.
            category = (
                "project-managed storage alias"
                if owned_storage
                else "retained original"
                if ref is asset.original_reference
                else "assigned source"
            )
            conflict(
                category,
                source,
                f"Asset: {asset.id}; "
                f"slots: {', '.join(assignments[asset.id]) or 'managed ownership'}",
            )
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
    recipe: object | None = None
    processed: bool = False
    output_digest: str | None = None
    output_description: str = "Untouched complete original"
    information: list[str] = field(default_factory=list)

    output_warnings: list[str] = field(default_factory=list)
    output_information: list[str] = field(default_factory=list)
    requirements: object | None = None
    source_inspection: object | None = None
    predicted_size: tuple[int, int] | None = None

    @property
    def all_warnings(self):
        return tuple(dict.fromkeys([*self.warnings, *self.output_warnings]))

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


def prepare_export(
    document,
    set_ids=None,
    cancel=None,
    progress=lambda value, message: None,
    *,
    inspections=None,
    preview_cache=None,
):
    """Inspect scope only; resolve claims/recipes without generating any output pixels."""
    document = ProjectDocument(deepcopy(document.project), document.path)
    project = document.project
    supplied = inspections or {}
    resolutions, inspections, states, failures = {}, {}, {}, {}
    by_source = {}
    assets = {asset.id: asset for asset in project.assets}
    scoped_assets = {
        a.asset_id
        for instance in project.sets
        if set_ids is None or instance.id in set_ids
        for a in instance.assignments
    }
    selected_assets = [asset for asset in project.assets if asset.id in scoped_assets]
    # Stored metadata supplies lightweight out-of-scope naming hints, never fresh inspection.
    for asset in project.assets:
        if asset.id not in scoped_assets and asset.known_metadata.format:
            suffix = Path((asset.original_reference or asset.reference).path).suffix
            hint = ExtensionResolution(asset.known_metadata.format, suffix or None)
            resolutions[asset.id] = (
                hint if hint.resolved() else ExtensionResolution(asset.known_metadata.format)
            )
    for index, asset in enumerate(selected_assets):
        check_cancel(cancel)
        progress(
            int(index * 70 / max(1, len(selected_assets))), f"Inspecting {asset.original_name}"
        )
        try:
            source = reference_path(asset.original_reference or asset.reference, document.path)
            signature = source_signature(source)
            key = (str(source.absolute()), signature)
            result = by_source.get(key) or supplied.get(asset.id)
            if result is None or result.status != "ready" or result.signature != signature:
                result = (
                    preview_cache.get(source, preview=False).inspection
                    if preview_cache is not None
                    else inspect_image(source, preview_edge=0).inspection
                )
            by_source[key] = result
            if result.status != "ready" or result.extension is None:
                raise ValueError(result.message or "Source cannot be inspected")
            state = file_state(source)
            if result.signature is None or (
                result.signature.device,
                result.signature.inode,
                result.signature.size,
                result.signature.mtime_ns,
                result.signature.ctime_ns,
            ) != (state.device, state.inode, state.size, state.modified, state.changed):
                raise ValueError("Source changed during inspection")
            resolutions[asset.id], inspections[asset.id], states[asset.id] = (
                result.extension,
                result,
                state,
            )
        except (OSError, ValueError) as error:
            failures[asset.id] = str(error)
    recipes = {}
    for instance in project.sets:
        template = next(
            (
                e.template
                for e in project.templates
                if e.template.template_id == instance.template_id
            ),
            None,
        )
        if template is None:
            continue
        for assignment in instance.assignments:
            from isc.core.models import SlotId

            slot = SlotId(instance.id, assignment.image_type_id, assignment.index)
            image_type = next(
                (t for t in template.image_types if t.id == assignment.image_type_id), None
            )
            inspection = inspections.get(assignment.asset_id)
            scoped = set_ids is None or instance.id in set_ids
            if not scoped:
                asset = assets.get(assignment.asset_id)
                inspection = asset.known_metadata if asset else None
            if not image_type or inspection is None or inspection.format is None:
                continue
            recipe = effective_recipe(project, instance, image_type, assignment.index)
            processed = (
                will_process(recipe, inspection.format, inspection.width, inspection.height)
                if inspection.width and inspection.height
                else needs_pixels(recipe, inspection.format)
            )
            recipes[slot] = (recipe, processed)
            if processed:
                resolutions[slot] = ExtensionResolution(
                    inspection.format if recipe.format == "preserve" else ENCODINGS[recipe.format]
                )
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
        image_type = next(
            t
            for t in templates[instance.template_id].image_types
            if t.id == entry.slot.image_type_id
        )
        item.recipe = effective_recipe(project, instance, image_type, entry.slot.index)
        item.output_description = (
            f"Requested format {item.recipe.format} ({item.recipe.format_origin}); "
            f"AI upscale {item.recipe.ai_upscale} ({item.recipe.upscale_model}); "
            f"crop {item.recipe.crop_order} processing; resize {item.recipe.resize}; "
            f"remove background {item.recipe.remove_background} "
            f"({item.recipe.background_model})"
        )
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
        original_ref = asset.original_reference or asset.reference
        if asset.web_original and original_ref.kind == "managed":
            if item.retention == "discard":
                item.warnings.append(
                    "Untouched managed original will be discarded only after verified output "
                    "and saved references"
                )
        elif item.retention != "keep":
            item.information.append(
                "Original remains at its source; retention only removes managed web bytes"
            )
        if (
            sum(a.id == asset.id for a in project.assets) != 1
            or sum(s.id == instance.id for s in project.sets) != 1
        ):
            item.blockers.append("Ambiguous stable source/set identity")
            continue
        item.source = reference_path(asset.original_reference or asset.reference, document.path)
        if asset.id in failures:
            item.blockers.append(failures[asset.id])
            continue
        item.source_state = states[asset.id]
        item.recipe, item.processed = recipes.get(entry.slot, (item.recipe, False))
        from isc.core.processing import processing_limit_problem

        try:
            problem = processing_limit_problem(
                inspections[asset.id].width, inspections[asset.id].height, item.recipe
            )
        except ValueError as error:
            problem = str(error)
        if problem:
            item.blockers.append(problem)
        item.output_digest = None if item.processed else item.source_state.digest
        if asset.is_derivative and asset.original_reference is None and item.processed:
            item.blockers.append(
                "Untouched original was discarded; assign an original before processing again"
            )
            continue
        if asset.is_derivative and asset.original_reference is None:
            item.warnings.append(
                "Untouched original discarded; copying existing derivative without reprocessing"
            )
        image_type = next(
            t
            for t in templates[instance.template_id].image_types
            if t.id == entry.slot.image_type_id
        )
        inspection = item.source_inspection = inspections[asset.id]
        item.requirements = image_type.requirements
        item.information.append(
            f"Source observation: {inspection.width}×{inspection.height} {inspection.format}; "
            f"transparency: {inspection.has_transparency}; {inspection.representative}"
        )
        item.information.extend(
            "Source observation: " + i.message
            for i in image_issues(
                inspection,
                item.requirements,
                Location(set_id=instance.id, image_type_id=image_type.id),
            )
        )
        status = image_status(
            inspection.width,
            inspection.height,
            inspection.format,
            inspection.has_transparency,
            item.recipe,
            item.requirements,
        )
        item.output_warnings = list(status.warnings)
        item.output_information = ["Prediction: " + status.details]
        try:
            geometry = processing_geometry(inspection.width, inspection.height, item.recipe)
            item.predicted_size = geometry.output_size
            if any(
                final > working
                for final, working in zip(geometry.resized_size, geometry.cropped_size, strict=True)
            ):
                item.warnings.append(
                    "Insufficient effective source resolution: final resizing enlarges "
                    f"{geometry.cropped_size[0]}×{geometry.cropped_size[1]} working pixels to "
                    f"{geometry.resized_size[0]}×{geometry.resized_size[1]}."
                )
        except ValueError:
            pass  # The existing hard-limit/geometry blocker already explains this.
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
                "duplicate_slot_processing",
                "invalid_crop",
            }
        ]
        if unsafe:
            item.blockers.extend(unsafe)
            continue
        try:
            item.destination = root.absolute() / entry.relative_destination
            item.destination = checked_destination(
                root,
                entry.relative_destination,
                document,
                **destination_context(document, item),
            )
            item.destination_state = optional_state(item.destination)
            if item.destination_state:
                item.existing = (
                    "unknown"
                    if item.processed
                    else "identical"
                    if item.destination_state.digest == item.output_digest
                    else "different"
                )
            unknown_claims = [
                e
                for e in plan.entries
                if e.asset_id
                and e.slot != entry.slot
                and e.relative_destination is None
                and e.destination_preview
                and e.destination_preview.endswith(".{ext}")
            ]
            possible_claim = any(
                e.destination_preview[:-6].casefold()
                == entry.relative_destination.rsplit(".", 1)[0].casefold()
                for e in unknown_claims
            )
            item.duplicate_claim = (
                claims[entry.relative_destination.casefold()] > 1 or possible_claim
            )
            if item.duplicate_claim:
                item.warnings.append(
                    "Multiple project slots claim or may claim this destination; "
                    "explicitly select one writer or skip"
                )
            if (
                asset.web_original
                and (asset.original_reference or asset.reference).kind == "managed"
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


def publish_copy(
    review,
    item,
    destination,
    relative,
    expected,
    *,
    replace_existing,
    cancel=None,
    generated=None,
    progress=lambda value, message: None,
):
    """Sibling temporary copy with source/target rechecks and exclusive new-file publication."""
    check_cancel(cancel)
    processed = item.processed and destination == item.destination
    wanted = item.output_digest if processed else item.source_state.digest
    context = destination_context(review.document, item, primary=destination == item.destination)
    exported_source = context.get("exported_source")
    checked = checked_destination(review.root, relative, review.document, **context)
    if optional_state(review.document.path) != review.project_state:
        raise ValueError("Project file changed since review; review again")
    if checked != destination:
        raise ValueError("Destination changed")
    current = optional_state(destination)
    if file_state(item.source) != item.source_state:
        raise ValueError("Source changed since review; review again")
    if exported_source is not None and (
        str(destination.absolute()).casefold() == str(exported_source.absolute()).casefold()
    ):
        if current == expected and current and current.digest == wanted:
            return "identical"
        raise ValueError("Exported source changed since review; review again")
    if current != expected:
        # Sharing a single verified archive across successful assignments is intentional.
        if not processed and current and current.digest == wanted:
            return "identical"
        raise ValueError("Destination changed since review; review again")
    if current and current.digest == wanted:
        return "identical"
    if current is not None and not replace_existing:
        raise ValueError("Different existing content requires explicit replacement")
    destination.parent.mkdir(parents=True, exist_ok=True)
    checked_destination(review.root, relative, review.document, **context)
    descriptor, temporary = tempfile.mkstemp(
        prefix=".isc-export-", suffix=".tmp", dir=destination.parent
    )
    os.close(descriptor)
    temporary = Path(temporary)
    try:
        progress(-1, "Writing verified output")
        if processed:
            if generated is None or not generated.payload:
                raise ValueError("Generated output is unavailable")
            with temporary.open("wb") as stream:
                stream.write(generated.payload)
                stream.flush()
                os.fsync(stream.fileno())
        else:
            shutil.copy2(item.source, temporary)
        check_cancel(cancel)
        if file_state(temporary).digest != wanted or file_state(item.source) != item.source_state:
            raise ValueError("Source changed or copied bytes failed verification")
        checked_destination(review.root, relative, review.document, **context)
        if optional_state(destination) != expected:
            raise ValueError("Destination changed during copying")
        if optional_state(review.document.path) != review.project_state:
            raise ValueError("Project file changed during export; review again")
        if expected is None:
            _publish_exclusive(temporary, destination)
        else:
            os.replace(temporary, destination)
        if file_state(destination).digest != wanted:
            raise ValueError("Published output failed verification")
        return "written"
    finally:
        temporary.unlink(missing_ok=True)


def record_output_findings(item, properties):
    """Use verified renderer properties, or content-verified unchanged source inspection."""
    requirements = item.requirements
    known_alpha = properties.has_transparency
    dimension_requirements = (
        replace(requirements, transparency=None)
        if requirements and known_alpha is None
        else requirements
    )
    output = Inspection(
        "ready",
        format=properties.format,
        width=properties.width,
        height=properties.height,
        has_transparency=known_alpha,
    )
    findings = [
        "Output: " + issue.message
        for issue in image_issues(
            output,
            dimension_requirements,
            Location(),
        )
    ]
    if requirements:
        if (
            requirements.width
            and requirements.height
            and (output.width * requirements.height != output.height * requirements.width)
        ):
            findings.append("Output aspect ratio differs from the recommendation.")
        if known_alpha is None and requirements.transparency in {"required", "forbidden"}:
            findings.append("Output transparency could not be verified against the recommendation.")
    if item.predicted_size and (output.width, output.height) != item.predicted_size:
        findings.append(
            f"Unexpected output geometry {output.width}×{output.height}; "
            f"predicted {item.predicted_size[0]}×{item.predicted_size[1]}."
        )
    item.output_warnings = findings  # Replace predictions, never unrelated/encoder warnings.
    item.output_information = [
        f"Verified output: {output.width}×{output.height} {output.format}; "
        f"transparency: {'unknown' if known_alpha is None else known_alpha}",
    ]
    if requirements and not findings:
        item.output_information.append("Verified output meets template image recommendations.")


def apply_retention(review, successful, result):
    """Rebind only successful web assignments, save first, then remove unneeded managed bytes."""
    candidate = deepcopy(review.document.project)
    affected, paths = set(), {}
    for item in successful:
        asset = next(a for a in candidate.assets if a.id == item.asset_id)
        original = asset.original_reference or asset.reference
        managed_web = bool(asset.web_original and original.kind == "managed")
        if not item.processed and (not managed_web or item.retention == "keep"):
            continue
        target = item.archive if managed_web and item.retention == "archive" else item.destination
        try:
            if item.processed and file_state(item.destination).digest != item.output_digest:
                raise ValueError("Processed output changed before reference saving")
            expected = item.source_state.digest if target == item.archive else item.output_digest
            if file_state(target).digest != expected:
                raise ValueError("Replacement original/output is no longer verified")
            original_ref = None
            if item.processed:
                if not managed_web or item.retention == "keep":
                    original_ref = original
                elif item.retention == "archive":
                    archived = path_reference(item.archive, review.document.path)
                    original_ref = AssetReference("exported", archived.base, archived.path)
                output = path_reference(item.destination, review.document.path)
                ref = AssetReference("exported", output.base, output.path)
            else:
                output = path_reference(target, review.document.path)
                ref = AssetReference("exported", output.base, output.path)
            if (
                ref == asset.reference
                and original_ref == asset.original_reference
                and bool(asset.is_derivative) == item.processed
            ):
                continue
            replacement = replace(
                asset,
                id="asset-" + uuid.uuid4().hex,
                reference=ref,
                original_reference=original_ref,
                is_derivative=item.processed or None,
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
            if managed_web and item.retention != "keep":
                paths[asset.id] = (item.source, original.sha256)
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
    review,
    decisions,
    *,
    partial=False,
    cancel=None,
    progress=lambda value, message: None,
    execution=None,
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
        label = (
            f"Exporting image {index + 1}/{len(review.items)}\n{item.slot.image_type_id} / "
            f"{item.destination.name if item.destination else item.key}"
        )

        def activity(value, message, index=index, label=label):
            progress(
                -1 if value < 0 else int(index * 100 / max(1, len(review.items))),
                label + "\n" + message,
            )

        activity(-1, "Checking reviewed source and destination")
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
                generated = None
                checked_destination(
                    review.root,
                    item.relative,
                    review.document,
                    **destination_context(review.document, item),
                )
                if optional_state(review.document.path) != review.project_state:
                    raise ValueError("Project file changed since review; review again")
                if item.processed:
                    if file_state(item.source) != item.source_state:
                        raise ValueError("Source changed since review; review again")
                    if optional_state(item.destination) != item.destination_state:
                        raise ValueError("Destination changed since review; review again")
                    generated = RENDERS.render(
                        item.source, item.recipe, cancel, activity, execution=execution
                    )
                    check_cancel(cancel)
                    item.processed = generated.processed
                    item.output_digest = (
                        hashlib.sha256(generated.payload).hexdigest()
                        if generated.payload
                        else item.source_state.digest
                    )
                    item.output_description = (
                        f"{generated.format} {generated.width}x{generated.height}; "
                        f"{generated.representative}; "
                        f"AI upscale {item.recipe.ai_upscale} ({item.recipe.upscale_model}); "
                        f"{generated.upscale_notice}; "
                        f"resize {item.recipe.resize}; removal {item.recipe.remove_background} "
                        f"({item.recipe.background_model})"
                    )
                    item.warnings.extend(generated.warnings)
                status = publish_copy(
                    review,
                    item,
                    item.destination,
                    item.relative,
                    item.destination_state,
                    replace_existing=decision == "replace",
                    cancel=cancel,
                    generated=generated,
                    progress=activity,
                )
                properties = (
                    generated if generated and generated.processed else item.source_inspection
                )
                if properties is not None:
                    record_output_findings(item, properties)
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
                            progress=lambda value, message, activity=activity: activity(
                                value, "Original archive: " + message
                            ),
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
                        progress(
                            int((index + 1) * 100 / max(1, len(review.items))),
                            label + "\nArchive failed",
                        )
                        continue
                successful.append(item)
            except Cancelled as error:
                outcome = ExportOutcome(item.key, "cancelled", str(item.destination), str(error))
            except Exception as error:
                outcome = ExportOutcome(item.key, "failed", str(item.destination), str(error))
        result.outcomes.append(outcome)
        progress(int((index + 1) * 100 / max(1, len(review.items))), label + "\n" + outcome.status)
    progress(-1, "Saving verified references / retaining originals")
    apply_retention(review, successful, result)
    progress(100, result.summary())
    return result
