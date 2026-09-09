"""Compare pipeline output vs sample_files reference workbooks."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SAMPLE = Path(r"C:\Users\Sharath\CURSOR_FREE\ford\sample_files")
OURS_ROOT = Path(__file__).resolve().parents[1] / "tests" / "output" / "2026-06"
METRICS = [
    "ForecastValue",
    "Forecast96",
    "P/L",
    "AfterCharges",
    "Status",
    "Status2",
    "CAPID",
    "DLRCODE",
    "Mnth",
    "OFPBALLOON",
]


def read_accounts(path: Path) -> pd.DataFrame:
    return pd.read_excel(path, sheet_name="Accounts", engine="openpyxl")


def compare(name: str, ref_path: Path, our_path: Path, note: str = "") -> None:
    print(f"\n=== {name} {note} ===")
    if not our_path.is_file():
        print(f"  MISSING our file: {our_path}")
        return
    if not ref_path.is_file():
        print(f"  MISSING ref file: {ref_path}")
        return

    ref = read_accounts(ref_path)
    ours = read_accounts(our_path)
    print(f"  ref rows: {len(ref):,}  our rows: {len(ours):,}")
    print(f"  ref cols: {len(ref.columns)}  our cols: {len(ours.columns)}")
    print(f"  column names match: {list(ref.columns) == list(ours.columns)}")

    ref = ref.copy()
    ours = ours.copy()
    ref["_k"] = pd.to_numeric(ref["PROPOSAL"], errors="coerce").astype("Int64")
    ours["_k"] = pd.to_numeric(ours["PROPOSAL"], errors="coerce").astype("Int64")
    ref = ref.dropna(subset=["_k"]).drop_duplicates("_k")
    ours = ours.dropna(subset=["_k"]).drop_duplicates("_k")
    ref_set = set(ref["_k"].astype(int))
    our_set = set(ours["_k"].astype(int))
    both = sorted(ref_set & our_set)
    print(
        f"  proposals matched: {len(both):,}  "
        f"only_ref: {len(ref_set - our_set):,}  only_ours: {len(our_set - ref_set):,}"
    )

    if not both:
        print("  no overlapping proposals")
        return

    sample_key = both[0]
    print(f"  sample PROPOSAL: {sample_key}")
    r = ref.set_index("_k").loc[sample_key]
    o = ours.set_index("_k").loc[sample_key]
    for col in METRICS:
        if col not in ref.columns or col not in ours.columns:
            continue
        rv, ov = r[col], o[col]
        if col == "Status":
            print(f"    {col}: ref={rv!r} ours={ov!r} match={str(rv) == str(ov)}")
        elif col == "Mnth":
            print(
                f"    {col}: ref={rv} ours={ov} "
                f"match={str(rv)[:10] == str(ov)[:10]}"
            )
        else:
            rn = pd.to_numeric(rv, errors="coerce")
            on = pd.to_numeric(ov, errors="coerce")
            if pd.notna(rn) and pd.notna(on):
                diff = abs(rn - on)
                match = diff <= 0.01
            else:
                diff = np.nan
                match = pd.isna(rn) and pd.isna(on)
            diff_s = f"{diff:.6g}" if pd.notna(diff) else "n/a"
            print(f"    {col}: ref={rv} ours={ov} diff={diff_s} match={match}")

    keys = both[:500]
    ref_m = ref.set_index("_k").loc[keys]
    our_m = ours.set_index("_k").loc[keys]
    print("  aggregate on up to 500 matched proposals:")
    for col in METRICS:
        if col not in ref.columns or col not in ours.columns:
            continue
        if col == "Status":
            pct = (ref_m[col].astype(str) == our_m[col].astype(str)).mean() * 100
            print(f"    {col}: {pct:.1f}% exact")
        elif col == "Mnth":
            pct = (
                ref_m[col].astype(str).str[:10] == our_m[col].astype(str).str[:10]
            ).mean() * 100
            print(f"    {col}: {pct:.1f}% date match")
        else:
            rn = pd.to_numeric(ref_m[col], errors="coerce")
            on = pd.to_numeric(our_m[col], errors="coerce")
            within = (on - rn).abs() <= 0.01
            within = within | (rn.isna() & on.isna())
            print(f"    {col}: {within.mean() * 100:.1f}% within 0.01")


def main() -> None:
    import include.residualforecast.gcp_config as cfg
    from include.residualforecast.operators.data_load_operators import output_columns

    print("=== OUTPUT FILES WE PRODUCE ===")
    print(f"  PV: {cfg.combined_report_filename(cfg.PV)}")
    print(f"  CV: {cfg.combined_report_filename(cfg.CV)}")
    print(f"  PV schema columns: {len(output_columns(cfg.PV))}")
    print(f"  CV schema columns: {len(output_columns(cfg.CV))}")

    compare(
        "PV LPS",
        SAMPLE / "PV Analysed Accounts LPS CORRECTED FINAL.xlsx",
        OURS_ROOT / "lps" / "Analysed Accounts.xlsx",
        "(our LPS segment vs LPS CORRECTED reference)",
    )
    compare(
        "PV ALL",
        SAMPLE / "PV Analysed Accounts LPS CORRECTED FINAL.xlsx",
        OURS_ROOT / "combined" / "PV Analysed Accounts ALL.xlsx",
        "(combined ALL; reference is LPS-only)",
    )
    compare(
        "CV ALL",
        SAMPLE / "CV Analysed Accounts ALL.xlsx",
        OURS_ROOT / "combined" / "CV Analysed Accounts ALL.xlsx",
        "(combined vs reference ALL)",
    )


if __name__ == "__main__":
    main()
