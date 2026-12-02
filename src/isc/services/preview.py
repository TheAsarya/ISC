"""Read a project and report structure, semantics and lexical previews; never export."""

import argparse
import json
from pathlib import Path

from jsonschema import ValidationError

from isc.core.codec import to_data
from isc.core.planning import build_plan
from isc.services.contracts import load_document
from isc.services.projects import parse_project


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        project = parse_project(load_document(args.path))
    except ValidationError as error:
        parser.exit(1, f"Structural validation: FAILED: {error.message}\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Document loading: FAILED: {error}\n")
    plan = build_plan(project)
    integrity = [issue for issue in plan.issues if issue.category == "integrity"]
    print("Structural validation: passed")
    print(f"Semantic integrity: {'FAILED' if integrity else 'passed'}")
    print("Preview only: no export, file-existence checks, or image inspection performed.")
    print("Extensions remain unresolved; stored metadata and filenames are not decoding evidence.")
    print("Source availability and image validity: unchecked.")
    print(f"Output root: {json.dumps(to_data(plan.output_root))}")
    for item in plan.completion:
        print(
            f"Completion {item.set_id}/{item.image_type_id}: "
            f"{item.assigned}/{item.active} assigned, "
            f"minimum {item.minimum}, {'met' if item.complete else 'unmet'} (assignments only)"
        )
    for entry in plan.entries:
        codes = sorted({issue.code for issue in entry.issues})
        print(
            f"{entry.slot.set_id}/{entry.slot.image_type_id}/{entry.slot.index}: "
            f"asset={entry.asset_id or '<unassigned>'} -> "
            f"{entry.destination_preview or '<unresolved naming>'}; "
            f"{'lexically ready' if entry.lexically_ready else 'unresolved/blocked'} "
            f"[{', '.join(codes)}]"
        )
    for issue in plan.issues:
        print(
            f"{issue.category}:{issue.code} {json.dumps(to_data(issue.location))}: {issue.message}"
        )
    if integrity:
        parser.exit(2)


if __name__ == "__main__":
    main()
