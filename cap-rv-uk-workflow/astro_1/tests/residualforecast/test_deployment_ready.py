"""Deployment readiness — package layout, GCS paths, and DAG wiring."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

import include.residualforecast.gcp_config as cfg
from include.residualforecast.operators.data_load_operators import (
    output_columns,
    write_combined_report,
)

pytest.importorskip("pandas")

LEGACY_MODULES = (
    "include.residualforecast.pipeline",
    "include.residualforecast.join_portfolio",
    "include.residualforecast.read_inputs",
    "include.residualforecast.cap_valuation",
    "include.residualforecast.stage_inputs",
    "include.residualforecast.write_report",
)


def test_no_legacy_root_modules_on_disk():
    root = Path(__file__).resolve().parents[2] / "include" / "residualforecast"
    allowed = {"__init__.py", "gcp_config.py", "utils.py"}
    py_files = {p.name for p in root.glob("*.py")}
    assert py_files <= allowed | set()
    assert (root / "operators" / "data_prep_operators.py").is_file()
    assert (root / "operators" / "data_load_operators.py").is_file()


def test_legacy_modules_not_importable():
    import importlib

    for name in LEGACY_MODULES:
        with pytest.raises(ModuleNotFoundError):
            importlib.import_module(name)


def test_yaml_schema_column_counts():
    assert len(output_columns(cfg.PV)) == 49
    assert len(output_columns(cfg.CV)) == 51


def test_gcs_combined_output_path():
    paths = cfg.build_paths("2026-06", cfg.ALFA)
    filename = cfg.combined_report_filename(cfg.PV)
    expected = f"{paths['combined_output_prefix']}/{filename}"
    assert expected == (
        "residual-forecast/outputs/2026-06/combined/PV Analysed Accounts ALL.xlsx"
    )


def test_write_combined_report_uploads_both_vehicle_types_to_gcs(monkeypatch):
    """Mock GCS upload — confirms PV and CV write to the output bucket path."""
    uploads = []

    def _capture_upload(bucket, blob_path, content, project_id, content_type, client=None):
        uploads.append(
            {
                "bucket": bucket,
                "blob_path": blob_path,
                "project": project_id,
                "size": len(content),
                "content_type": content_type,
            }
        )

    monkeypatch.setattr(
        "include.residualforecast.operators.data_load_operators.upload_bytes_to_gcs",
        _capture_upload,
    )

    cols_pv = output_columns(cfg.PV)
    cols_cv = output_columns(cfg.CV)
    lps_pv = pd.DataFrame([{c: None for c in cols_pv}])
    alfa_pv = pd.DataFrame([{c: None for c in cols_pv}])
    lps_cv = pd.DataFrame([{c: None for c in cols_cv}])
    alfa_cv = pd.DataFrame([{c: None for c in cols_cv}])
    for frame in (lps_pv, alfa_pv, lps_cv, alfa_cv):
        frame["ForecastValue"] = 10000.0

    for vehicle_type, lps, alfa in (
        (cfg.PV, lps_pv, alfa_pv),
        (cfg.CV, lps_cv, alfa_cv),
    ):
        result = write_combined_report(
            vehicle_type,
            forecast_month="2026-06",
            lps_accounts=lps,
            alfa_accounts=alfa,
            preview=False,
        )
        uri = result["write_summary"]["gcs_uri"]
        assert uri.startswith(
            f"gs://{cfg.build_paths('2026-06', cfg.ALFA)['output_bucket']}/"
        )
        assert uri.endswith(cfg.combined_report_filename(vehicle_type))

    assert len(uploads) == 2
    paths = {u["blob_path"] for u in uploads}
    assert "residual-forecast/outputs/2026-06/combined/PV Analysed Accounts ALL.xlsx" in paths
    assert "residual-forecast/outputs/2026-06/combined/CV Analysed Accounts ALL.xlsx" in paths
    assert all(u["content_type"].startswith("application/") for u in uploads)
    assert all(u["size"] > 100 for u in uploads)


def test_dag_import_and_task_ids():
    pytest.importorskip("pendulum")
    pytest.importorskip("airflow")

    from dags.residual_forecast import residual_forecast_dag

    dag = residual_forecast_dag
    assert dag.dag_id == "residual_forecast_dag"
    task_ids = {t.task_id for t in dag.tasks}
    assert task_ids == {
        "stage_inputs",
        "pv_forecast",
        "cv_forecast",
        "send_completion_email",
    }


def test_full_local_pipeline_writes_two_outputs(tmp_path):
    from tests.residualforecast.local_reader import run_full_pipeline_local

    resources = Path(__file__).resolve().parent / "resources" / "inputs"
    manifest = run_full_pipeline_local(
        resources,
        output_root=tmp_path,
        forecast_month="2026-06",
        preview=False,
    )
    assert len(manifest["combined_reports"]) == 2
    names = {r["filename"] for r in manifest["combined_reports"]}
    assert names == {
        "PV Analysed Accounts ALL.xlsx",
        "CV Analysed Accounts ALL.xlsx",
    }
    for report in manifest["combined_reports"]:
        path = Path(report["local_path"])
        assert path.is_file()
        df = pd.read_excel(path, sheet_name="Accounts")
        assert len(df) == report["combined_rows"]
        assert df["ForecastValue"].notna().all()
