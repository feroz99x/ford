"""Quick column + one-sample check vs Alteryx reference files."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

import include.residualforecast.gcp_config as cfg
from include.residualforecast.operators.data_load_operators import output_columns
from tests.residualforecast.local_reader import forecast_pipeline_from_local
from tests.residualforecast.resources.fixtures import (
    ALFA_CV_IDS,
    ALFA_PV_IDS,
    LPS_CV_IDS,
    LPS_PV_IDS,
    build_all,
)

SAMPLE = Path(r"C:\Users\Sharath\CURSOR_FREE\ford\sample_files")
METRICS = ["ForecastValue", "Forecast96", "P/L", "Status", "CAPID", "OFPBALLOON", "Mnth"]

REFS = {
    "LPS PV": (SAMPLE / "PV Analysed Accounts LPS CORRECTED FINAL.xlsx", cfg.PV),
    "ALFA PV": (SAMPLE / "PV Analysed Accounts ALFA.xlsx", cfg.PV),
    "LPS CV": (SAMPLE / "CV Analysed Accounts LPS.xlsx", cfg.CV),
    "ALFA CV": (SAMPLE / "CV Analysed Accounts ALFA.xlsx", cfg.CV),
}


def col_names(path: Path) -> list[str]:
    return list(pd.read_excel(path, sheet_name="Accounts", nrows=0).columns)


def main() -> None:
    print("=== COLUMN COUNT (our schema vs Alteryx) ===")
    for name, (ref, vt) in REFS.items():
        if not ref.is_file():
            print(f"  {name}: MISSING {ref.name}")
            continue
        ours = output_columns(vt)
        ref_cols = col_names(ref)
        print(
            f"  {name}: ours={len(ours)} ref={len(ref_cols)} "
            f"names_match={ours == ref_cols}"
        )

    cv_all = SAMPLE / "CV Analysed Accounts ALL.xlsx"
    if cv_all.is_file():
        print(
            f"  CV ALL: ours={len(output_columns(cfg.CV))} ref={len(col_names(cv_all))} "
            f"names_match={output_columns(cfg.CV) == col_names(cv_all)}"
        )
    pv_all = SAMPLE / "PV Analysed Accounts ALL.xlsx"
    if pv_all.is_file():
        print(
            f"  PV ALL: ours={len(output_columns(cfg.PV))} ref={len(col_names(pv_all))} "
            f"names_match={output_columns(cfg.PV) == col_names(pv_all)}"
        )

    print("\n=== ONE SAMPLE — dummy pipeline (deterministic, fast) ===")
    build_all()
    inputs = Path("tests/residualforecast/resources/inputs")
    for label, seg, vt, proposal in [
        ("LPS PV", cfg.LPS, cfg.PV, LPS_PV_IDS[0]),
        ("ALFA PV", cfg.ALFA, cfg.PV, ALFA_PV_IDS[0]),
        ("LPS CV", cfg.LPS, cfg.CV, LPS_CV_IDS[0]),
        ("ALFA CV", cfg.ALFA, cfg.CV, ALFA_CV_IDS[0]),
    ]:
        result = forecast_pipeline_from_local(
            inputs, vt, segment=seg, forecast_month="2026-06", preview=False
        )
        row = result["portfolio"].loc[result["portfolio"]["PROPOSAL"] == proposal].iloc[0]
        print(
            f"  {label} PROPOSAL={proposal}: "
            f"FV={row['ForecastValue']:.2f} P/L={row['P/L']:.2f} Status={row['Status']}"
        )

    print("\n=== ONE SAMPLE vs Alteryx (tests/output/2026-06, first match) ===")
    for name, (ref_path, _vt) in REFS.items():
        if not ref_path.is_file():
            continue
        seg = "lps" if "LPS" in name else "alfa"
        fn = (
            "Analysed Accounts.xlsx"
            if "PV" in name
            else "CV Analysed Accounts.xlsx"
        )
        our_path = Path(f"tests/output/2026-06/{seg}/{fn}")
        if not our_path.is_file():
            print(f"  {name}: no output at {our_path}")
            continue

        ref = pd.read_excel(ref_path, sheet_name="Accounts")
        ours = pd.read_excel(our_path, sheet_name="Accounts")
        print(
            f"  {name}: col_names_match={list(ref.columns) == list(ours.columns)} "
            f"(ref={len(ref.columns)} ours={len(ours.columns)})"
        )

        ref_key = pd.to_numeric(ref["PROPOSAL"], errors="coerce")
        our_key = pd.to_numeric(ours["PROPOSAL"], errors="coerce")
        both = sorted(set(ref_key.dropna().astype(int)) & set(our_key.dropna().astype(int)))
        if not both:
            print("    no overlapping PROPOSAL")
            continue

        k = both[0]
        r = ref.loc[ref_key == k].iloc[0]
        o = ours.loc[our_key == k].iloc[0]
        print(f"    PROPOSAL={k}:")
        for col in METRICS:
            if col not in ref.columns or col not in ours.columns:
                continue
            rv, ov = r[col], o[col]
            if col == "Status":
                print(f"      {col}: ref={rv!r} ours={ov!r} match={str(rv) == str(ov)}")
            elif col == "Mnth":
                print(f"      {col}: match={str(rv)[:10] == str(ov)[:10]}")
            else:
                rn = pd.to_numeric(rv, errors="coerce")
                on = pd.to_numeric(ov, errors="coerce")
                diff = abs(rn - on) if pd.notna(rn) and pd.notna(on) else None
                ok = diff is not None and diff <= 0.01
                print(f"      {col}: ref={rv} ours={ov} within_0.01={ok}")


if __name__ == "__main__":
    main()
