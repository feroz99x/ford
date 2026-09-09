"""Step-5 output layout tests."""

import pandas as pd
import pytest

import include.residualforecast.gcp_config as cfg
from include.residualforecast.operators.data_load_operators import (
    CORE_OUTPUT_COLUMNS,
    format_analysed_accounts,
    output_columns,
)
from include.residualforecast.utils import accounts_to_excel_bytes, read_excel_accounts

pytest.importorskip("pandas")

PARAMS = {"Auction Performance": 0.993, "Auction Costs": 221.0}


def test_format_analysed_accounts_core_columns():
    portfolio = pd.DataFrame(
        {
            "Mnth": [pd.Timestamp("2026-05-31")],
            "PROPOSAL": [12345],
            "CAPID": [103009],
            "ForecastValue": [10000.0],
            "Forecast96": [9930.0],
            "P/L": [1930.0],
            "Status": ["G"],
            "AfterCharges": [1709.0],
            "Status2": [1000.0],
            "Fuel Type": ["Petrol"],
            "Registration Date": [pd.Timestamp("2020-03-01")],
        }
    )
    out = format_analysed_accounts(portfolio, PARAMS, cfg.PV)
    for col in CORE_OUTPUT_COLUMNS:
        assert col in out.columns
    assert out["Auction Performance"].iloc[0] == pytest.approx(0.993)
    assert out["Auction Costs"].iloc[0] == pytest.approx(221.0)


def test_lps_pv_uses_forecast_parameters_auction_performance():
    portfolio = pd.DataFrame({"PROPOSAL": [1], "ForecastValue": [10000.0]})
    out = format_analysed_accounts(portfolio, PARAMS, cfg.PV)
    assert out["Auction Performance"].iloc[0] == pytest.approx(0.993)


def test_alfa_cv_export_includes_product_tail_columns():
    portfolio = pd.DataFrame(
        {
            "PROPOSAL": [36297],
            "ForecastValue": [8145.0],
            "0080_series": ["Limited"],
            "0020_modelcode": ["CHQ11"],
            "0001_productcode": ["HP0FP"],
            "0001_product": ["Ford Options"],
            "0080_entitywers": ["ACMAA"],
        }
    )
    out = format_analysed_accounts(portfolio, PARAMS, cfg.CV)
    assert len(out.columns) == 51
    assert out["0080_series"].iloc[0] == "Limited"
    assert list(out.columns) == output_columns(cfg.CV)


def test_cv_export_matches_expected_layout(expected_dir):
    ref_path = expected_dir / cfg.combined_report_filename(cfg.CV)
    ref_cols = list(pd.read_excel(ref_path, sheet_name="Accounts", nrows=0).columns)
    assert list(output_columns(cfg.CV)) == ref_cols


def test_excel_roundtrip_preserves_accounts_sheet():
    accounts = pd.DataFrame({"PROPOSAL": [1, 2], "Status": ["G", "R"]})
    content = accounts_to_excel_bytes(accounts)
    loaded = read_excel_accounts(content)
    assert list(loaded.columns) == ["PROPOSAL", "Status"]
    assert len(loaded) == 2
