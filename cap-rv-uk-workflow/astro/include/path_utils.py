"""Input-sanitizing and path-safety helpers shared by the operators.

Small ``re``-based sanitizers that strip caller-supplied ids / filenames down to
safe characters, plus ``safe_join`` / ``safe_open`` / ``safe_listdir`` /
``safe_rmtree`` which each build a path AND check containment in the same
function, so every filesystem sink (join / open / listdir / rmtree) sits right
next to its guard. This keeps SAST taint analysis satisfied even when the
helpers are imported by the operators.
"""
import os
import re
import shutil

from include import exceptions as ce


def sanitize_id(value):
    """Keep only safe id characters so a value like '../x' can't escape a dir."""
    cleaned = re.sub(r"[^a-zA-Z0-9_\-]", "", str(value))
    if not cleaned:
        raise ce.InputValidationException(f"Invalid id after sanitization: {value!r}")
    return cleaned


def sanitize_filename(filename):
    """Keep only safe filename characters (adds '.' to the id set) to block traversal."""
    cleaned = re.sub(r"[^a-zA-Z0-9_\-\.]", "", str(filename))
    if not cleaned:
        raise ce.InputValidationException(f"Invalid filename after sanitization: {filename!r}")
    return cleaned


def safe_join(base_dir, *parts):
    """Join *parts under base_dir and confirm the result stays inside it (CWE-22).

    The path is both built AND checked here so the ``os.path.join`` sink and its
    containment guard live in the same function; this keeps SAST taint analysis
    satisfied even though the helper is imported by the operators.
    """
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts))
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise ce.PathTraversalException(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    return resolved


def safe_open(base_dir, *parts, mode="r", **kwargs):
    """Open a file resolved safely under base_dir (CWE-22).

    The path is built AND checked here so the ``open`` sink and its containment
    guard live in the same function (proven to satisfy the SAST taint check when
    imported).
    """
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts))
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise ce.PathTraversalException(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    return open(resolved, mode, **kwargs)


def safe_listdir(base_dir, *parts):
    """List a directory resolved safely under base_dir (CWE-22).

    The path is built AND checked here so the ``os.listdir`` sink and its guard
    live in the same function.
    """
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts))
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise ce.PathTraversalException(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    return os.listdir(resolved)


def safe_rmtree(base_dir, *parts, ignore_errors=False):
    """Recursively delete a directory resolved safely under base_dir (CWE-22).

    The path is built AND checked here so the ``shutil.rmtree`` deletion sink and
    its containment guard live in the same function (proven to satisfy the SAST
    taint check when imported).
    """
    base = os.path.abspath(base_dir)
    resolved = os.path.abspath(os.path.join(base, *parts))
    if not (resolved == base or resolved.startswith(base + os.sep)):
        raise ce.PathTraversalException(
            f"Path traversal blocked: {os.path.join(*parts)!r} under {base_dir!r}"
        )
    shutil.rmtree(resolved, ignore_errors=ignore_errors)

