"""Step-4 tests — forecast P/L and status."""

import numpy as np
import pandas as pd
import pytest

from include.residualforecast.operators.data_prep_operators import apply_forecast_pl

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


def test_lps_pv_uses_forecast_parameters_auction_performance():
    portfolio = pd.DataFrame(
        {
            "ForecastValue": [10000.0],
            "Residual Value - Original": [8000.0],
        }
    )
    out = apply_forecast_pl(portfolio, PARAMS)
    assert out["Forecast96"].iloc[0] == pytest.approx(9930.0)


def test_status2_small_negative_steps_toward_zero():
    portfolio = pd.DataFrame(
        {
            "ForecastValue": [10000.0],
            "Residual Value - Original": [10050.0],
        }
    )
    out = apply_forecast_pl(portfolio, PARAMS)
    assert out["P/L"].iloc[0] < 0
    assert out["Status2"].iloc[0] == pytest.approx(0.0)


def test_ofpballoon_preserved_pl_uses_tcm_balloon():
    portfolio = pd.DataFrame(
        {
            "ForecastValue": [10000.0],
            "Residual Value - Original": [8000.0],
            "OFPBALLOON": [7500.0],
        }
    )
    out = apply_forecast_pl(portfolio, PARAMS)
    assert out["OFPBALLOON"].iloc[0] == pytest.approx(7500.0)
    assert out["P/L"].iloc[0] == pytest.approx(1930.0)


def test_status_blank_when_forecast_value_missing():
    portfolio = pd.DataFrame(
        {
            "ForecastValue": [np.nan],
            "Residual Value - Original": [8000.0],
            "OFPBALLOON": [8000.0],
        }
    )
    out = apply_forecast_pl(portfolio, PARAMS)
    assert out["Status"].iloc[0] is None or pd.isna(out["Status"].iloc[0])
    assert pd.isna(out["Status2"].iloc[0])
    assert pd.isna(out["Forecast96"].iloc[0])


def test_full_pipeline_with_dummy_resources(resources_dir):
    import include.residualforecast.gcp_config as cfg
    from tests.residualforecast.local_reader import forecast_pipeline_from_local
    from tests.residualforecast.resources.fixtures import ALFA_PV_IDS

    result = forecast_pipeline_from_local(
        resources_dir, cfg.PV, forecast_month="2026-06", preview=False
    )
    p = result["portfolio"]
    populated = p["ForecastValue"].notna().sum()
    assert populated >= len(ALFA_PV_IDS) * 0.5, f"expected forecasts on dummy data, got {populated}"
    assert len(p) == len(ALFA_PV_IDS)
    assert "Forecast96" in p.columns
    assert "Status" in p.columns
    assert p["Status"].isin(["G", "A", "R"]).all()
    assert p.loc[p["ForecastValue"].notna(), "AfterCharges"].notna().all()
