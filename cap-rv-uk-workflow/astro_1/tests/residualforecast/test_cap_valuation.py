"""Step-3 tests — plate logic and CAP valuation."""

import pandas as pd
import pytest

import include.residualforecast.gcp_config as cfg
from include.residualforecast.operators.data_prep_operators import (
    _interpolate_term,
    attach_cap_valuation,
    compute_testtotalallowed,
    new_gold_to_long,
    term_bounds,
    valuation_branch,
)
from include.residualforecast.operators.data_prep_operators import benchmark_date_from_forecast_month
from include.residualforecast.operators.data_prep_operators import cap_plate_from_dates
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
    assert plates["Plate"].tolist() == [25, 26, 75, 24]
    assert plates["RegYear"].tolist() == [2025, 2026, 2025, 2024]


def test_current_plate_at_june_2026_benchmark():
    plates = cap_plate_from_dates(pd.Series([BENCHMARK]))
    assert plates["Plate"].iloc[0] == 26
    assert plates["RegYear"].iloc[0] == 2026


def test_valuation_branch_rules():
    months = pd.Series([6, 12, 12, 18])
    current = pd.Series([False, True, False, True])
    branches = valuation_branch(months, current)
    assert branches.tolist() == ["black_blend", "new_gold", "used_gold", "new_gold"]


def test_new_gold_term_from_cap_column_suffix():
    df = pd.DataFrame(
        {
            "CapId": [103009],
            "MileagePoint01": [30],
            "MileagePoint01Value06": [10000],
            "MileagePoint01Value12": [9500],
            "MileagePoint01Value18": [9000],
            "MileagePoint01Value24": [8500],
            "MileagePoint01Value36": [8000],
        }
    )
    long = new_gold_to_long(df)
    term_36_col = long.loc[long["Value"] == 8000, "Term"].iloc[0]
    assert term_36_col == 36


def test_interpolate_term_uses_low_value_at_low_bound():
    low = pd.Series([1000.0])
    high = pd.Series([1200.0])
    months = pd.Series([12])
    term_low = pd.Series([12])
    term_high = pd.Series([18])
    result = _interpolate_term(low, high, months, term_low, term_high)
    assert result.iloc[0] == pytest.approx(1000.0)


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


def test_attach_cap_valuation_with_dummy_capfiles(resources_dir):
    from tests.residualforecast.resources.fixtures import CAP_ID

    cap_dir = resources_dir / "capfiles"

    # Dummy CAP book uses CapId 103009 with Year/Letter 2024/24 (Mar-2024 reg).
    portfolio = pd.DataFrame(
        [
            _portfolio_row_for_cap(CAP_ID, "2024-03-07", 24, annual=6000, cterm=27),
            _portfolio_row_for_cap(CAP_ID, "2026-03-01", 24, annual=6000, cterm=27),
            _portfolio_row_for_cap(CAP_ID, "2024-03-07", 6, annual=6000, cterm=27),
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
    assert int(result["summary"]["forecast_populated_pct"]) == 100


def test_full_pipeline_step3_on_alfa_pv_subset(resources_dir):
    cap_dir = resources_dir / "capfiles"

    joined = join_portfolio_from_local(
        resources_dir, cfg.PV, forecast_month=FORECAST_MONTH, preview=False
    )
    subset = joined["portfolio"].copy()

    result = attach_cap_valuation(subset, cfg.PV, cap_dir=cap_dir)
    populated = result["portfolio"]["ForecastValue"].notna().sum()
    assert populated >= len(subset) * 0.5
    assert "RegYear" in result["portfolio"].columns
    assert "CurrentPlate" in result["portfolio"].columns
