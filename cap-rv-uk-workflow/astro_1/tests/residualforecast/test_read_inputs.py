"""Step-1 tests using dummy resources (fast)."""

import pytest

import include.residualforecast.gcp_config as cfg
from tests.residualforecast.local_reader import read_inputs_from_local

pytest.importorskip("pandas")


def test_pv_loads_all_files(resources_dir):
    result = read_inputs_from_local(resources_dir, cfg.PV, preview=False)
    assert result["vehicle_type"] == cfg.PV
    assert "PROPOSAL" in result["extract"].columns
    assert "CAPID" in result["extract"].columns
    assert "Edited Account Number (LA)" in result["tcm"].columns
    assert result["forecast_params"]["Auction Performance"] == pytest.approx(0.993)


def test_cv_loads_tcm_not_pv(resources_dir):
    result = read_inputs_from_local(resources_dir, cfg.CV, preview=False)
    assert result["vehicle_type"] == cfg.CV
    assert result["summary"]["tcm_rows"] < result["summary"]["extract_rows"]


def test_extract_has_mixed_portfolio(resources_dir):
    result = read_inputs_from_local(resources_dir, cfg.PV, preview=False)
    models = set(result["extract"]["MODEL"].dropna().astype(str))
    assert "Puma" in models
    assert "Fiesta" in models


def test_unknown_vehicle_type_raises():
    with pytest.raises(ValueError):
        cfg.files_for_run(cfg.ALFA, "LPS")


def test_unknown_segment_raises():
    with pytest.raises(ValueError):
        cfg.files_for_run("unknown", cfg.PV)
