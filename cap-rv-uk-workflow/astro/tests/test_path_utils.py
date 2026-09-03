"""Unit tests for include.path_utils.

Cover the id/filename sanitizers and the safe_join containment guard (CWE-22).
"""
import os

import pytest

from include import exceptions as ce
from include import path_utils


def test_sanitize_id_keeps_safe_characters():
    assert path_utils.sanitize_id("1324") == "1324"
    assert path_utils.sanitize_id("CPR_VAL-1") == "CPR_VAL-1"


def test_sanitize_id_strips_traversal_characters():
    # dots and slashes are dropped, leaving only the safe remainder.
    assert path_utils.sanitize_id("../1324") == "1324"


def test_sanitize_id_rejects_value_that_sanitizes_to_empty():
    with pytest.raises(ce.InputValidationException):
        path_utils.sanitize_id("...")


def test_sanitize_filename_allows_dot_for_extensions():
    assert path_utils.sanitize_filename("CPRVAL.Jul.csv") == "CPRVAL.Jul.csv"


def test_sanitize_filename_strips_path_separators():
    assert path_utils.sanitize_filename("a/b\\c.csv") == "abc.csv"


def test_sanitize_filename_rejects_empty_result():
    with pytest.raises(ce.InputValidationException):
        path_utils.sanitize_filename("/\\")


def test_safe_join_returns_absolute_path_inside_base(tmp_path):
    base = str(tmp_path)
    result = path_utils.safe_join(base, "1324", "CPRVAL.csv")
    assert result == os.path.join(os.path.abspath(base), "1324", "CPRVAL.csv")


def test_safe_join_allows_the_base_directory_itself(tmp_path):
    base = str(tmp_path)
    assert path_utils.safe_join(base) == os.path.abspath(base)


def test_safe_join_blocks_escape_via_parent_traversal(tmp_path):
    with pytest.raises(ce.PathTraversalException):
        path_utils.safe_join(str(tmp_path), "..", "etc", "passwd")


def test_safe_join_blocks_absolute_path_escape(tmp_path):
    # An absolute component would resolve outside the base directory.
    with pytest.raises(ce.PathTraversalException):
        path_utils.safe_join(str(tmp_path), os.path.abspath(os.sep + "etc"))


# ─── safe_open ────────────────────────────────────────────────────────────────

def test_safe_open_reads_file_inside_base(tmp_path):
    (tmp_path / "f.txt").write_text("hello", encoding="utf-8")
    with path_utils.safe_open(str(tmp_path), "f.txt", encoding="utf-8") as fh:
        assert fh.read() == "hello"


def test_safe_open_writes_file_inside_base(tmp_path):
    with path_utils.safe_open(str(tmp_path), "out.txt", mode="w", encoding="utf-8") as fh:
        fh.write("data")
    assert (tmp_path / "out.txt").read_text(encoding="utf-8") == "data"


def test_safe_open_blocks_traversal(tmp_path):
    with pytest.raises(ce.PathTraversalException):
        path_utils.safe_open(str(tmp_path), "..", "escape.txt")


# ─── safe_listdir ─────────────────────────────────────────────────────────────

def test_safe_listdir_lists_directory_inside_base(tmp_path):
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    (tmp_path / "b.txt").write_text("y", encoding="utf-8")
    assert sorted(path_utils.safe_listdir(str(tmp_path))) == ["a.txt", "b.txt"]


def test_safe_listdir_blocks_traversal(tmp_path):
    with pytest.raises(ce.PathTraversalException):
        path_utils.safe_listdir(str(tmp_path), "..")


# ─── safe_rmtree ──────────────────────────────────────────────────────────────

def test_safe_rmtree_deletes_directory_inside_base(tmp_path):
    target = tmp_path / "sub"
    target.mkdir()
    (target / "f.txt").write_text("x", encoding="utf-8")
    path_utils.safe_rmtree(str(tmp_path), "sub")
    assert not target.exists()


def test_safe_rmtree_blocks_traversal(tmp_path):
    with pytest.raises(ce.PathTraversalException):
        path_utils.safe_rmtree(str(tmp_path), "..", "somewhere")
