import json
import time
from google.cloud import storage
from airflow.sdk import Variable, get_current_context
from airflow.sdk.exceptions import AirflowTaskTimeout
from include.constants import PRODUCT_CODE_MAP, TASK_TIMEOUT_ERROR, UNKNOWN_ERROR, VALIDATE_NO_NEW_DATA
from include import exceptions as ce
from include.logging_config import get_logger

logger = get_logger(__name__)

credentials = json.loads(Variable.get("astro-cap-rv-uk-workflow"))


def delete_run_gcs_files(cap_date):
    """Delete every product file under a run's cap_date folder in GCS.

    Returns the number of blobs deleted. Shared by the cleanup task and the
    DAG-level timeout callback (which runs when the cleanup task never got the
    chance to, e.g. on a dagrun_timeout).
    """
    bucket_name = credentials["bucket"]
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    deleted_count = 0
    for product_id in PRODUCT_CODE_MAP.keys():
        prefix = f"{cap_date}/{product_id}/"
        for blob in bucket.list_blobs(prefix=prefix):
            logger.info(f"Deleting: gs://{bucket_name}/{blob.name}")
            blob.delete()
            deleted_count += 1
    return deleted_count


def cleanup_gcs_on_failure():
    """Delete all GCS files uploaded during this run's cap_date.

    Runs on every outcome (trigger_rule="all_done") so it waits for all
    upstream tasks to finish — preventing the race condition where cleanup
    fires while uploads are still in progress. A success guard at the top
    no-ops when the full pipeline succeeded.

    Deletes the cap_date folder for each product:
      gs://{bucket}/{cap_date}/{product_id}/

    This is safe because:
    - cap_date folders are isolated per run — deleting this run's folder
      does not affect historical data.
    - staging_tasks only run after ALL ingest tasks succeed, so no
      downstream task has consumed these files yet.
    """
    context = get_current_context()
    ti = context["ti"]

    try:
        # No-new-data guard: if validate_new_data skipped the pipeline, nothing
        # was uploaded — exit immediately without error.
        validate_result = ti.xcom_pull(task_ids="validate_new_data", key="validate_result")
        if validate_result == VALIDATE_NO_NEW_DATA:
            logger.info("No new data this run — nothing to clean up.")
            return

        # Success guard: trigger_rule="all_done" means this task runs on EVERY
        # outcome. If staging_to_main pushed SUCCESS, the run is healthy — skip.
        success_flag = ti.xcom_pull(task_ids="staging_to_main", key="run_status")
        if success_flag == "SUCCESS":
            logger.info("Run succeeded — nothing to clean up.")
            return

        # If we reach here, at least one upstream failed. Mark the run as FAILED
        # so the terminal email task can report it.
        ti.xcom_push(key="run_status", value="FAILED")

        # Bulk-pull error XComs from all mapped ingest tasks.
        errors_list = ti.xcom_pull(task_ids="cap_to_gcs", key="error") or []

        failed_products = [e for e in (errors_list if isinstance(errors_list, list) else [errors_list]) if e]
        for error_info in failed_products:
            logger.error(
                f"Failed product {error_info['product_id']}: "
                f"[{error_info['error_code']}] {error_info['error_message']}"
            )

        # Get cap_date from validate_new_data (single source of truth)
        cap_date = ti.xcom_pull(task_ids="validate_new_data", key="cap_date")

        if not cap_date:
            raise ce.GCSCleanupNoCapDateException(
                "No cap_date found in XCom — no products uploaded to GCS this run. Nothing to clean up."
            )

        logger.info(f"Total failures with XCom details: {len(failed_products)}. Cleaning GCS for cap_date={cap_date}...")

        # Delete all product files for this cap_date from GCS
        bucket_name = credentials["bucket"]
        deleted_count = delete_run_gcs_files(cap_date)

        if deleted_count > 0:
            logger.info(
                f"Cleanup complete: deleted {deleted_count} files from "
                f"gs://{bucket_name}/{cap_date}/"
            )
        else:
            logger.info(
                f"Cleanup: no files found in gs://{bucket_name}/{cap_date}/ "
                f"(failed tasks may have errored before uploading)"
            )

        # Cleanup succeeded — clear any stale error from a prior retry.
        ti.xcom_push(key="error", value=None)

    except ce.BaseCAPException as e:
        logger.error(f"Cleanup failed: [{e.error_code}] {e.error_message}")
        ti.xcom_push(key="error", value={
            "task": "cleanup_gcs_on_failure",
            "error_code": e.error_code,
            "error_message": e.error_message,
        })
        raise
    except AirflowTaskTimeout as e:
        # execution_timeout exceeded -- retryable, but record a specific reason.
        logger.error(f"Cleanup timed out (execution_timeout exceeded): {e}")
        ti.xcom_push(key="error", value={
            "task": "cleanup_gcs_on_failure",
            "error_code": TASK_TIMEOUT_ERROR,
            "error_message": f"Task exceeded execution_timeout: {e}",
        })
        raise
    except Exception as e:
        logger.error(f"Cleanup failed with unexpected error: {e}")
        ti.xcom_push(key="error", value={
            "task": "cleanup_gcs_on_failure",
            "error_code": UNKNOWN_ERROR,
            "error_message": str(e),
        })
        raise ce.GCSCleanupException(f"Unexpected error during GCS cleanup: {e}") from e
    finally:
        # Allow Fluent Bit to collect final log lines before pod exits
        time.sleep(5)
