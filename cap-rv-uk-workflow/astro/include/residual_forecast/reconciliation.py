"""Residual Forecast — Alteryx vs Python reconciliation helpers.

This module exists to answer one question: **"does my Python re-implementation
of an Alteryx tool/chain produce the same result as Alteryx did?"**

The intended workflow:

  1. In Alteryx Designer, run the workflow and drop a temporary Browse/Output
     tool on the connection you want to check (right after a Join, a Formula,
     a Summarize, etc.). Export that data ("Save As" from the Browse tool, or
     an Output Data tool) to a CSV/XLSX — this becomes your "golden" file.
  2. Write/port the equivalent Python step.
  3. Call ``compare_dataframes(python_result, golden_df, key_columns=[...])``
     to get a structured, human-readable diff instead of trusting it by eye.
  4. Once it matches, save the golden file as a fixture and write a pytest
     test that asserts the match — so a future code change can't silently
     regress it.

Kept dependency-light (only pandas) and free of Airflow/GCS imports so it can
be used from a plain script, a notebook, or a pytest test with no mocking.
"""
import pandas as pd


def load_table(path, sheet_name=0):
    """Load a CSV or XLSX export (e.g. from an Alteryx Browse/Output tool).

    Args:
        path: path to a .csv or .xlsx file.
        sheet_name: sheet name/index to read (xlsx only; ignored for csv).

    Returns:
        pandas.DataFrame
    """
    path = str(path)
    if path.lower().endswith(".csv"):
        return pd.read_csv(path)
    return pd.read_excel(path, sheet_name=sheet_name, engine="openpyxl")


def _normalize_for_compare(df, ignore_columns=None):
    """Drop ignored columns and reset the index so comparisons are order-safe."""
    df = df.copy()
    if ignore_columns:
        df = df.drop(columns=[c for c in ignore_columns if c in df.columns])
    return df.reset_index(drop=True)


