"""Unit tests for residual forecast notification emails."""

from include.residualforecast import send_email_operator as se


def test_build_success_email_includes_outputs():
    outputs = [
        {
            "vehicle_type": "PV",
            "filename": "PV Analysed Accounts ALL.xlsx",
            "combined_rows": 109960,
            "gcs_uri": "gs://bucket/out/PV Analysed Accounts ALL.xlsx",
        }
    ]
    subject, body = se._build_success_email(
        "residual_forecast_dag",
        "manual__2026-09-17",
        "2026-08",
        "2026-08-01",
        outputs,
        "12m 30s",
    )
    assert "SUCCESS" in subject
    assert "2026-08" in subject
    assert "PV Analysed Accounts ALL.xlsx" in body
    assert "109960" in body


def test_build_failure_email_renders_failure_table():
    failures = [
        {
            "task_id": "cv_forecast",
            "error_code": "RF1001",
            "error_message": "CV/alfa: only 45.3% of rows have ForecastValue (minimum 80.0%)",
        }
    ]
    subject, body = se._build_failure_email(
        "residual_forecast_dag",
        "manual__2026-09-17",
        "2026-08",
        "2026-08-01",
        failures,
        "8m 10s",
    )
    assert "FAILED" in subject
    assert "CV forecast" in body
    assert "RF1001" in body
    assert "45.3%" in body
