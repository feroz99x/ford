"""Column-by-column compare for one PROPOSAL vs reference."""

import sys
from pathlib import Path

import pandas as pd

from include.residualforecast import input_config as cfg
from include.residualforecast.forecast_pl import apply_forecast_pl
from include.residualforecast.output_schema import ACCOUNTS_SHEET, format_analysed_accounts
from tests.residualforecast.local_reader import cap_valuation_from_local

pid = int(sys.argv[1]) if len(sys.argv) > 1 else 36297
sample_dir = Path("../../sample_files")

ref = pd.read_excel(sample_dir / "CV Analysed Accounts ALFA.xlsx", sheet_name=ACCOUNTS_SHEET)
result = cap_valuation_from_local(
    sample_dir, cfg.CV, segment=cfg.ALFA, forecast_month="2026-06", preview=False
)
result["portfolio"] = apply_forecast_pl(result["portfolio"], result["forecast_params"])
ours = format_analysed_accounts(result["portfolio"], result["forecast_params"], cfg.CV)
portfolio = result["portfolio"]

r = ref[ref["PROPOSAL"] == pid].iloc[0]
o = ours[ours["PROPOSAL"] == pid].iloc[0]

print(f"Account PROPOSAL={pid}\n")
print(f"{'Column':<28} {'Reference':>20} {'Ours':>20} {'Match':>8}")
print("-" * 80)

shared = [c for c in ref.columns if c in ours.columns]
for col in shared:
    rv, ov = r[col], o[col]
    if col in ("ForecastValue", "Forecast96", "P/L", "AfterCharges", "OFPBALLOON", "Status2"):
        rvn = pd.to_numeric(rv, errors="coerce")
        ovn = pd.to_numeric(ov, errors="coerce")
        ok = pd.notna(rvn) and pd.notna(ovn) and abs(rvn - ovn) < 0.01
    elif "Date" in col or col in ("Mnth", "REGDATE", "MATURITYDATE", "MatMnth", "PUCHASEDATE"):
        ok = pd.to_datetime(rv, errors="coerce") == pd.to_datetime(ov, errors="coerce")
    else:
        ok = str(rv).strip() == str(ov).strip()
    print(f"{col:<28} {str(rv):>20} {str(ov):>20} {str(bool(ok)):>8}")

print("\nMissing from our export (in reference only):")
for col in ref.columns:
    if col not in ours.columns:
        print(f"  {col} = {r[col]}")

row = portfolio[pd.to_numeric(portfolio["PROPOSAL"], errors="coerce") == pid].iloc[0]
print("\nIn raw portfolio (for missing export cols):")
for col in ["0080_series", "0020_modelcode", "0001_productcode", "0001_product", "0080_entitywers"]:
    if col in portfolio.columns:
        print(f"  {col} = {row[col]}")
