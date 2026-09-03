import time

from airflow.sdk import get_current_context

from include.constants import (
    PRODUCT_CONFIG,
    PRODUCT_NAMES,
    TASK_STAGE_LABELS,
    ERROR_SOURCES,
    VALIDATE_NO_NEW_DATA,
    DETAIL_LABEL_RUN_ID,
    DETAIL_LABEL_CAP_DATE,
    EMAIL_FOOTER,
    DATAPOWER_RESPONSE_LIMIT_KB,
    DATAPOWER_RED_THRESHOLD_PCT,
    DATAPOWER_YELLOW_THRESHOLD_PCT,
)
from include.email_utils import send_email, render_email_html, SECTION_HEADING_STYLE, TABLE_STYLE, TH_STYLE, TD_STYLE
from include.logging_config import get_logger
from datetime import datetime, timezone

logger = get_logger(__name__)


def _get_cap_date(ti):
    """Return the cap_date for this run (pushed by validate_new_data)."""
    return ti.xcom_pull(task_ids="validate_new_data", key="cap_date")


def _collect_failures(ti):
    """Aggregate the `error` XComs pushed by upstream operators.

    Pulls each task's `error` XCom in a single bulk call (no per-map_index
    probing) so absent values don't spam "No XCom value found" warnings.
    Mapped tasks return a list (one entry per product that failed); the single
    staging_to_main task returns one dict. Each entry is tagged with its
    task_id. Returns a flat list of error dicts.
    """
    failures = []
    for task_id, _is_mapped in ERROR_SOURCES:
        pulled = ti.xcom_pull(task_ids=task_id, key="error")
        if not pulled:
            continue
        errors = pulled if isinstance(pulled, list) else [pulled]
        for error_info in errors:
            if error_info:
                failures.append({**error_info, "task_id": task_id})

    logger.debug("Collected %d structured failure record(s): %s", len(failures), failures)
    return failures


def _collect_response_sizes(ti):
    """Pull the per-product DataPower response sizes from cap_to_gcs XComs.

    Single bulk pull across the mapped instances (avoids per-index "No XCom
    value found" warnings). Returns a list of {"product_id", "bytes"} dicts for
    products that were successfully downloaded.
    """
    pulled = ti.xcom_pull(task_ids="cap_to_gcs", key="response_size")
    if not pulled:
        return []
    sizes = pulled if isinstance(pulled, list) else [pulled]
    sizes = [s for s in sizes if s]
    logger.debug("Collected %d response-size record(s): %s", len(sizes), sizes)
    return sizes


def _format_product(product_id):
    """Render a product_id as "Book Name (id / CODE)" when known, else a dash."""
    if not product_id:
        return "\u2014"
    pid = str(product_id)
    name = PRODUCT_NAMES.get(pid)
    config = PRODUCT_CONFIG.get(pid)
    if name and config:
        return f"{name} ({pid} / {config['code']})"
    return pid


def _stage_label(task_id):
    """Map an internal task_id to a friendly pipeline-stage label."""
    return TASK_STAGE_LABELS.get(task_id, task_id)


def _build_size_table(sizes):
    """Build an HTML table of per-product DataPower response sizes with % of limit."""
    limit_bytes = DATAPOWER_RESPONSE_LIMIT_KB * 1024
    rows = ""
    for entry in sorted(sizes, key=lambda s: s.get("bytes", 0), reverse=True):
        size_bytes = entry.get("bytes", 0)
        size_kb = size_bytes / 1024
        pct = (size_bytes / limit_bytes) * 100 if limit_bytes else 0
        if pct >= DATAPOWER_RED_THRESHOLD_PCT:
            bg = "background-color:#f8d7da;"
        elif pct >= DATAPOWER_YELLOW_THRESHOLD_PCT:
            bg = "background-color:#fff3cd;"
        else:
            bg = ""
        rows += (
            f"<tr style='{bg}'>"
            f"<td style='{TD_STYLE}'>{_format_product(entry.get('product_id'))}</td>"
            f"<td style='{TD_STYLE}text-align:right;'>{size_kb:,.1f} KB</td>"
            f"<td style='{TD_STYLE}text-align:right;'>{pct:.1f}%</td>"
            f"</tr>"
        )
    return (
        f"<h3 style='{SECTION_HEADING_STYLE}'>DataPower response sizes "
        f"(limit: {DATAPOWER_RESPONSE_LIMIT_KB:,} KB)</h3>"
        f"<table style='{TABLE_STYLE}'>"
        f"<tr><th style='{TH_STYLE}'>Product</th>"
        f"<th style='{TH_STYLE}text-align:right;'>Response Size</th>"
        f"<th style='{TH_STYLE}text-align:right;'>% of Limit</th></tr>"
        f"{rows}</table>"
    )


