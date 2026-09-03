"""Validate that new CAP data is available before the pipeline runs.

Calls List_LatestPackagesForSubscriber via the DataPower SOAP proxy and
compares the latest package date against the current_capdate.txt stored
in GCS. If new data is available, the task succeeds and the pipeline
continues. If not, it raises AirflowSkipException so downstream tasks
with trigger_rule="all_success" are skipped, while "all_done" tasks
(cleanup, email) still fire.
"""
import time
from airflow.sdk import get_current_context
from airflow.sdk.exceptions import AirflowTaskTimeout
from google.cloud import storage
from include.cap_api import (
    acquire_auth_token,
    soap_request,
    credentials,
    NAMESPACE,
)
from include import exceptions as ce
from include.constants import PRODUCT_CODE_MAP, TASK_TIMEOUT_ERROR, UNKNOWN_ERROR, METADATA_CAPDATE_PATH, VALIDATE_NO_NEW_DATA
from include.logging_config import get_logger
from include.xml_utils import parse_xml

logger = get_logger(__name__)


def _get_current_capdate_from_gcs():
    """Read the last successfully loaded cap_date from GCS.

    Returns the date string (e.g. '2026-06-01') or None if the file
    doesn't exist yet (first ever run).
    """
    bucket_name = credentials["bucket"]
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(METADATA_CAPDATE_PATH)

    if not blob.exists():
        logger.info(f"No current_capdate.txt found at gs://{bucket_name}/{METADATA_CAPDATE_PATH} — first run.")
        return None

    content = blob.download_as_text().strip()
    logger.info(f"Current cap_date from GCS: {content}")
    return content


def _get_latest_package_date_from_api():
    """Call List_LatestPackagesForSubscriber and verify all our products share the same date.

    Checks only products in PRODUCT_CODE_MAP (the 8 we ingest). Raises if any
    are missing or have mismatched dates — indicating a partial publish.
    """
    token = acquire_auth_token()
    response = soap_request(token, "List_LatestPackagesForSubscriber")

    root = parse_xml(response.content, "List_LatestPackagesForSubscriber response")
    our_product_ids = set(PRODUCT_CODE_MAP.keys())
    found_dates = {}

    for pkg in root.findall(f".//{{{NAMESPACE}}}PackageDetails"):
        pid = (pkg.findtext(f"{{{NAMESPACE}}}ProductID") or "").strip()
        if pid in our_product_ids:
            raw_date = (pkg.findtext(f"{{{NAMESPACE}}}Package_Date") or "").strip()
            cap_date = raw_date.split("T")[0] if "T" in raw_date else raw_date
            found_dates[pid] = cap_date

    # Verify all our products were found
    missing = our_product_ids - set(found_dates.keys())
    if missing:
        raise RuntimeError(
            f"Products missing from List_LatestPackagesForSubscriber: {missing}"
        )

    # Verify all dates are the same
    unique_dates = set(found_dates.values())
    if len(unique_dates) != 1:
        raise RuntimeError(
            f"Products have mismatched dates (partial publish?): {found_dates}"
        )

    cap_date = unique_dates.pop()
    logger.info(f"Latest package date from CAP API: {cap_date} (all {len(found_dates)} products match)")
    return cap_date


def validate_new_data():
    """Check if new CAP data is available. Skip pipeline if not."""
    context = get_current_context()
    ti = context["ti"]

    try:
        latest_api_date = _get_latest_package_date_from_api()
        current_gcs_date = _get_current_capdate_from_gcs()

        # Push cap_date early — available to email task regardless of outcome
        ti.xcom_push(key="cap_date", value=latest_api_date)

        if current_gcs_date is None:
            # First run — no baseline, proceed with ingestion
            logger.info("No existing cap_date — proceeding with first ingestion.")
            return

        if latest_api_date > current_gcs_date:
            logger.info(
                f"New data available: API={latest_api_date} > GCS={current_gcs_date}. "
                f"Proceeding with ingestion."
            )
            return

        # No new data — CAP has not published on schedule. This is a failure
        # from CAP's side, not ours. Raise a distinct exception so the email
        # clearly communicates "CAP didn't deliver" vs "our pipeline broke."
        logger.warning(
            f"No new data: API={latest_api_date}, GCS={current_gcs_date}. "
            f"CAP has not published new data on expected schedule."
        )
        ti.xcom_push(key="validate_result", value=VALIDATE_NO_NEW_DATA)
        raise ce.NoNewDataException(
            f"CAP has not published new data. "
            f"Latest API date={latest_api_date}, current={current_gcs_date}."
        )

    except ce.BaseCAPException as e:
        logger.error(f"Validation failed: [{e.error_code}] {e.error_message}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "error_code": e.error_code,
            "error_message": e.error_message,
        })
        raise
    except AirflowTaskTimeout as e:
        logger.error(f"Validation timed out: {e}")
        ti.xcom_push(key="error", value={
            "error_code": TASK_TIMEOUT_ERROR,
            "error_message": f"validate_new_data timed out: {e}",
        })
        raise
    except Exception as e:
        logger.error(f"Validation failed with unexpected error: {e}")
        ti.xcom_push(key="error", value={
            "error_code": UNKNOWN_ERROR,
            "error_message": f"validate_new_data failed: {e}",
        })
        raise
    finally:
        time.sleep(5)
