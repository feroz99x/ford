"""Compare pipeline output to Alteryx reference Analysed Accounts files."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from include.residualforecast import input_config as cfg
from include.residualforecast.forecast_pl import apply_forecast_pl
from include.residualforecast.output_schema import ACCOUNTS_SHEET, format_analysed_accounts
from tests.residualforecast.local_reader import cap_valuation_from_local

COMPARE_COLS = [
    "CAPID",
    "ForecastValue",
    "Forecast96",
    "P/L",
    "Status",
    "AfterCharges",
    "Status2",
    "MonthstoMaturity",
    "Plate",
]


def run_pipeline(sample_dir: Path, vehicle_type: str, segment: str, forecast_month: str):
    result = cap_valuation_from_local(
        sample_dir,
        vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        preview=False,
    )
    result["portfolio"] = apply_forecast_pl(
        result["portfolio"], result["forecast_params"]
    )
    return format_analysed_accounts(
        result["portfolio"], result["forecast_params"], vehicle_type
    )


def compare(ref: pd.DataFrame, ours: pd.DataFrame) -> dict:
    ref_cols = list(ref.columns)
    our_cols = list(ours.columns)
    common = [c for c in ref_cols if c in our_cols]
    only_ref = [c for c in ref_cols if c not in our_cols]
    only_ours = [c for c in our_cols if c not in ref_cols]

    key = "PROPOSAL"
    ref_k = ref.copy()
    ours_k = ours.copy()
    ref_k[key] = pd.to_numeric(ref_k[key], errors="coerce").astype("Int64")
    ours_k[key] = pd.to_numeric(ours_k[key], errors="coerce").astype("Int64")

    merged = ref_k.merge(ours_k, on=key, how="inner", suffixes=("_ref", "_ours"))
    col_stats = {}
    for col in COMPARE_COLS:
        cr, co = f"{col}_ref", f"{col}_ours"
        if cr not in merged.columns or co not in merged.columns:
            col_stats[col] = {"error": "missing"}
            continue
        if col == "Status":
            col_stats[col] = {
                "match_pct": float(
                    (merged[cr].astype(str) == merged[co].astype(str)).mean() * 100
                )
            }
            continue
        r = pd.to_numeric(merged[cr], errors="coerce")
        o = pd.to_numeric(merged[co], errors="coerce")
        both = r.notna() & o.notna()
        if both.sum() == 0:
            col_stats[col] = {"populated": 0}
            continue
        diff = (r[both] - o[both]).abs()
        col_stats[col] = {
            "populated": int(both.sum()),
            "exact_pct": float((diff == 0).mean() * 100),
            "within_1_pct": float((diff <= 1).mean() * 100),
            "mean_abs_diff": float(diff.mean()),
            "max_diff": float(diff.max()),
        }

    pl_both = merged[
        merged["ForecastValue_ref"].notna() & merged["ForecastValue_ours"].notna()
    ].copy()
    if len(pl_both):
        pl_both["pl_diff"] = (
            pd.to_numeric(pl_both["P/L_ref"], errors="coerce")
            - pd.to_numeric(pl_both["P/L_ours"], errors="coerce")
        )
        pl_mismatch = int((pl_both["pl_diff"].abs() > 1).sum())
    else:
        pl_mismatch = 0

    return {
        "ref_rows": len(ref),
        "our_rows": len(ours),
        "common_columns": len(common),
        "only_ref_columns": only_ref,
        "only_ours_columns": only_ours,
        "matched_proposals": len(merged),
        "ref_forecast_populated": int(ref["ForecastValue"].notna().sum()),
        "our_forecast_populated": int(ours["ForecastValue"].notna().sum()),
        "ref_status": ref["Status"].value_counts().to_dict(),
        "our_status": ours["Status"].value_counts().to_dict(),
        "column_stats": col_stats,
        "pl_mismatch_over_1": pl_mismatch,
        "merged": merged,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample-dir", type=Path, default=Path("../../sample_files"))
    parser.add_argument("--vehicle-type", default=cfg.CV)
    parser.add_argument("--segment", default=cfg.ALFA)
    parser.add_argument("--forecast-month", default="2026-06")
    parser.add_argument(
        "--reference",
        type=Path,
        default=None,
        help="Reference xlsx path (default: CV Analysed Accounts ALFA.xlsx)",
    )
    args = parser.parse_args()

    ref_path = args.reference or (
        args.sample_dir / "CV Analysed Accounts ALFA.xlsx"
    )
    print(f"Reference: {ref_path}")
    ref = pd.read_excel(ref_path, sheet_name=ACCOUNTS_SHEET)
    ours = run_pipeline(
        args.sample_dir, args.vehicle_type, args.segment, args.forecast_month
    )

    stats = compare(ref, ours)
    print(f"\nRows: ref={stats['ref_rows']} ours={stats['our_rows']}")
    print(f"Matched PROPOSALs: {stats['matched_proposals']}")
    print(
        f"Forecast populated: ref={stats['ref_forecast_populated']} "
        f"ours={stats['our_forecast_populated']}"
    )
    print(f"Common columns: {stats['common_columns']}")
    if stats["only_ref_columns"]:
        print(f"Only in reference: {stats['only_ref_columns']}")
    if stats["only_ours_columns"]:
        print(f"Only in ours: {stats['only_ours_columns']}")

    print("\nColumn comparison (matched rows):")
    for col, s in stats["column_stats"].items():
        print(f"  {col}: {s}")

    print("\nStatus distribution:")
    print(f"  reference: {stats['ref_status']}")
    print(f"  ours:      {stats['our_status']}")
    print(f"\nP/L mismatches > £1 (both have forecast): {stats['pl_mismatch_over_1']}")

    merged = stats["merged"]
    both_fc = merged[
        merged["ForecastValue_ref"].notna() & merged["ForecastValue_ours"].notna()
    ]
    if len(both_fc):
        sample = both_fc.head(3)[
            [
                "PROPOSAL",
                "ForecastValue_ref",
                "ForecastValue_ours",
                "P/L_ref",
                "P/L_ours",
                "Status_ref",
                "Status_ours",
            ]
        ]
        print("\nSample matched rows with forecasts:")
        print(sample.to_string())


if __name__ == "__main__":
    main()
