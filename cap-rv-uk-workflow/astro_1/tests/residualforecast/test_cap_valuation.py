"""Step-3 tests — plate logic and CAP valuation."""

import pandas as pd
import pytest

from include.residualforecast import config as cfg
from include.residualforecast.cap_valuation import (
    attach_cap_valuation,
    compute_testtotalallowed,
    term_bounds,
    valuation_branch,
)
from include.residualforecast.join_portfolio import benchmark_date_from_forecast_month
from include.residualforecast.cap_valuation import cap_plate_from_dates
from tests.residualforecast.local_reader import join_portfolio_from_local

pytest.importorskip("pandas")

FORECAST_MONTH = "2026-06"
BENCHMARK = benchmark_date_from_forecast_month(FORECAST_MONTH)


def test_cap_plate_from_regdate_examples():
    dates = pd.Series(
        [
            "2025-03-07",  # VO25TXM
            "2026-03-01",  # LX26EUY
            "2025-12-30",  # MM75YEU
            "2024-03-29",  # SL24FYO
        ]
    )
    plates = cap_plate_from_dates(dates)
    assert plates["Plate"].tolist() == ["25", "26", "75", "24"]
    assert plates["RegYear"].tolist() == [2025, 2026, 2025, 2024]


def test_current_plate_at_june_2026_benchmark():
    plates = cap_plate_from_dates(pd.Series([BENCHMARK]))
    assert plates["Plate"].iloc[0] == "26"
    assert plates["RegYear"].iloc[0] == 2026


def test_valuation_branch_rules():
    months = pd.Series([6, 12, 12, 18])
    current = pd.Series([False, True, False, True])
    branches = valuation_branch(months, current)
    assert branches.tolist() == ["black_blend", "new_gold", "used_gold", "new_gold"]


def test_term_bounds_alteryx_special_case():
    bounds = term_bounds(pd.Series([6, 12, 23]))
    assert bounds["remaining6monthsroundup"].tolist() == [12, 12, 24]
    assert bounds["remaining6monthsrounddown"].tolist() == [0, 12, 18]


def test_compute_testtotalallowed_rounds_up():
    portfolio = pd.DataFrame(
        {
            "ANNUALMILES": [12000],
            "CTERM": [36],
            "NEWUSED": ["N"],
            "Original Mileage": [0],
        }
    )
    assert compute_testtotalallowed(portfolio).iloc[0] == 36000


def _portfolio_row_for_cap(cap_id, regdate, months_to_maturity, annual=6000, cterm=27):
    maturity = BENCHMARK + pd.DateOffset(months=months_to_maturity)
    return {
        "PROPOSAL": 1,
        "CAPID": cap_id,
        "REGDATE": regdate,
        "MATURITYDATE": maturity,
        "Mnth": BENCHMARK,
        "MonthstoMaturity": months_to_maturity,
        "ANNUALMILES": annual,
        "CTERM": cterm,
        "NEWUSED": "N",
        "Original Mileage": 0,
        "INITIALMILES": 0,
    }


def test_attach_cap_valuation_with_sample_capfiles(sample_dir):
    cap_dir = sample_dir / "capfiles"
    if not cap_dir.is_dir():
        pytest.skip("sample capfiles not found")

    # CapId 103009 exists in sample CPRRVU; Mar-2025 plate -> used gold at Jun-2026.
    portfolio = pd.DataFrame(
        [
            _portfolio_row_for_cap(103009, "2025-03-07", 24, annual=6000, cterm=27),
            _portfolio_row_for_cap(103009, "2026-03-01", 24, annual=6000, cterm=27),
            _portfolio_row_for_cap(103009, "2025-03-07", 6, annual=6000, cterm=27),
        ]
    )

    result = attach_cap_valuation(portfolio, cfg.PV, cap_dir=cap_dir)
    out = result["portfolio"]

    assert "ForecastValue" in out.columns
    assert "valuation_branch" in out.columns
    assert out.iloc[0]["valuation_branch"] == "used_gold"
    assert out.iloc[1]["valuation_branch"] == "new_gold"
    assert out.iloc[2]["valuation_branch"] == "black_blend"
    assert out.iloc[0]["ForecastValue"] is not None and out.iloc[0]["ForecastValue"] > 0
    assert out.iloc[1]["ForecastValue"] is not None and out.iloc[1]["ForecastValue"] > 0
    assert out.iloc[2]["ForecastValue"] is not None and out.iloc[2]["ForecastValue"] > 0
    assert result["summary"]["forecast_populated_pct"] == 100.0


def test_full_pipeline_step3_on_alfa_pv_subset(sample_dir):
    cap_dir = sample_dir / "capfiles"
    if not cap_dir.is_dir():
        pytest.skip("sample capfiles not found")

    joined = join_portfolio_from_local(sample_dir, cfg.PV, forecast_month=FORECAST_MONTH, preview=False)
    subset = joined["portfolio"].head(50).copy()
    # Force a few rows onto known sample CapIds so we get non-null forecasts.
    cap_ids = [103009, 103011, 103010]
    for i, cap_id in enumerate(cap_ids):
        if i < len(subset):
            subset.loc[subset.index[i], "CAPID"] = cap_id

    result = attach_cap_valuation(subset, cfg.PV, cap_dir=cap_dir)
    populated = result["portfolio"]["ForecastValue"].notna().sum()
    assert populated >= 3
    assert "RegYear" in result["portfolio"].columns
    assert "CurrentPlate" in result["portfolio"].columns
