"""Step-1 tests using local sample_files.

To see top-10 DataFrame previews in the terminal, pytest must not capture stdout:

    pytest tests/residualforecast/test_read_inputs.py -s

Or run without pytest:

    python tests/residualforecast/local_reader.py PV
"""

import pytest

from include.residualforecast import input_config as cfg
from tests.residualforecast.local_reader import read_inputs_from_local

pytest.importorskip("pandas")


def test_pv_loads_all_files(sample_dir):
    result = read_inputs_from_local(sample_dir, cfg.PV, preview=True)
    assert result["vehicle_type"] == cfg.PV
    assert "PROPOSAL" in result["extract"].columns
    assert "CAPID" in result["extract"].columns
    assert "Edited Account Number (LA)" in result["tcm"].columns
    assert result["forecast_params"]["Auction Performance"] == pytest.approx(0.993)


def test_cv_loads_tcm_not_pv(sample_dir):
    result = read_inputs_from_local(sample_dir, cfg.CV, preview=True)
    assert result["vehicle_type"] == cfg.CV
    assert result["summary"]["tcm_rows"] < result["summary"]["extract_rows"]


def test_extract_has_mixed_portfolio(sample_dir):
    result = read_inputs_from_local(sample_dir, cfg.PV, preview=True)
    models = set(result["extract"]["MODEL"].dropna().astype(str))
    assert len(models) > 5


def test_unknown_vehicle_type_raises():
    with pytest.raises(ValueError):
        cfg.files_for_run(cfg.ALFA, "LPS")


def test_unknown_segment_raises():
    with pytest.raises(ValueError):
        cfg.files_for_run("unknown", cfg.PV)
