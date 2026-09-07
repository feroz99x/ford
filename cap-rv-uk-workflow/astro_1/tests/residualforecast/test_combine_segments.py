"""Step-6 combine LPS + ALFA tests."""

import pandas as pd
import pytest

from include.residualforecast import input_config as cfg
from include.residualforecast.combine_segments import combine_accounts, combine_segment_reports

pytest.importorskip("pandas")


def test_combine_accounts_appends_lps_then_alfa():
    lps = pd.DataFrame({"PROPOSAL": [1, 2], "Status": ["G", "A"]})
    alfa = pd.DataFrame({"PROPOSAL": [3], "Status": ["R"]})
    combined = combine_accounts(lps, alfa)
    assert combined["PROPOSAL"].tolist() == [1, 2, 3]
    assert len(combined) == 3


def test_combine_reference_cv_files(sample_dir, tmp_path):
    lps_path = sample_dir / "CV Analysed Accounts LPS.xlsx"
    alfa_path = sample_dir / "CV Analysed Accounts ALFA.xlsx"
    if not lps_path.is_file() or not alfa_path.is_file():
        pytest.skip("reference CV analysed accounts not in sample_files")

    lps = pd.read_excel(lps_path, sheet_name="Accounts")
    alfa = pd.read_excel(alfa_path, sheet_name="Accounts")
    result = combine_segment_reports(
        cfg.CV,
        forecast_month="2026-06",
        lps_accounts=lps,
        alfa_accounts=alfa,
        local_output_dir=str(tmp_path),
        preview=False,
    )
    assert result["write_summary"]["combined_rows"] == len(lps) + len(alfa)
    out_file = tmp_path / cfg.combined_report_filename(cfg.CV)
    assert out_file.is_file()
    loaded = pd.read_excel(out_file, sheet_name="Accounts")
    assert len(loaded) == len(lps) + len(alfa)