def compare_dataframes(
    actual_df,
    expected_df,
    key_columns=None,
    numeric_tolerance=1e-6,
    ignore_columns=None,
    max_sample_rows=20,
):
    """Compare a Python-produced DataFrame against an Alteryx "golden" DataFrame.

    Designed to answer four questions in order, matching how a mismatch is
    usually diagnosed in practice:

      1. Do the two datasets have the SAME COLUMNS?
      2. Do they have the SAME ROWS (by key)? Any rows only on one side?
      3. For rows present on both sides, do the VALUES match (numeric columns
         compared with tolerance, since Alteryx and pandas can round
         floating-point math very slightly differently)?
      4. A small sample of the actual mismatches, to make debugging fast.

    Args:
        actual_df: the DataFrame produced by your Python code.
        expected_df: the "golden" DataFrame (e.g. loaded from an Alteryx
            Browse/Output tool export via ``load_table``).
        key_columns: column(s) that uniquely identify a row (e.g. ["PROPOSAL"]
            or ["PROPOSAL", "Mnth"]). Required to meaningfully align rows —
            without it, only column-set and row-count checks are done.
        numeric_tolerance: absolute tolerance for float comparisons.
        ignore_columns: columns to exclude entirely (e.g. helper columns that
            only exist on one side, or things like a run timestamp).
        max_sample_rows: cap on how many mismatched rows to include in detail.

    Returns:
        dict with keys:
            match: bool — True only if everything checked passes.
            columns_only_in_actual / columns_only_in_expected: list[str]
            row_count_actual / row_count_expected: int
            keys_only_in_actual / keys_only_in_expected: list (if key_columns given)
            column_mismatch_counts: {column: count of differing rows}
            sample_mismatches: list of dicts, each showing key + actual + expected
              for a handful of the first differing rows (empty if none)
    """
    actual = _normalize_for_compare(actual_df, ignore_columns)
    expected = _normalize_for_compare(expected_df, ignore_columns)

    actual_cols = set(actual.columns)
    expected_cols = set(expected.columns)
    result = {
        "match": True,
        "columns_only_in_actual": sorted(actual_cols - expected_cols),
        "columns_only_in_expected": sorted(expected_cols - actual_cols),
        "row_count_actual": len(actual),
        "row_count_expected": len(expected),
        "keys_only_in_actual": [],
        "keys_only_in_expected": [],
        "column_mismatch_counts": {},
        "sample_mismatches": [],
    }

    if result["columns_only_in_actual"] or result["columns_only_in_expected"]:
        result["match"] = False

    common_cols = sorted(actual_cols & expected_cols)
    if not common_cols:
        return result

    if not key_columns:
        # No key given: only a shape-level check is meaningful.
        if len(actual) != len(expected):
            result["match"] = False
        return result

    key_columns = list(key_columns)
    missing_key_cols = [k for k in key_columns if k not in common_cols]
    if missing_key_cols:
        raise ValueError(f"key_columns not present in both DataFrames: {missing_key_cols}")

    a = actual.set_index(key_columns, drop=False)
    e = expected.set_index(key_columns, drop=False)

    keys_only_actual = a.index.difference(e.index)
    keys_only_expected = e.index.difference(a.index)
    result["keys_only_in_actual"] = list(keys_only_actual)[:max_sample_rows]
    result["keys_only_in_expected"] = list(keys_only_expected)[:max_sample_rows]
    if len(keys_only_actual) or len(keys_only_expected):
        result["match"] = False

    common_keys = a.index.intersection(e.index)
    if len(common_keys) == 0:
        return result

    a_common = a.loc[common_keys, common_cols]
    e_common = e.loc[common_keys, common_cols]

    value_cols = [c for c in common_cols if c not in key_columns]
    samples = []
    for col in value_cols:
        a_series = a_common[col]
        e_series = e_common[col]
        if pd.api.types.is_numeric_dtype(a_series) and pd.api.types.is_numeric_dtype(e_series):
            a_isna = a_series.isna()
            e_isna = e_series.isna()
            both_nan = a_isna & e_isna
            one_sided_nan = a_isna ^ e_isna  # exactly one side is NaN — always a mismatch
            both_present = ~a_isna & ~e_isna
            numeric_diff = both_present & ((a_series - e_series).abs() > numeric_tolerance)
            diff_mask = one_sided_nan | numeric_diff
            assert not (diff_mask & both_nan).any()  # sanity: both-NaN must never be flagged
        else:
            a_str = a_series.astype(str)
            e_str = e_series.astype(str)
            diff_mask = a_str != e_str

        mismatch_count = int(diff_mask.sum())
        if mismatch_count:
            result["match"] = False
            result["column_mismatch_counts"][col] = mismatch_count
            for key in diff_mask[diff_mask].index[:max_sample_rows]:
                samples.append({
                    "key": key,
                    "column": col,
                    "actual": a_common.loc[key, col],
                    "expected": e_common.loc[key, col],
                })

    result["sample_mismatches"] = samples[:max_sample_rows]
    return result


def format_report(result):
    """Render a ``compare_dataframes`` result as a readable multi-line string."""
    lines = []
    lines.append(f"MATCH: {result['match']}")
    lines.append(f"Row count — actual: {result['row_count_actual']}  expected: {result['row_count_expected']}")
    if result["columns_only_in_actual"]:
        lines.append(f"Columns only in ACTUAL (extra): {result['columns_only_in_actual']}")
    if result["columns_only_in_expected"]:
        lines.append(f"Columns only in EXPECTED (missing): {result['columns_only_in_expected']}")
    if result["keys_only_in_actual"]:
        lines.append(f"Keys only in ACTUAL ({len(result['keys_only_in_actual'])} shown, capped): {result['keys_only_in_actual']}")
    if result["keys_only_in_expected"]:
        lines.append(f"Keys only in EXPECTED ({len(result['keys_only_in_expected'])} shown, capped): {result['keys_only_in_expected']}")
    if result["column_mismatch_counts"]:
        lines.append("Value mismatches by column:")
        for col, count in result["column_mismatch_counts"].items():
            lines.append(f"  {col}: {count} differing row(s)")
    if result["sample_mismatches"]:
        lines.append("Sample mismatches:")
        for s in result["sample_mismatches"]:
            lines.append(f"  key={s['key']} column={s['column']} actual={s['actual']!r} expected={s['expected']!r}")
    if result["match"]:
        lines.append("✅ No differences found.")
    return "\n".join(lines)