def _build_no_new_data_email(dag_id, run_id, cap_date, failures, duration_str):
    """Build (subject, html_body) when CAP has not published new data on schedule."""
    subject = f"[CAP RV UK] NO NEW DATA: cap_date {cap_date or 'unknown'}"
    message = failures[0].get("error_message", "") if failures else ""
    body = render_email_html(
        status="warning",
        heading="CAP RV UK \u2014 No New Data Published",
        subtitle=f"cap_date {cap_date or 'unknown'}",
        detail_rows=[
            ("Workflow", dag_id),
            (DETAIL_LABEL_RUN_ID, run_id),
            (DETAIL_LABEL_CAP_DATE, cap_date or "unknown"),
            ("Duration", duration_str),
        ],
        sections=[
            f"<p style='font-size:13px;color:#333;'>{message}</p>",
            "<p style='font-size:13px;color:#333;margin-top:12px;'>"
            "The workflow triggered on the expected publish date but CAP has not yet "
            "released new data. This is a CAP-side issue. "
            "<b>Manual intervention required</b>: contact CAP HPI and "
            "re-trigger the workflow once data is available.</p>",
        ],
        footer=EMAIL_FOOTER,
    )
    return subject, body


def _build_failure_email(dag_id, run_id, cap_date, failed_task_ids, failures, duration_str):
    """Build (subject, html_body) for a failed run."""
    subject = f"[CAP RV UK] FAILED: Data Ingestion Workflow (cap_date {cap_date or 'unknown'})"

    if failures:
        rows = "".join(
            "<tr>"
            f"<td style='{TD_STYLE}'>{_stage_label(f.get('task_id', ''))}</td>"
            f"<td style='{TD_STYLE}'>{_format_product(f.get('product_id'))}</td>"
            f"<td style='{TD_STYLE}'>{f.get('error_code', '')}</td>"
            f"<td style='{TD_STYLE}'>{f.get('error_message', '')}</td>"
            "</tr>"
            for f in failures
        )
        detail_section = (
            f"<h3 style='{SECTION_HEADING_STYLE}'>Failure details</h3>"
            f"<table style='{TABLE_STYLE}'>"
            f"<tr><th style='{TH_STYLE}'>Failed Operation</th>"
            f"<th style='{TH_STYLE}'>Product / Book</th>"
            f"<th style='{TH_STYLE}'>Error Code</th>"
            f"<th style='{TH_STYLE}'>Message</th></tr>"
            f"{rows}</table>"
        )
    else:
        # No structured error XComs (e.g. a gate/cleanup task itself failed).
        detail_section = (
            f"<h3 style='{SECTION_HEADING_STYLE}'>Failure details</h3>"
            "<p style='font-size:13px;color:#333;'>No structured error details were "
            f"captured. Failed tasks: <b>{', '.join(failed_task_ids) or 'unknown'}</b></p>"
        )

    note = (
        "<p style='font-size:13px;color:#333;margin-top:16px;'>Check the Airflow task "
        "logs for full stack traces. GCS files for this run date were cleaned up "
        "automatically.</p>"
    )
    body = render_email_html(
        status="failure",
        heading="CAP RV UK \u2014 Ingestion Failed",
        subtitle=f"cap_date {cap_date or 'unknown'}",
        detail_rows=[
            ("Workflow", dag_id),
            (DETAIL_LABEL_RUN_ID, run_id),
            (DETAIL_LABEL_CAP_DATE, cap_date or "unknown"),
            ("Duration", duration_str),
        ],
        sections=[detail_section, note],
        footer=EMAIL_FOOTER,
    )
    return subject, body


