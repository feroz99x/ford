"""Unit tests for the pure helpers in plugins.cap_to_gcs_operator.

Covers filename/date parsing, positional schema comparison, the CSV readers,
the file-filter, and the schema/row-count validation. Network (SOAP, GCS) and
the orchestration entrypoint are not exercised here.
"""
import re

import pytest

from include import exceptions as ce
from plugins import cap_to_gcs_operator as c


# ─── _extract_cap_date ────────────────────────────────────────────────────────

def test_extract_cap_date_parses_leading_yyyymmdd():
    assert c._extract_cap_date("20260601-BlackBook-CSV.zip") == "2026-06-01"


def test_extract_cap_date_falls_back_to_today_when_no_date_prefix():
    result = c._extract_cap_date("BlackBook.zip")
    # Falls back to today's date in the same YYYY-MM-DD shape.
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", result)


# ─── _compare_schema_fields ───────────────────────────────────────────────────

def _fields(*pairs):
    return [{"name": n, "type": t} for n, t in pairs]


def test_compare_schema_fields_identical_returns_no_errors():
    baseline = _fields(("CapCode", "String"), ("CapId", "Int32"))
    assert c._compare_schema_fields(baseline, list(baseline)) == []


def test_compare_schema_fields_detects_count_mismatch_and_extra_field():
    baseline = _fields(("CapCode", "String"))
    actual = _fields(("CapCode", "String"), ("Extra", "Int32"))
    errors = c._compare_schema_fields(baseline, actual)
    assert any("Field count mismatch" in e for e in errors)
    assert any("NEW field" in e for e in errors)


def test_compare_schema_fields_detects_missing_field():
    baseline = _fields(("CapCode", "String"), ("CapId", "Int32"))
    actual = _fields(("CapCode", "String"))
    errors = c._compare_schema_fields(baseline, actual)
    assert any("MISSING from actual" in e for e in errors)


def test_compare_schema_fields_detects_name_and_type_mismatch():
    baseline = _fields(("CapCode", "String"))
    actual = _fields(("WrongName", "Int32"))
    errors = c._compare_schema_fields(baseline, actual)
    assert any("name mismatch" in e for e in errors)
    assert any("type mismatch" in e for e in errors)


# ─── CSV readers ──────────────────────────────────────────────────────────────

def test_read_schema_csv_parses_fields_and_skips_blank_names(tmp_path):
    path = tmp_path / "CPRVAL.Jun.schema.csv"
    path.write_text("FieldName,FieldType\nCapCode,String\nCapId,Int32\n,String\n", encoding="utf-8")
    assert c._read_schema_csv(str(path)) == [
        {"name": "CapCode", "type": "String"},
        {"name": "CapId", "type": "Int32"},
    ]


def test_read_metadata_csv_parses_key_value_pairs(tmp_path):
    path = tmp_path / "CPRVAL.Jun.metadata.csv"
    path.write_text("Key,Value\nTotal Records,100\nFilename,CPRVAL.Jun.csv\n", encoding="utf-8")
    metadata = c._read_metadata_csv(str(path))
    assert metadata["Total Records"] == "100"
    assert metadata["Filename"] == "CPRVAL.Jun.csv"


def test_count_csv_rows_ignores_blank_lines(tmp_path):
    path = tmp_path / "CPRVAL.Jun.csv"
    path.write_text("row1\nrow2\n\nrow3\n", encoding="utf-8")
    assert c._count_csv_rows(str(path)) == 3


# ─── get_files_to_upload ──────────────────────────────────────────────────────

def test_get_files_to_upload_keeps_only_product_code_files(tmp_path):
    (tmp_path / "CPRVAL.Jun.csv").write_text("x", encoding="utf-8")
    (tmp_path / "CPRVAL.Jun.schema.csv").write_text("x", encoding="utf-8")
    (tmp_path / "OTHER.Jun.csv").write_text("x", encoding="utf-8")

    matched = c.get_files_to_upload(str(tmp_path), "1324")  # 1324 -> CPRVAL
    names = sorted(p.rsplit("\\", 1)[-1].rsplit("/", 1)[-1] for p in matched)
    assert names == ["CPRVAL.Jun.csv", "CPRVAL.Jun.schema.csv"]


def test_get_files_to_upload_unknown_product_raises():
    with pytest.raises(ce.InputValidationException):
        c.get_files_to_upload("/tmp", "0000")


# ─── _validate_row_count ──────────────────────────────────────────────────────

def _write_edition(tmp_path, total_records, data_lines):
    schema = tmp_path / "CPRVAL.Jun.schema.csv"
    schema.write_text("FieldName,FieldType\nCapCode,String\n", encoding="utf-8")
    (tmp_path / "CPRVAL.Jun.metadata.csv").write_text(
        f"Key,Value\nTotal Records,{total_records}\n", encoding="utf-8"
    )
    (tmp_path / "CPRVAL.Jun.csv").write_text(
        "".join(f"row{i}\n" for i in range(data_lines)), encoding="utf-8"
    )
    return str(schema)


def test_validate_row_count_passes_when_counts_match(tmp_path):
    schema_path = _write_edition(tmp_path, total_records=3, data_lines=3)
    # No exception means the row count matched the metadata.
    c._validate_row_count("CPRVAL", "1324", schema_path)


def test_validate_row_count_raises_on_mismatch(tmp_path):
    schema_path = _write_edition(tmp_path, total_records=5, data_lines=2)
    with pytest.raises(ce.RowCountValidationException):
        c._validate_row_count("CPRVAL", "1324", schema_path)


def test_validate_row_count_skips_when_files_missing(tmp_path):
    schema = tmp_path / "CPRVAL.Jun.schema.csv"
    schema.write_text("FieldName,FieldType\nCapCode,String\n", encoding="utf-8")
    # No metadata/data CSV present -> silently skipped (no raise).
    c._validate_row_count("CPRVAL", "1324", str(schema))


# ─── validate_schema ──────────────────────────────────────────────────────────

def test_validate_schema_passes_for_matching_schema(tmp_path):
    schema = tmp_path / "CPRVAL.Jun.schema.csv"
    schema.write_text("FieldName,FieldType\nA,String\n", encoding="utf-8")
    with patch_baseline([{"name": "A", "type": "String"}]):
        c.validate_schema("1324", [str(schema)])  # no raise = pass


def test_validate_schema_raises_on_mismatch(tmp_path):
    schema = tmp_path / "CPRVAL.Jun.schema.csv"
    schema.write_text("FieldName,FieldType\nB,Int32\n", encoding="utf-8")
    with patch_baseline([{"name": "A", "type": "String"}]):
        with pytest.raises(ce.SchemaValidationException):
            c.validate_schema("1324", [str(schema)])


def test_validate_schema_raises_when_no_schema_file_present():
    with patch_baseline([{"name": "A", "type": "String"}]):
        with pytest.raises(ce.SchemaValidationException):
            c.validate_schema("1324", [])


def test_validate_schema_raises_for_unknown_product():
    with pytest.raises(ce.SchemaValidationException):
        c.validate_schema("0000", [])


# ── helper ──
from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def patch_baseline(fields):
    """Patch the YAML baseline loader to return a small in-memory schema."""
    with patch.object(c, "_load_yaml_baseline", return_value={"fields": fields}):
        yield
