"""Step-4 tests — forecast P/L and status."""

import pandas as pd
import pytest

from include.residualforecast.forecast_pl import apply_forecast_pl

pytest.importorskip("pandas")

PARAMS = {"Auction Performance": 0.993, "Auction Costs": 221.0}


def test_apply_forecast_pl_formulas():
    portfolio = pd.DataFrame(
        {
            "ForecastValue": [10000.0],
            "Residual Value - Original": [8000.0],
            "OFPBALLOON": [8000.0],
        }
    )
    out = apply_forecast_pl(portfolio, PARAMS)
    assert out["Forecast96"].iloc[0] == pytest.approx(9930.0)
    assert out["P/L"].iloc[0] == pytest.approx(1930.0)
    assert out["AfterCharges"].iloc[0] == pytest.approx(1709.0)
    assert out["Status"].iloc[0] == "G"
    assert out["Status2"].iloc[0] == pytest.approx(1000.0)


def test_status2_uses_floor_like_alteryx():
    portfolio = pd.DataFrame(
        {
            "ForecastValue": [10000.0],
            "Residual Value - Original": [9179.015],
        }
    )
    out = apply_forecast_pl(portfolio, PARAMS)
    # P/L = 9930 - 9179.015 = 750.985 -> floor(750.985/250)*250 = 750
    assert out["P/L"].iloc[0] == pytest.approx(750.985)
    assert out["Status2"].iloc[0] == pytest.approx(750.0)


def test_status_amber_and_red():
    portfolio = pd.DataFrame(
        {
            "ForecastValue": [10000.0, 8000.0, 7000.0],
            "Residual Value - Original": [9000.0, 8500.0, 8000.0],
        }
    )
    out = apply_forecast_pl(portfolio, PARAMS)
    assert out["Status"].tolist() == ["G", "A", "R"]


def test_full_pipeline_with_augmented_cap(sample_dir):
    from include.residualforecast import input_config as cfg
    from tests.residualforecast.local_reader import forecast_pipeline_from_local

    cap_dir = sample_dir / "capfiles"
    if not cap_dir.is_dir():
        pytest.skip("sample capfiles not found")

    result = forecast_pipeline_from_local(
        sample_dir, cfg.PV, forecast_month="2026-06", preview=False
    )
    p = result["portfolio"]
    populated = p["ForecastValue"].notna().sum()
    assert populated > 1000, f"expected many forecasts, got {populated}"
    assert "Forecast96" in p.columns
    assert "Status" in p.columns
    assert p["Status"].isin(["G", "A", "R"]).all()
    assert p.loc[p["ForecastValue"].notna(), "AfterCharges"].notna().all()
