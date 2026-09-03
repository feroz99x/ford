"""Unit tests for the pure SQL-building helpers in staging_to_main_operator.

_build_select_clause reads a real committed YAML schema; _get_bq_query stitches
the per-product DELETE/INSERT statements into one transaction. The actual
BigQuery execution is not exercised here.
"""
from unittest.mock import patch

from plugins import staging_to_main_operator as sm


# ─── _build_select_clause ─────────────────────────────────────────────────────

def test_build_select_clause_wraps_string_columns_with_ifnull():
    # CPRVAL (Black Book) has STRING columns, so the REPLACE form is used.
    clause = sm._build_select_clause("CPRVAL")
    assert clause.startswith("SELECT * REPLACE(")
    assert "IFNULL(" in clause
    assert "@cap_date AS cap_date" in clause
    assert "@load_date AS load_date" in clause


def test_build_select_clause_without_string_columns_uses_plain_select():
    # Force a schema with no STRING columns to exercise the non-REPLACE branch.
    fake_schema = {"fields": [{"name": "CapId", "type": "Int32"}]}
    with patch.object(sm.yaml, "safe_load", return_value=fake_schema):
        clause = sm._build_select_clause("CPRVAL")
    assert clause == "SELECT *, @cap_date AS cap_date, @load_date AS load_date"


# ─── _get_bq_query ────────────────────────────────────────────────────────────

def test_get_bq_query_wraps_all_products_in_one_transaction():
    query = sm._get_bq_query()
    assert query.startswith("BEGIN TRANSACTION;")
    assert query.rstrip().endswith("COMMIT TRANSACTION;")
    # One DELETE + one INSERT per product (8 products).
    assert query.count("DELETE FROM") == 8
    assert query.count("INSERT INTO") == 8


def test_get_bq_query_references_known_tables_and_parameters():
    query = sm._get_bq_query()
    assert "car_black_book_CPRVAL" in query
    assert "lcv_used_monitor_LPRRVU" in query
    # Parameterised (no string interpolation of the date values).
    assert "@cap_date" in query
    assert "@load_date" in query
