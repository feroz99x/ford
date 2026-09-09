"""Fast pipeline tests using dummy files in tests/residualforecast/resources/."""

import json
from pathlib import Path

import pandas as pd
import pytest

import include.residualforecast.gcp_config as cfg
from tests.residualforecast.resources.fixtures import (
    ALFA_CV_IDS,
    ALFA_PV_IDS,
    FORECAST_MONTH,
    LPS_CV_IDS,
    LPS_PV_IDS,
    manifest_path,
)
from tests.residualforecast.local_reader import run_vehicle_forecast_local

pytest.importorskip("pandas")


def _load_manifest():
    return json.loads(manifest_path().read_text(encoding="utf-8"))


def test_resources_manifest_row_counts():
    manifest = _load_manifest()
    by_type = {item["vehicle_type"]: item for item in manifest["outputs"]}
    assert by_type["PV"]["combined_rows"] == len(LPS_PV_IDS) + len(ALFA_PV_IDS)
    assert by_type["CV"]["combined_rows"] == len(LPS_CV_IDS) + len(ALFA_CV_IDS)
    assert by_type["PV"]["combined_rows"] <= 50
    assert by_type["CV"]["combined_rows"] <= 50


def test_pv_pipeline_matches_expected(resources_dir, expected_dir, tmp_path):
    manifest = _load_manifest()
    expected_pv = expected_dir / cfg.combined_report_filename(cfg.PV)

    result = run_vehicle_forecast_local(
        resources_dir,
        cfg.PV,
        output_root=tmp_path,
        forecast_month=FORECAST_MONTH,
        preview=False,
    )
    actual_path = Path(result["write_summary"]["local_path"])
    assert actual_path.is_file()

    expected = pd.read_excel(expected_pv, sheet_name="Accounts")
    actual = pd.read_excel(actual_path, sheet_name="Accounts")

    assert list(actual.columns) == list(expected.columns)
    assert len(actual) == len(expected)
    assert set(actual["PROPOSAL"]) == set(expected["PROPOSAL"])

    exp_row = expected.loc[expected["PROPOSAL"] == ALFA_PV_IDS[0]].iloc[0]
    act_row = actual.loc[actual["PROPOSAL"] == ALFA_PV_IDS[0]].iloc[0]
    assert act_row["CAPID"] == exp_row["CAPID"]
    assert act_row["ForecastValue"] == pytest.approx(exp_row["ForecastValue"])
    assert act_row["Status"] in {"G", "A", "R"}


def test_cv_pipeline_matches_expected(resources_dir, expected_dir, tmp_path):
    expected_cv = expected_dir / cfg.combined_report_filename(cfg.CV)

    result = run_vehicle_forecast_local(
        resources_dir,
        cfg.CV,
        output_root=tmp_path,
        forecast_month=FORECAST_MONTH,
        preview=False,
    )
    actual = pd.read_excel(result["write_summary"]["local_path"], sheet_name="Accounts")
    expected = pd.read_excel(expected_cv, sheet_name="Accounts")

    assert len(actual) == len(expected) == len(LPS_CV_IDS) + len(ALFA_CV_IDS)
    assert list(actual.columns) == list(expected.columns)
