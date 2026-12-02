"""Pure lexical Windows-targeted destination checks. No filesystem guarantees."""

import re
from pathlib import PurePosixPath, PureWindowsPath

DEVICES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
DEVICES |= {prefix + digit for prefix in ("COM", "LPT") for digit in "123456789¹²³"}


def is_absolute_reference(path: str) -> bool:
    """References may describe POSIX or Windows originals without resolving them."""
    return PureWindowsPath(path).is_absolute() or PurePosixPath(path).is_absolute()


def reference_base_matches(base: str, path: str) -> bool:
    if base == "absolute":
        return is_absolute_reference(path)
    # C:relative and \root-relative depend on ambient drive state, not project base.
    return not is_absolute_reference(path) and not PureWindowsPath(path).anchor


def output_root_problem(path: str) -> str | None:
    """The configured root may be external/parent-relative; child destinations may not."""
    parsed = PureWindowsPath(path)
    for part in parsed.parts:
        if part == parsed.anchor or part in (".", ".."):
            continue
        if problem := component_problem(part):
            return problem
    return None


def component_problem(name: str) -> str | None:
    if not name or name in (".", ".."):
        return "Empty, dot or upward-traversing path component"
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
        return "Invalid Windows filename character or injected separator"
    if name.endswith((".", " ")):
        return "Trailing dots/spaces are invalid Windows output names"
    if name.split(".", 1)[0].rstrip(" ").upper() in DEVICES:
        return "Reserved Windows device name"
    return None


def relative_problem(path: str, *, allow_dot: bool = True) -> str | None:
    if path == "." and allow_dot:
        return None
    if PureWindowsPath(path).anchor or "\\" in path:
        return "Relative destinations cannot be absolute, drive-qualified, or use backslashes"
    for part in path.split("/"):
        if problem := component_problem(part):
            return problem
    return None


def join_relative(*parts: str) -> str:
    """Join already checked components, omitting explicit no-folder values."""
    return "/".join(part for part in parts if part and part != ".")
