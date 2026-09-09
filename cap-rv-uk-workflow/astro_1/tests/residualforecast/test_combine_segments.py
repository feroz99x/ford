"""Step-6 combine LPS + ALFA tests."""

import pandas as pd
import pytest

import include.residualforecast.gcp_config as cfg
from include.residualforecast.operators.data_load_operators import (
    combine_accounts,
    write_combined_report,
)

pytest.importorskip("pandas")


def test_combine_accounts_appends_lps_then_alfa():
    lps = pd.DataFrame({"PROPOSAL": [1, 2], "Status": ["G", "A"]})
    alfa = pd.DataFrame({"PROPOSAL": [3], "Status": ["R"]})
    combined = combine_accounts(lps, alfa, cfg.PV)
    assert combined["PROPOSAL"].tolist() == [1, 2, 3]
    assert len(combined) == 3


def test_combine_cv_from_dummy_resources(resources_dir, tmp_path):
    from include.residualforecast.operators.data_load_operators import format_analysed_accounts
    from tests.residualforecast.local_reader import forecast_pipeline_from_local
    from tests.residualforecast.resources.fixtures import ALFA_CV_IDS, LPS_CV_IDS

    lps = forecast_pipeline_from_local(
        resources_dir, cfg.CV, segment=cfg.LPS, forecast_month="2026-06", preview=False
    )
    alfa = forecast_pipeline_from_local(
        resources_dir, cfg.CV, segment=cfg.ALFA, forecast_month="2026-06", preview=False
    )
    lps_accounts = format_analysed_accounts(
        lps["portfolio"], lps["forecast_params"], cfg.CV
    )
    alfa_accounts = format_analysed_accounts(
        alfa["portfolio"], alfa["forecast_params"], cfg.CV
    )

    result = write_combined_report(
        cfg.CV,
        forecast_month="2026-06",
        lps_accounts=lps_accounts,
        alfa_accounts=alfa_accounts,
        local_output_dir=str(tmp_path),
        preview=False,
    )
    assert result["write_summary"]["combined_rows"] == len(LPS_CV_IDS) + len(ALFA_CV_IDS)
    out_file = tmp_path / cfg.combined_report_filename(cfg.CV)
    assert out_file.is_file()
    loaded = pd.read_excel(out_file, sheet_name="Accounts")
    assert len(loaded) == len(LPS_CV_IDS) + len(ALFA_CV_IDS)
