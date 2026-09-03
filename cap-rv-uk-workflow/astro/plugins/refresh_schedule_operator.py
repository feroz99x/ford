"""Refresh the CAP publish schedule from the List_MonthlyDownloadDate SOAP API.

Parses the DownloadDate values from the response and updates the Airflow
Variable 'cap_publish_schedule' with a sorted JSON list of date strings.
"""
import json
import time
from airflow.sdk import Variable, get_current_context
from airflow.sdk.exceptions import AirflowTaskTimeout
from include.cap_api import acquire_auth_token, soap_request, NAMESPACE
from include import exceptions as ce
from include.constants import TASK_TIMEOUT_ERROR, UNKNOWN_ERROR
from include.email_utils import send_email, render_email_html
from include.logging_config import get_logger
from include.xml_utils import parse_xml

logger = get_logger(__name__)


def refresh_publish_schedule():
    """Fetch publish dates from CAP API and update the Airflow Variable."""
    context = get_current_context()
    ti = context["ti"]

    try:
        token = acquire_auth_token()
        response = soap_request(token, "List_MonthlyDownloadDate")

        root = parse_xml(response.content, "List_MonthlyDownloadDate response")
        dates = []
        for entry in root.findall(f".//{{{NAMESPACE}}}MonthlyDownloadDate"):
            download_date_elem = entry.find(f"{{{NAMESPACE}}}DownloadDate")
            if download_date_elem is not None and download_date_elem.text:
                raw = download_date_elem.text.strip()
                date_str = raw.split("T")[0] if "T" in raw else raw
                dates.append(date_str)

        if not dates:
            raise ce.ScheduleRefreshException(
                "No dates returned from List_MonthlyDownloadDate"
            )

        dates.sort()
        logger.info(f"Fetched {len(dates)} publish dates from CAP API: {dates[0]} to {dates[-1]}")

        Variable.set("cap_publish_schedule", json.dumps(dates))
        logger.info("Updated Airflow Variable 'cap_publish_schedule' successfully.")

        # Push result for the terminal email task
        ti.xcom_push(key="refresh_status", value="success")
        ti.xcom_push(key="dates_count", value=len(dates))
        ti.xcom_push(key="dates_range", value=f"{dates[0]} to {dates[-1]}")

    except ce.BaseCAPException as e:
        logger.error(f"Schedule refresh failed: [{e.error_code}] {e.error_message}")
        ti.xcom_push(key="refresh_status", value="failure")
        ti.xcom_push(key="error", value=e.error_message)
        raise
    except AirflowTaskTimeout as e:
        logger.error(f"Schedule refresh timed out: {e}")
        ti.xcom_push(key="refresh_status", value="failure")
        ti.xcom_push(key="error", value=f"Task timed out: {e}")
        raise
    except Exception as e:
        logger.error(f"Schedule refresh failed: {e}")
        ti.xcom_push(key="refresh_status", value="failure")
        ti.xcom_push(key="error", value=str(e))
        raise
    finally:
        time.sleep(5)


def send_refresh_email():
    """Terminal email task: sends ONE success or failure email for the refresh DAG."""
    try:
        context = get_current_context()
        ti = context["ti"]

        status = ti.xcom_pull(task_ids="refresh_publish_schedule", key="refresh_status") or "failure"

        if status == "success":
            count = ti.xcom_pull(task_ids="refresh_publish_schedule", key="dates_count")
            date_range = ti.xcom_pull(task_ids="refresh_publish_schedule", key="dates_range")
            subject = f"[CAP RV UK] Annual Schedule Refresh: SUCCESS ({count} dates loaded)"
            body = render_email_html(
                status="success",
                heading="CAP RV UK: Annual Schedule Refresh Succeeded",
                subtitle=f"{count} publish dates loaded",
                detail_rows=[
                    ("Workflow", "cap_refresh_schedule"),
                    ("Dates fetched", str(count)),
                    ("Range", date_range or "N/A"),
                ],
                sections=[
                    "<p style='font-size:13px;color:#333;'>This is the annual schedule refresh workflow "
                    + "(not the monthly ingestion workflow). It fetches CAP publish dates from the API "
                    + "and updates the schedule. "
                    + "The monthly ingestion workflow uses these dates to determine when to run.</p>"
                ],
                footer="Automated completion summary.",
            )
        else:
            error_msg = ti.xcom_pull(task_ids="refresh_publish_schedule", key="error") or "Unknown"
            subject = "[CAP RV UK] Annual Schedule Refresh: FAILED"
            body = render_email_html(
                status="failure",
                heading="CAP RV UK: Annual Schedule Refresh Failed",
                subtitle="Manual intervention required",
                detail_rows=[
                    ("Workflow", "cap_refresh_schedule"),
                    ("Error", error_msg),
                ],
                sections=[
                    "<p style='font-size:13px;color:#333;'>This is the annual schedule refresh workflow "
                    + "(not the monthly ingestion workflow). It failed to fetch CAP publish dates. "
                    + "The monthly ingestion workflow will continue using the existing schedule "
                    + "until this is resolved. Re-trigger this workflow or update the schedule manually.</p>"
                ],
                footer="Automated completion summary.",
            )

        send_email(subject, body)
    finally:
        time.sleep(5)
