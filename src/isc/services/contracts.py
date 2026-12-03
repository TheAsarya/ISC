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


def describe_validation_error(error: ValidationError) -> str:
    """Present the document location and problem without dumping schema internals."""
    path = ""
    for component in error.absolute_path:
        path += f"[{component}]" if isinstance(component, int) else f".{component}"
    problem = (
        "Does not match an allowed definition; check its kind, properties and constraints"
        if error.validator in {"oneOf", "anyOf"}
        else error.message
    )
    return f"{path.lstrip('.') or 'document'}: {problem}"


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
        parser.exit(1, f"{describe_validation_error(error)}\n")
    print(f"Valid {args.kind} structure: {args.path}")
