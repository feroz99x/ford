"""Unit tests for the pure helpers in plugins.gcs_to_bq_staging_operator.

Covers the schema-building and GCS source-path helpers. The BigQuery load
itself (network) is not exercised here.
"""
import pytest

from include import exceptions as ce
from plugins import gcs_to_bq_staging_operator as g


# ─── _build_bq_schema_fields ──────────────────────────────────────────────────

def test_build_bq_schema_maps_cap_types_to_bq_types():
    fields = [
        {"name": "CapCode", "type": "String"},
        {"name": "CapId", "type": "Int32"},
        {"name": "Price", "type": "Decimal"},
    ]
    result = g._build_bq_schema_fields(fields)
    assert result == [
        {"name": "CapCode", "type": "STRING", "mode": "NULLABLE"},
        {"name": "CapId", "type": "INT64", "mode": "NULLABLE"},
        {"name": "Price", "type": "FLOAT64", "mode": "NULLABLE"},
    ]


def test_build_bq_schema_raises_on_malformed_field():
    # A field missing "type" triggers a KeyError, wrapped as BQJobParamsException.
    with pytest.raises(ce.BQJobParamsException):
        g._build_bq_schema_fields([{"name": "NoType"}])


# ─── _get_source_object ───────────────────────────────────────────────────────

def test_get_source_object_builds_expected_gcs_path():
    path = g._get_source_object("1324", "2026-06-01", "CPRVAL")
    assert path == "2026-06-01/1324/CPRVAL.Jun.csv"


def test_get_source_object_raises_on_bad_cap_date():
    with pytest.raises(ce.BQJobParamsException):
        g._get_source_object("1324", "not-a-date", "CPRVAL")
