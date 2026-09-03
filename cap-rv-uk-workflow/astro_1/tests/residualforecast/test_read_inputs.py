"""Step-1 tests using local sample_files."""

import pytest

from include.residualforecast import input_config as cfg
from tests.residualforecast.local_reader import read_inputs_from_local

pytest.importorskip("pandas")


def test_pv_loads_all_files(sample_dir):
    result = read_inputs_from_local(sample_dir, cfg.PV)
    assert result["vehicle_type"] == cfg.PV
    assert "PROPOSAL" in result["extract"].columns
    assert "CAPID" in result["extract"].columns
    assert "Edited Account Number (LA)" in result["tcm"].columns
    assert result["forecast_params"]["Auction Performance"] == pytest.approx(0.993)
    assert len(result["cap_schemas"]["cprval"]) > 30


def test_cv_loads_tcm_not_pv(sample_dir):
    result = read_inputs_from_local(sample_dir, cfg.CV)
    assert result["vehicle_type"] == cfg.CV
    assert result["summary"]["tcm_rows"] < result["summary"]["extract_rows"]


def test_extract_has_mixed_portfolio(sample_dir):
    result = read_inputs_from_local(sample_dir, cfg.PV)
    models = set(result["extract"]["MODEL"].dropna().astype(str))
    assert len(models) > 5


def test_unknown_vehicle_type_raises():
    with pytest.raises(ValueError):
        cfg.files_for_vehicle_type("LPS")
