"""Step-0 staging tests — upstream → input bucket."""

from unittest.mock import MagicMock

import pytest

from include.residualforecast import input_config as cfg
from include.residualforecast.stage_inputs import (
    _dest_tcm_name,
    _match_blob_name,
    csv_bytes_to_xlsx_bytes,
    month_label,
    stage_monthly_inputs,
    verify_lps_extract_present,
)

pytest.importorskip("pandas")


def test_month_label():
    assert month_label("2026-06") == "June 26"
    assert month_label("2026-09") == "September 26"


def test_dest_tcm_names():
    label = "June 26"
    assert "Car_ALFA" in _dest_tcm_name(cfg.ALFA, "pv", label)
    assert "CV_ALFA" in _dest_tcm_name(cfg.ALFA, "cv", label)
    assert "Car " in _dest_tcm_name(cfg.LPS, "pv", label)
    assert "CV " in _dest_tcm_name(cfg.LPS, "cv", label)
    assert "ALFA" not in _dest_tcm_name(cfg.LPS, "pv", label)


def test_match_blob_rejects_alfa_for_lps_car():
    names = [
        "1213_TCM_Information_for_Residual_Risk_Forecasting_Car_ALFA.xlsx",
        "1213_TCM_Information_for_Residual_Risk_Forecasting_Car.xlsx",
    ]
    match = _match_blob_name(names, "*Car*", reject_substr="ALFA")
    assert match.endswith("_Car.xlsx")


def test_csv_bytes_to_xlsx_bytes():
    content = b"PROPOSAL,CAPID\n123,456\n"
    xlsx = csv_bytes_to_xlsx_bytes(content)
    assert xlsx[:2] == b"PK"


def test_verify_lps_extract_present():
    client = MagicMock()
    blob = MagicMock()
    blob.name = (
        "residual-forecast/inputs/2026-09/lps/LPS Extract September 26.xlsx"
    )
    client.list_blobs.return_value = [blob]
    env = {"input_bucket": "input-bkt"}
    result = verify_lps_extract_present(client, env, "2026-09")
    assert result.action == "verified"
    assert "LPS Extract" in result.dest_uri


def test_stage_monthly_inputs_skip():
    result = stage_monthly_inputs(
        forecast_month="2026-09",
        skip_staging=True,
        preview=False,
    )
    assert result["summary"]["skipped"] is True
