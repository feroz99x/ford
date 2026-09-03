from include.exceptions import BaseCAPException
from include.logging_config import get_logger
from include.email_utils import send_email, render_email_html
from plugins.cleanup_gcs_operator import delete_run_gcs_files
from datetime import datetime, timezone

logger = get_logger(__name__)


def _resolve_cap_date(context):
    """Read cap_date from the run's validate_new_data XCom via the callback's `ti`."""
    ti = context.get("ti") or context.get("task_instance")
    if ti is None:
        return None
    try:
        return ti.xcom_pull(task_ids="validate_new_data", key="cap_date") or None
    except Exception as e:
        logger.warning("DAG failure callback: cap_date lookup failed: %s", e)
        return None


def _is_dagrun_timeout(context):
    """Return True/False if the run exceeded dagrun_timeout, or None if unknown."""
    dag = context.get("dag")
    dag_run = context.get("dag_run")
    timeout = getattr(dag, "dagrun_timeout", None) if dag else None
    start = getattr(dag_run, "start_date", None) if dag_run else None
    if timeout is None or start is None:
        return None
    end = getattr(dag_run, "end_date", None) or datetime.now(timezone.utc)
    try:
        return (end - start) >= timeout
    except Exception as e:
        logger.warning("DAG failure callback: duration check failed: %s", e)
        return None


def notify_dagrun_failure(context):
    """DAG-level on_failure_callback — sends the failure email on a dagrun_timeout.

    Every other failure is already reported by the send_completion_email task;
    this fires only when the run timed out (so that task never got to run).
    """
    dag_id = context["dag"].dag_id if context.get("dag") else "unknown"
    run_id = context.get("run_id", "unknown")
    reason = str(context.get("reason", "")).lower()

    # Skip if the terminal email task already sent (no duplicate).
    try:
        ti = context.get("ti") or context.get("task_instance")
        if ti is not None and ti.xcom_pull(task_ids="send_completion_email", key="email_sent"):
            logger.info("DAG failure callback: email already sent for %s/%s — skipping.", dag_id, run_id)
            return
    except Exception as e:
        logger.warning("DAG failure callback: marker unreadable (%s) — using reason=%r.", e, reason)

    duration_timeout = _is_dagrun_timeout(context)
    is_timeout = duration_timeout if duration_timeout is not None else "time" in reason
    if not is_timeout:
        logger.info("DAG failure callback: non-timeout failure (reason=%r) handled by email task — skipping.", reason)
        return

    detected_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    cap_date = _resolve_cap_date(context)

    # The cleanup task was killed by the timeout, so clean up orphaned GCS files here.
    if cap_date:
        try:
            deleted = delete_run_gcs_files(cap_date)
            logger.info("DAG failure callback: cleaned %d GCS file(s) for cap_date=%s.", deleted, cap_date)
        except Exception as e:
            logger.error("DAG failure callback: GCS cleanup failed for cap_date=%s: %s", cap_date, e)
    else:
        logger.warning("DAG failure callback: no cap_date resolved — skipping GCS cleanup.")

    reason_label = "Workflow run timeout (exceeded time limit)"
    explanation = (
        "The workflow run exceeded its time limit and was stopped before finishing. "
        "Check the Airflow logs and re-run."
    )

    subject = f"[CAP RV UK] TIMEOUT: Data Ingestion Workflow (cap_date {cap_date or 'unknown'})"
    sections = [
        f"<p style='font-size:14px;line-height:1.5;color:#333;margin-top:16px;'>{explanation}</p>",
    ]
    body = render_email_html(
        status="warning",
        heading="CAP RV UK \u2014 Workflow Run Failed",
        subtitle=reason_label,
        detail_rows=[
            ("Workflow", dag_id),
            ("Run ID", run_id),
            ("CAP date", cap_date or "unknown"),
            ("Reason", reason_label),
            ("Detected", detected_at),
        ],
        sections=sections,
        footer="Automated safety-net alert \u2014 sent because the run ended before the "
               "normal completion email could be generated.",
    )
    try:
        send_email(subject, body)
        logger.info("DAG failure callback: safety-net email sent for %s/%s.", dag_id, run_id)
    except Exception as e:
        logger.error("DAG failure callback: failed to send safety-net email: %s", e)


def notify_on_failure(context):
    """Send email notification on task failure via custom SMTP.

    Args:
        context: Airflow context dict containing:
            - task_instance: the failed TaskInstance
            - exception: the exception that caused the failure
            - dag_run: the DagRun object
            - task: the task object
    """
    ti = context["task_instance"]
    exception = context["exception"]
    dag_id = context["dag"].dag_id
    task_id = ti.task_id
    log_url = ti.log_url

    if isinstance(exception, BaseCAPException):
        error_code = exception.error_code
        error_message = exception.error_message
    else:
        error_code = "UNKNOWN"
        error_message = str(exception)

    logger.error(
        f"Task failed | DAG: {dag_id} | Task: {task_id} | "
        f"Error Code: {error_code} | Message: {error_message} | "
        f"Log: {log_url}"
    )
