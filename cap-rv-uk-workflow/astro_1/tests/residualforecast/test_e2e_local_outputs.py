"""Write full pipeline Excel outputs to tests/output/ for manual validation.

Not run by default — opt in with the ``e2e`` marker:

    pytest tests/residualforecast/test_e2e_local_outputs.py -m e2e -s

Outputs mirror production GCS layout under ``tests/output/{month}/combined/``.
"""

import json

import pytest

import include.residualforecast.gcp_config as cfg
from tests.conftest import LOCAL_OUTPUT_DIR
from tests.residualforecast.local_reader import run_full_pipeline_local

pytest.importorskip("pandas")


@pytest.mark.e2e
def test_write_all_outputs_for_validation(sample_dir, forecast_month):
    local_output_dir = LOCAL_OUTPUT_DIR
    cap_dir = sample_dir / "capfiles"
    if not cap_dir.is_dir():
        pytest.skip("sample capfiles not found")

    manifest = run_full_pipeline_local(
        sample_dir,
        output_root=local_output_dir,
        forecast_month=forecast_month,
        preview=False,
    )

    assert manifest["combined_reports"], "No combined reports written — check sample_files inputs"
    for summary in manifest["combined_reports"]:
        path = summary["local_path"]
        assert path.endswith(".xlsx")
        assert summary["combined_rows"] > 0

    manifest_path = local_output_dir / forecast_month / "manifest.json"
    assert manifest_path.is_file()
    saved = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert saved["forecast_month"] == forecast_month

    pv_all = (
        local_output_dir
        / forecast_month
        / "combined"
        / cfg.combined_report_filename(cfg.PV)
    )
    assert pv_all.is_file(), f"Expected PV ALL report at {pv_all}"

    if len(manifest["combined_reports"]) == len(cfg.VEHICLE_TYPES):
        for summary in manifest["combined_reports"]:
            assert (
                local_output_dir / forecast_month / "combined" / summary["filename"]
            ).is_file()
