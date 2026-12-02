"""Structural validation only: no domain evaluation or source-file access."""

import argparse
import json
import tomllib
from importlib.resources import files
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker, ValidationError

KINDS = ("application", "template", "project")


def schema_for(kind: str) -> dict:
    if kind not in KINDS:
        raise ValueError(f"Unknown contract kind: {kind}")
    resource = files("isc.schemas").joinpath(f"{kind}.schema.json")
    return json.loads(resource.read_text(encoding="utf-8"))


def validate(kind: str, data: object) -> None:
    """Raise jsonschema.ValidationError on malformed parsed data, without I/O."""
    Draft202012Validator(schema_for(kind), format_checker=FormatChecker()).validate(data)


def load_document(path: Path) -> object:
    with path.open("rb") as stream:
        if path.suffix == ".toml":
            return tomllib.load(stream)
        return json.load(stream)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        validate(args.kind, load_document(args.path))
    except (OSError, ValueError, tomllib.TOMLDecodeError) as error:
        parser.exit(1, f"{error}\n")
    except ValidationError as error:
        parser.exit(1, f"{error.message} (at {list(error.absolute_path)})\n")
    print(f"Valid {args.kind} structure: {args.path}")
