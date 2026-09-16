"""Unit tests for include.path_utils (CWE-22 containment guards)."""
import os

import pytest

from include import path_utils
from include.path_utils import InputValidationError, PathTraversalError


def test_sanitize_id_keeps_safe_characters():
    assert path_utils.sanitize_id("1324") == "1324"
    assert path_utils.sanitize_id("CPR_VAL-1") == "CPR_VAL-1"


def test_sanitize_id_strips_traversal_characters():
    assert path_utils.sanitize_id("../1324") == "1324"


def test_sanitize_id_rejects_value_that_sanitizes_to_empty():
    with pytest.raises(InputValidationError):
        path_utils.sanitize_id("...")


def test_sanitize_filename_allows_spaces_and_extensions():
    assert (
        path_utils.sanitize_filename("PV Analysed Accounts ALL.xlsx")
        == "PV Analysed Accounts ALL.xlsx"
    )


def test_sanitize_filename_strips_path_separators():
    assert path_utils.sanitize_filename("a/b\\c.csv") == "abc.csv"


def test_safe_join_returns_absolute_path_inside_base(tmp_path):
    base = str(tmp_path)
    result = path_utils.safe_join(base, "combined", "PV Analysed Accounts ALL.xlsx")
    assert result == os.path.join(
        os.path.abspath(base), "combined", "PV Analysed Accounts ALL.xlsx"
    )


def test_safe_join_blocks_escape_via_parent_traversal(tmp_path):
    with pytest.raises(PathTraversalError):
        path_utils.safe_join(str(tmp_path), "..", "etc", "passwd")


def test_safe_open_writes_file_inside_base(tmp_path):
    with path_utils.safe_open(str(tmp_path), "out.txt", mode="w", encoding="utf-8") as fh:
        fh.write("data")
    assert (tmp_path / "out.txt").read_text(encoding="utf-8") == "data"


def test_safe_open_blocks_traversal(tmp_path):
    with pytest.raises(PathTraversalError):
        path_utils.safe_open(str(tmp_path), "..", "escape.txt")
