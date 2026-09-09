"""Step-5 write combined report tests."""

import pandas as pd
import pytest

import include.residualforecast.gcp_config as cfg
from include.residualforecast.operators.data_load_operators import ACCOUNTS_SHEET

pytest.importorskip("pandas")


def test_write_pv_combined_report_local(resources_dir, tmp_path):
    from tests.residualforecast.local_reader import run_vehicle_forecast_local
    from tests.residualforecast.resources.fixtures import ALFA_PV_IDS, LPS_PV_IDS

    result = run_vehicle_forecast_local(
        resources_dir,
        cfg.PV,
        output_root=tmp_path,
        forecast_month="2026-06",
        preview=False,
    )
    path = result["write_summary"]["local_path"]
    assert path.endswith("PV Analysed Accounts ALL.xlsx")
    loaded = pd.read_excel(path, sheet_name=ACCOUNTS_SHEET)
    assert len(loaded) == len(LPS_PV_IDS) + len(ALFA_PV_IDS)
    assert len(loaded) == result["write_summary"]["combined_rows"]
    assert "ForecastValue" in loaded.columns
    assert "Status" in loaded.columns
    assert loaded["Status"].isin(["G", "A", "R"]).all()
