"""Literal brace substitution, never Python format evaluation or sanitisation."""

import re


class PatternError(ValueError):
    pass


def tokens(pattern: str) -> tuple[tuple[bool, str], ...]:
    """Parse text and exact identifiers. Escaped/nested braces and format specs fail."""
    result = []
    position = 0
    for match in re.finditer(r"\{([^{}]*)\}", pattern):
        literal = pattern[position : match.start()]
        if "{" in literal or "}" in literal:
            raise PatternError("Unbalanced or nested braces")
        result.append((False, literal))
        name = match[1]
        if not re.fullmatch(r"[a-z][a-z0-9._-]*", name):
            raise PatternError(f"Unsupported placeholder {{{name}}}")
        result.append((True, name))
        position = match.end()
    tail = pattern[position:]
    if "{" in tail or "}" in tail:
        raise PatternError("Unbalanced or nested braces")
    result.append((False, tail))
    return tuple(result)


def placeholders(pattern: str) -> set[str]:
    return {text for is_token, text in tokens(pattern) if is_token}


def check_pattern(pattern: str, allowed: set[str]) -> None:
    unknown = placeholders(pattern) - allowed
    if unknown:
        raise PatternError(f"Unknown placeholders: {', '.join(sorted(unknown))}")


def check_filename_pattern(pattern: str, field_ids: set[str], *, manual: bool = False) -> None:
    check_pattern(pattern, field_ids | {"index", "ext"} | ({"type_variable"} if manual else set()))
    if not pattern.endswith(".{ext}") or pattern.count("{ext}") != 1:
        raise PatternError("A filename must end in exactly one .{ext} suffix")


def render(pattern: str, values: dict[str, str | int]) -> str:
    """Missing values raise KeyError; dot/hyphen IDs are exact dictionary keys."""
    return "".join(str(values[text]) if is_token else text for is_token, text in tokens(pattern))