def _build_success_email(dag_id, run_id, cap_date, sizes, duration_str):
    """Build (subject, html_body) for a successful run."""
    subject = f"[CAP RV UK] SUCCESS: Data Ingestion Workflow (cap_date {cap_date or 'n/a'})"

    product_items = "".join(
        f"<li>{info['code']} \u2192 {info['bq_table']}</li>"
        for info in PRODUCT_CONFIG.values()
    )
    products_section = (
        f"<h3 style='{SECTION_HEADING_STYLE}'>Products promoted to main "
        f"({len(PRODUCT_CONFIG)})</h3>"
        f"<ul style='margin:6px 0 0;padding-left:20px;font-size:13px;color:#333;'>"
        f"{product_items}</ul>"
    )
    body = render_email_html(
        status="success",
        heading="CAP RV UK \u2014 Ingestion Succeeded",
        subtitle=f"cap_date {cap_date or 'n/a'}",
        detail_rows=[
            ("Workflow", dag_id),
            (DETAIL_LABEL_RUN_ID, run_id),
            (DETAIL_LABEL_CAP_DATE, cap_date or "n/a"),
            ("Duration", duration_str),
        ],
        sections=[products_section, _build_size_table(sizes)],
        footer=EMAIL_FOOTER,
    )
    return subject, body

def send_completion_email():
    """Terminal task: send ONE success/failure summary email.

    Wired with trigger_rule="all_done" so it runs after every upstream has
    settled (guaranteeing all `error` / `response_size` XComs are present).

    Outcome is read from a single `run_status` flag set on the two branches
    (the Airflow 3 Task SDK exposes no DagRun.get_task_instances):
      - cleanup_gcs_on_failure (trigger_rule=all_done)   -> FAILED
      - staging_to_main (final success task)             -> SUCCESS
    The run is treated as successful ONLY if SUCCESS was set and FAILED was not.
    """
    try:
        context = get_current_context()
        ti = context["ti"]
        dag_run = context["dag_run"]
        dag_id = context["dag"].dag_id
        run_id = dag_run.run_id

        cap_date = _get_cap_date(ti)
        duration = datetime.now(timezone.utc) - dag_run.start_date
        minutes, seconds = divmod(int(duration.total_seconds()), 60)
        duration_str = f"{minutes}m {seconds}s"
        logger.info(
            "Preparing completion email | DAG: %s | Run: %s | cap_date: %s | Duration: %s",
            dag_id, run_id, cap_date or "unknown", duration_str,
        )

        success_flag = ti.xcom_pull(task_ids="staging_to_main", key="run_status")
        failure_flag = ti.xcom_pull(task_ids="cleanup_gcs_on_failure", key="run_status")
        is_success = success_flag == "SUCCESS" and failure_flag != "FAILED"
        logger.debug(
            "Run status | success_flag=%s | failure_flag=%s | is_success=%s",
            success_flag, failure_flag, is_success,
        )

        if is_success:
            sizes = _collect_response_sizes(ti)
            logger.info("Run SUCCEEDED | cap_date=%s | products=%d", cap_date, len(sizes))
            subject, body = _build_success_email(dag_id, run_id, cap_date, sizes, duration_str)
        else:
            failures = _collect_failures(ti)
            failed_task_ids = sorted({f["task_id"] for f in failures})

            # Route to distinct email if validate flagged "no new data"
            validate_result = ti.xcom_pull(task_ids="validate_new_data", key="validate_result")
            if validate_result == VALIDATE_NO_NEW_DATA:
                logger.warning("Run ended: no new data from CAP (not a pipeline failure).")
                subject, body = _build_no_new_data_email(dag_id, run_id, cap_date, failures, duration_str)
            else:
                logger.error(
                    "Run FAILED | cap_date=%s | failed tasks=%s | structured errors=%d",
                    cap_date, failed_task_ids, len(failures),
                )
                subject, body = _build_failure_email(dag_id, run_id, cap_date, failed_task_ids, failures, duration_str)

        send_email(subject, body)
        # Marker read by the DAG-level failure callback to avoid a duplicate
        # safety-net email (its only job is the dagrun_timeout gap).
        ti.xcom_push(key="email_sent", value=True)
    finally:
        # Always flush: lets Fluent Bit collect final log lines before pod exits,
        # even if the logic above raised.
        time.sleep(5)
