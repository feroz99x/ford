"""Tests for the Alteryx-vs-Python reconciliation helper.

Unlike the Step-1 GCS reader tests, these exercise REAL pandas comparison
logic (no mocking) since that logic is the entire point of this module.
"""
import pandas as pd
import pytest

from include.residual_forecast import reconciliation as rec


def test_identical_frames_match():
    df = pd.DataFrame({"id": [1, 2, 3], "value": [10.0, 20.0, 30.0]})
    result = rec.compare_dataframes(df, df.copy(), key_columns=["id"])
    assert result["match"] is True
    assert result["column_mismatch_counts"] == {}
    assert result["sample_mismatches"] == []


def test_detects_extra_and_missing_columns():
    actual = pd.DataFrame({"id": [1], "value": [10.0], "extra_col": ["x"]})
    expected = pd.DataFrame({"id": [1], "value": [10.0], "expected_only": ["y"]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"])
    assert result["match"] is False
    assert result["columns_only_in_actual"] == ["extra_col"]
    assert result["columns_only_in_expected"] == ["expected_only"]


def test_detects_rows_only_on_one_side():
    actual = pd.DataFrame({"id": [1, 2], "value": [10.0, 20.0]})
    expected = pd.DataFrame({"id": [1, 3], "value": [10.0, 30.0]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"])
    assert result["match"] is False
    assert result["keys_only_in_actual"] == [2]
    assert result["keys_only_in_expected"] == [3]


def test_numeric_tolerance_allows_tiny_float_diff():
    actual = pd.DataFrame({"id": [1], "value": [10.00000001]})
    expected = pd.DataFrame({"id": [1], "value": [10.0]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"], numeric_tolerance=1e-6)
    assert result["match"] is True


def test_numeric_diff_beyond_tolerance_is_flagged():
    actual = pd.DataFrame({"id": [1], "value": [10.5]})
    expected = pd.DataFrame({"id": [1], "value": [10.0]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"], numeric_tolerance=1e-6)
    assert result["match"] is False
    assert result["column_mismatch_counts"] == {"value": 1}
    assert result["sample_mismatches"][0]["column"] == "value"
    assert result["sample_mismatches"][0]["actual"] == 10.5
    assert result["sample_mismatches"][0]["expected"] == 10.0


def test_string_column_mismatch_is_flagged():
    actual = pd.DataFrame({"id": [1], "status": ["Amber"]})
    expected = pd.DataFrame({"id": [1], "status": ["Red"]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"])
    assert result["match"] is False
    assert result["column_mismatch_counts"] == {"status": 1}


def test_both_nan_treated_as_match_not_mismatch():
    actual = pd.DataFrame({"id": [1], "value": [float("nan")]})
    expected = pd.DataFrame({"id": [1], "value": [float("nan")]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"])
    assert result["match"] is True


def test_one_sided_nan_is_a_mismatch():
    actual = pd.DataFrame({"id": [1], "value": [float("nan")]})
    expected = pd.DataFrame({"id": [1], "value": [5.0]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"])
    assert result["match"] is False
    assert result["column_mismatch_counts"] == {"value": 1}


def test_ignore_columns_excludes_them_from_comparison():
    actual = pd.DataFrame({"id": [1], "value": [10.0], "run_ts": ["2026-01-01"]})
    expected = pd.DataFrame({"id": [1], "value": [10.0], "run_ts": ["2026-06-01"]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"], ignore_columns=["run_ts"])
    assert result["match"] is True


def test_missing_key_column_raises():
    actual = pd.DataFrame({"id": [1], "value": [10.0]})
    expected = pd.DataFrame({"id": [1], "value": [10.0]})
    with pytest.raises(ValueError):
        rec.compare_dataframes(actual, expected, key_columns=["not_a_real_column"])


def test_no_key_columns_falls_back_to_row_count_check():
    actual = pd.DataFrame({"value": [1, 2, 3]})
    expected = pd.DataFrame({"value": [1, 2]})
    result = rec.compare_dataframes(actual, expected, key_columns=None)
    assert result["match"] is False
    assert result["row_count_actual"] == 3
    assert result["row_count_expected"] == 2


def test_format_report_contains_key_facts():
    actual = pd.DataFrame({"id": [1], "value": [10.5]})
    expected = pd.DataFrame({"id": [1], "value": [10.0]})
    result = rec.compare_dataframes(actual, expected, key_columns=["id"])
    report = rec.format_report(result)
    assert "MATCH: False" in report
    assert "value" in report


def test_load_table_reads_csv(tmp_path):
    csv_path = tmp_path / "golden.csv"
    csv_path.write_text("id,value\n1,10.0\n2,20.0\n", encoding="utf-8")
    df = rec.load_table(csv_path)
    assert list(df.columns) == ["id", "value"]
    assert len(df) == 2
