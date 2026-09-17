"""Terminal success/failure email for residual_forecast_dag."""

from __future__ import annotations

import time
from datetime import datetime, timezone

import include.residualforecast.gcp_config as cfg
from include.email_utils import (
    SECTION_HEADING_STYLE,
    TABLE_STYLE,
    TD_STYLE,
    TH_STYLE,
    render_email_html,
    send_email,
)

TASK_STAGE_LABELS = {
    "stage_inputs": "Input staging",
    "pv_forecast": "PV forecast",
    "cv_forecast": "CV forecast",
}

MONITORED_TASKS = ("stage_inputs", "pv_forecast", "cv_forecast")
EMAIL_FOOTER = "Automated notification."


def _stage_label(task_id: str) -> str:
    return TASK_STAGE_LABELS.get(task_id, task_id)


def _collect_failures(ti) -> list[dict]:
    failures = []
    for task_id in MONITORED_TASKS:
        status = ti.xcom_pull(task_ids=task_id, key="run_status")
        if status == "SUCCESS":
            continue
        error = ti.xcom_pull(task_ids=task_id, key="error") or {}
        if error:
            failures.append({**error, "task_id": error.get("task_id") or task_id})
        else:
            failures.append(
                {
                    "task_id": task_id,
                    "error_code": "RF9999",
                    "error_message": (
                        "Task did not complete successfully "
                        "(check Airflow logs — may be OOM or pod kill)."
                    ),
                }
            )
    return failures


def _collect_outputs(ti) -> list[dict]:
    outputs = []
    for task_id in ("pv_forecast", "cv_forecast"):
        summary = ti.xcom_pull(task_ids=task_id, key="write_summary")
        if summary:
            outputs.append({**summary, "task_id": task_id})
    return outputs


def _build_outputs_section(outputs: list[dict]) -> str:
    if not outputs:
        return (
            "<p style='font-size:13px;color:#333;'>No output files were recorded.</p>"
        )

    rows = ""
    for item in outputs:
        vehicle = item.get("vehicle_type") or item.get("task_id", "")
        rows += (
            "<tr>"
            f"<td style='{TD_STYLE}'>{vehicle}</td>"
            f"<td style='{TD_STYLE}'>{item.get('filename', '—')}</td>"
            f"<td style='{TD_STYLE}'>{item.get('combined_rows', '—')}</td>"
            f"<td style='{TD_STYLE}'>{item.get('gcs_uri') or item.get('local_path') or '—'}</td>"
            "</tr>"
        )
    return (
        f"<h3 style='{SECTION_HEADING_STYLE}'>Output files</h3>"
        f"<table style='{TABLE_STYLE}'>"
        f"<tr><th style='{TH_STYLE}'>Vehicle</th>"
        f"<th style='{TH_STYLE}'>File</th>"
        f"<th style='{TH_STYLE}'>Rows</th>"
        f"<th style='{TH_STYLE}'>Location</th></tr>"
        f"{rows}</table>"
    )


def _build_failure_email(
    dag_id,
    run_id,
    forecast_month,
    cap_date,
    failures,
    duration_str,
):
    subject = (
        f"[CAP RV UK] FAILED: Residual Forecast "
        f"(forecast_month {forecast_month or 'unknown'})"
    )

    rows = "".join(
        "<tr>"
        f"<td style='{TD_STYLE}'>{_stage_label(item.get('task_id', ''))}</td>"
        f"<td style='{TD_STYLE}'>{item.get('error_code', '')}</td>"
        f"<td style='{TD_STYLE}'>{item.get('error_message', '')}</td>"
        "</tr>"
        for item in failures
    )
    detail_section = (
        f"<h3 style='{SECTION_HEADING_STYLE}'>Failure details</h3>"
        f"<table style='{TABLE_STYLE}'>"
        f"<tr><th style='{TH_STYLE}'>Failed Operation</th>"
        f"<th style='{TH_STYLE}'>Error Code</th>"
        f"<th style='{TH_STYLE}'>Message</th></tr>"
        f"{rows}</table>"
    )
    note = (
        "<p style='font-size:13px;color:#333;margin-top:16px;'>"
        "Check the Airflow task logs for full stack traces.</p>"
    )
    body = render_email_html(
        status="failure",
        heading="CAP RV UK — Residual Forecast Failed",
        subtitle=f"forecast_month {forecast_month or 'unknown'}",
        detail_rows=[
            ("Workflow", dag_id),
            ("Run ID", run_id),
            ("Forecast month", forecast_month or "unknown"),
            ("CAP date", cap_date or "unknown"),
            ("Duration", duration_str),
        ],
        sections=[detail_section, note],
        footer=EMAIL_FOOTER,
    )
    return subject, body


def _build_success_email(
    dag_id,
    run_id,
    forecast_month,
    cap_date,
    outputs,
    duration_str,
):
    subject = (
        f"[CAP RV UK] SUCCESS: Residual Forecast "
        f"(forecast_month {forecast_month or 'unknown'})"
    )
    body = render_email_html(
        status="success",
        heading="CAP RV UK — Residual Forecast Succeeded",
        subtitle=f"forecast_month {forecast_month or 'unknown'}",
        detail_rows=[
            ("Workflow", dag_id),
            ("Run ID", run_id),
            ("Forecast month", forecast_month or "unknown"),
            ("CAP date", cap_date or "unknown"),
            ("Duration", duration_str),
        ],
        sections=[_build_outputs_section(outputs)],
        footer=EMAIL_FOOTER,
    )
    return subject, body


def send_completion_email():
    """Send one consolidated success/failure email for the DAG run."""
    from airflow.sdk import get_current_context

    try:
        context = get_current_context()
        ti = context["ti"]
        dag_run = context["dag_run"]
        dag_id = context["dag"].dag_id
        run_id = dag_run.run_id

        forecast_month = (
            ti.xcom_pull(task_ids="stage_inputs", key="forecast_month")
            or ti.xcom_pull(task_ids="pv_forecast", key="forecast_month")
            or ti.xcom_pull(task_ids="cv_forecast", key="forecast_month")
        )
        cap_date = (
            ti.xcom_pull(task_ids="stage_inputs", key="cap_date")
            or ti.xcom_pull(task_ids="pv_forecast", key="cap_date")
            or ti.xcom_pull(task_ids="cv_forecast", key="cap_date")
        )

        duration = datetime.now(timezone.utc) - dag_run.start_date
        minutes, seconds = divmod(int(duration.total_seconds()), 60)
        duration_str = f"{minutes}m {seconds}s"

        failures = _collect_failures(ti)
        is_success = not failures

        if is_success:
            outputs = _collect_outputs(ti)
            subject, body = _build_success_email(
                dag_id,
                run_id,
                forecast_month,
                cap_date,
                outputs,
                duration_str,
            )
        else:
            subject, body = _build_failure_email(
                dag_id,
                run_id,
                forecast_month,
                cap_date,
                failures,
                duration_str,
            )

        send_email(subject, body, recipients=cfg.email_recipients())
        ti.xcom_push(key="email_sent", value=True)
    finally:
        time.sleep(5)
