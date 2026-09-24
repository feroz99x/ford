"""Compare pipeline outputs against reference files in sample_files/."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

SAMPLE = Path(__file__).resolve().parents[3].parent / "sample_files"
OURS_ROOT = Path(__file__).resolve().parents[1] / "output" / "2026-06"

PAIRS = [
    ("LPS PV", SAMPLE / "PV Analysed Accounts LPS CORRECTED FINAL.xlsx", OURS_ROOT / "lps" / "Analysed Accounts.xlsx"),
    ("ALFA PV", None, OURS_ROOT / "alfa" / "Analysed Accounts.xlsx"),
    ("ALFA CV", SAMPLE / "CV Analysed Accounts ALFA.xlsx", OURS_ROOT / "alfa" / "CV Analysed Accounts.xlsx"),
    ("LPS CV", SAMPLE / "CV Analysed Accounts LPS.xlsx", OURS_ROOT / "lps" / "CV Analysed Accounts.xlsx"),
    ("CV ALL", SAMPLE / "CV Analysed Accounts ALL.xlsx", OURS_ROOT / "combined" / "CV Analysed Accounts ALL.xlsx"),
]

KEY = "PROPOSAL"
METRICS = ["ForecastValue", "P/L", "AfterCharges", "Forecast96", "Status", "CAPID", "DLRCODE"]


def read_accounts(path: Path) -> pd.DataFrame:
    xl = pd.ExcelFile(path)
    sheet = "Accounts" if "Accounts" in xl.sheet_names else xl.sheet_names[0]
    return pd.read_excel(path, sheet_name=sheet, engine="openpyxl")


def _norm_keys(series: pd.Series) -> set[int]:
    nums = pd.to_numeric(series, errors="coerce").dropna().astype(int)
    return set(nums.tolist())


def _keyed(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["_key"] = pd.to_numeric(out[KEY], errors="coerce").astype("Int64")
    return out.dropna(subset=["_key"]).drop_duplicates("_key", keep="first").set_index("_key")


def _print_status_counts(df: pd.DataFrame, label: str) -> None:
    if "Status" not in df.columns:
        return
    counts = df["Status"].value_counts().head(4).to_dict()
    print(f"  {label} Status:", counts)


def _print_proposal_overlap(ref_set: set[int], our_set: set[int]) -> None:
    only_ref = ref_set - our_set
    only_our = our_set - ref_set
    both = ref_set & our_set
    print(
        f"  proposals: ref={len(ref_set)} ours={len(our_set)} "
        f"matched={len(both)} only_ref={len(only_ref)} only_ours={len(only_our)}"
    )


def _status_match_line(ref_values: pd.Series, our_values: pd.Series, n: int) -> str:
    match = (ref_values.astype(str) == our_values.astype(str)).sum()
    return f"    Status: {match}/{n} exact match"


def _numeric_match_line(col: str, ref_values: pd.Series, our_values: pd.Series, n: int) -> str:
    ref_num = pd.to_numeric(ref_values, errors="coerce")
    our_num = pd.to_numeric(our_values, errors="coerce")
    delta = (our_num - ref_num).abs()
    within = (delta <= 0.01) | (delta.isna() & ref_num.isna())
    max_diff = float(delta.max(skipna=True)) if delta.notna().any() else 0.0
    return f"    {col}: {int(within.sum())}/{n} within 0.01 (max diff {max_diff:.4g})"


def _metric_match_line(col: str, ref_m: pd.DataFrame, our_m: pd.DataFrame, both_keys: list[int]) -> str:
    n = len(both_keys)
    ref_values = ref_m.loc[both_keys, col]
    our_values = our_m.loc[both_keys, col]
    if col == "Status":
        return _status_match_line(ref_values, our_values, n)
    return _numeric_match_line(col, ref_values, our_values, n)


def _print_metric_comparison(
    ref: pd.DataFrame,
    ours: pd.DataFrame,
    ref_set: set[int],
    our_set: set[int],
) -> None:
    ref_m = _keyed(ref)
    our_m = _keyed(ours)
    both_keys = sorted(ref_set & our_set)
    common_cols = [c for c in METRICS if c in ref.columns and c in ours.columns]
    print("  matched-row comparison:")
    for col in common_cols:
        print(_metric_match_line(col, ref_m, our_m, both_keys))


def compare_keyed(name: str, ref_path: Path | None, our_path: Path) -> None:
    print(f"\n=== {name} ===")
    if not our_path.is_file():
        print(f"  missing our output: {our_path}")
        return

    ours = read_accounts(our_path)
    print(f"  our rows: {len(ours)}")

    if ref_path is None:
        print("  no reference file in sample_files")
        _print_status_counts(ours, "our")
        return

    if not ref_path.is_file():
        print(f"  missing reference: {ref_path}")
        return

    ref = read_accounts(ref_path)
    print(f"  ref rows: {len(ref)}")

    if KEY not in ref.columns or KEY not in ours.columns:
        print(f"  missing key column {KEY}")
        return

    ref_set = _norm_keys(ref[KEY])
    our_set = _norm_keys(ours[KEY])
    _print_proposal_overlap(ref_set, our_set)
    _print_status_counts(ref, "ref")
    _print_status_counts(ours, "our")
    _print_metric_comparison(ref, ours, ref_set, our_set)


def main() -> None:
    for name, ref, our in PAIRS:
        compare_keyed(name, ref, our)


if __name__ == "__main__":
    main()
