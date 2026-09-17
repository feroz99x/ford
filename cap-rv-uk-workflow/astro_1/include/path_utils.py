"""Path-safety helpers for local filesystem writes (CWE-22 / CWE-73).

Each helper builds the path and checks containment in the same function so
SAST taint analysis sees the guard next to the sink.
"""
import os
import re
import shutil


class InputValidationError(Exception):
    """Caller-supplied path/id failed validation."""


class PathTraversalError(InputValidationError):
    """Resolved path escaped its allowed base directory (CWE-22)."""


def sanitize_id(value):
    """Keep only safe id characters so a value like '../x' can't escape a dir."""
    cleaned = re.sub(r"[^a-zA-Z0-9_\-]", "", str(value))
    if not cleaned:
        raise InputValidationError(f"Invalid id after sanitization: {value!r}")
    return cleaned


def sanitize_filename(filename):
    """Keep only safe filename characters (adds '.' to the id set) to block traversal."""
    cleaned = re.sub(r"[^a-zA-Z0-9_\-\. ]", "", str(filename))
    if not cleaned.strip():
        raise InputValidationError(f"Invalid filename after sanitization: {filename!r}")
    return cleaned.strip()


def _blocked_part(part: str) -> bool:
    if part in ("", "."):
        return True
    if part == "..":
        return True
    if os.path.isabs(part):
        return True
    return False


def _assert_parts_safe(*parts):
    if any(_blocked_part(str(part)) for part in parts):
        raise PathTraversalError(
            f"Path traversal blocked: {os.path.join(*parts)!r}"
        )


def safe_join(base_dir, *parts):
    """Join *parts under base_dir and confirm the result stays inside it."""
    _assert_parts_safe(*parts)
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts))
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise PathTraversalError(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    return resolved


def safe_open(base_dir, *parts, mode="r", **kwargs):
    """Open a file resolved safely under base_dir (CWE-22).

    Path build + containment guard live in this function so the ``open`` sink
    sits next to its guard for SAST taint analysis.
    """
    _assert_parts_safe(*parts)
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts))
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise PathTraversalError(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    return open(resolved, mode, **kwargs)


def safe_makedirs(base_dir, *parts):
    """Create a directory resolved safely under base_dir."""
    _assert_parts_safe(*parts)
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts)) if parts else base
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise PathTraversalError(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    os.makedirs(resolved, exist_ok=True)
    return resolved


def safe_listdir(base_dir, *parts):
    """List a directory resolved safely under base_dir."""
    _assert_parts_safe(*parts)
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts)) if parts else base
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise PathTraversalError(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    return os.listdir(resolved)


def safe_rmtree(base_dir, *parts, ignore_errors=False):
    """Recursively delete a directory resolved safely under base_dir."""
    _assert_parts_safe(*parts)
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts))
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise PathTraversalError(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    shutil.rmtree(resolved, ignore_errors=ignore_errors)
