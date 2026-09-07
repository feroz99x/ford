"""Step-5 write segment report tests."""

import pandas as pd
import pytest

from include.residualforecast import input_config as cfg
from include.residualforecast.output_schema import ACCOUNTS_SHEET

pytest.importorskip("pandas")

PARAMS = {"Auction Performance": 0.993, "Auction Costs": 221.0}


def test_write_alfa_pv_report_local(sample_dir, tmp_path):
    cap_dir = sample_dir / "capfiles"
    if not cap_dir.is_dir():
        pytest.skip("sample capfiles not found")

    from tests.residualforecast.local_reader import write_report_from_local

    result = write_report_from_local(
        sample_dir,
        cfg.PV,
        segment=cfg.ALFA,
        output_dir=tmp_path,
        forecast_month="2026-06",
        preview=False,
    )
    path = result["write_summary"]["local_path"]
    assert path.endswith("Analysed Accounts.xlsx")
    loaded = pd.read_excel(path, sheet_name=ACCOUNTS_SHEET)
    assert len(loaded) == result["write_summary"]["rows"]
    assert "ForecastValue" in loaded.columns
    assert "Status" in loaded.columns
    assert loaded["Status"].isin(["G", "A", "R"]).all()
