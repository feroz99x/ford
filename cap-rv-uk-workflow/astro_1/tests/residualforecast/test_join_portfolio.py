"""Step-2 tests — join extract to TCM."""

import pandas as pd
import pytest

from include.residualforecast import input_config as cfg
from include.residualforecast.exceptions import ResidualForecastError
from include.residualforecast.join_portfolio import (
    benchmark_date_from_forecast_month,
    join_extract_tcm,
    normalize_account_id,
)
from tests.residualforecast.local_reader import read_inputs_from_local

pytest.importorskip("pandas")

FORECAST_MONTH = "2026-06"
BENCHMARK = benchmark_date_from_forecast_month(FORECAST_MONTH)


def _join_local(sample_dir, vehicle_type):
    inputs = read_inputs_from_local(sample_dir, vehicle_type, preview=False)
    return join_extract_tcm(
        inputs["extract"],
        inputs["tcm"],
        inputs["model_lookups"],
        forecast_month=FORECAST_MONTH,
    )


def test_benchmark_date_is_last_day_of_prior_month():
    assert BENCHMARK == pd.Timestamp("2026-05-31")


def test_normalize_account_id_strips_alfa_prefix():
    ids = normalize_account_id(pd.Series(["A55001/1", 55001, "  12345  "]))
    assert ids.tolist() == [55001, 55001, 12345]


def test_pv_join_matches_tcm_accounts(sample_dir):
    result = _join_local(sample_dir, cfg.PV)
    summary = result["summary"]
    portfolio = result["portfolio"]

    assert summary["joined_rows"] == 20193
    assert summary["unmatched_tcm_accounts"] == 3
    assert summary["joined_rows"] < summary["extract_rows"]
    assert summary["joined_rows"] <= summary["tcm_rows"]
    assert "PROPOSAL" in portfolio.columns
    assert "Edited Account Number (LA)" in portfolio.columns
    assert "CAPID" in portfolio.columns
    assert "OFPBALLOON" in portfolio.columns
    assert (portfolio["MonthstoMaturity"] >= 0).all()
    assert (portfolio["ProjectedMileage"] >= 0).all()
    assert summary["capid_populated_pct"] > 90


def test_cv_join_smaller_than_pv(sample_dir):
    pv = _join_local(sample_dir, cfg.PV)
    cv = _join_local(sample_dir, cfg.CV)
    assert cv["summary"]["joined_rows"] < pv["summary"]["joined_rows"]
    assert cv["summary"]["joined_rows"] < cv["summary"]["extract_rows"]


def test_model_lookup_applied(sample_dir):
    result = _join_local(sample_dir, cfg.PV)
    portfolio = result["portfolio"]
    assert "rEPORTModel" in portfolio.columns
    eco = portfolio[portfolio["MODEL"].astype(str).str.upper() == "ECOSPORT"]
    if not eco.empty:
        assert eco["rEPORTModel"].iloc[0] == "ECOSPORT"


def test_newused_t_rows_excluded():
    extract = pd.DataFrame(
        {
            "PROPOSAL": [1, 2],
            "MODEL": ["Puma", "Focus"],
            "MATURITYDATE": ["2027-01-01", "2027-02-01"],
            "REGDATE": ["2024-01-01", "2024-01-01"],
            "NEWUSED": ["N", "T"],
            "ANNUALMILES": [10000, 10000],
            "INITIALMILES": [0, 0],
            "CTERM": [36, 36],
            "CAPID": [100, 200],
        }
    )
    tcm = pd.DataFrame(
        {
            "Edited Account Number (LA)": [1, 2],
            "Model": ["Puma", "Focus"],
        }
    )
    lookups = pd.DataFrame({"ModelInput": ["Puma"], "rEPORTModel": ["PUMA"]})

    result = join_extract_tcm(
        extract,
        tcm,
        lookups,
        benchmark_date=pd.Timestamp("2026-05-31"),
    )

    assert result["summary"]["joined_rows"] == 1
    assert result["summary"]["excluded_newused_t"] == 1
    assert result["portfolio"]["PROPOSAL"].tolist() == [1]


def test_join_requires_benchmark_or_forecast_month():
    extract = pd.DataFrame({"PROPOSAL": [1], "MODEL": ["X"]})
    tcm = pd.DataFrame({"Edited Account Number (LA)": [1]})
    lookups = pd.DataFrame({"ModelInput": ["X"], "rEPORTModel": ["X"]})

    with pytest.raises(ResidualForecastError, match="benchmark_date"):
        join_extract_tcm(extract, tcm, lookups)
