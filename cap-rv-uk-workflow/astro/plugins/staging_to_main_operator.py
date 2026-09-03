import time
import json
import yaml
from datetime import datetime
from google.cloud import bigquery, storage
from airflow.sdk import Variable, get_current_context
from airflow.sdk.exceptions import AirflowTaskTimeout
from airflow.providers.google.cloud.hooks.bigquery import BigQueryHook
from include import exceptions as ce
from include.constants import PRODUCT_CONFIG, SCHEMAS_DIR, TASK_TIMEOUT_ERROR, UNKNOWN_ERROR, METADATA_CAPDATE_PATH
from include.logging_config import get_logger
from include.path_utils import safe_join as _safe_join, safe_open as _safe_open

logger = get_logger(__name__)

credentials = json.loads(Variable.get("astro-cap-rv-uk-workflow"))


def _update_current_capdate_gcs(cap_date):
    """Write the successfully loaded cap_date to GCS metadata file."""
    bucket_name = credentials["bucket"]
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(METADATA_CAPDATE_PATH)
    blob.upload_from_string(cap_date, content_type="text/plain")
    logger.info(f"Updated gs://{bucket_name}/{METADATA_CAPDATE_PATH} with cap_date={cap_date}")


def _build_select_clause(code):
    """Build the SELECT clause for a product, keeping empty text values as blanks.

    Empty CSV fields are loaded as NULL in staging. Per downstream requirement,
    text (STRING) columns should be blank ('') instead of NULL, while numeric and
    date columns stay NULL. Uses SELECT * REPLACE so only STRING columns are
    overridden; everything else passes through unchanged. The STRING columns are
    read from the product's YAML schema, so no per-column maintenance is needed.
    """

    yaml_path = _safe_join(SCHEMAS_DIR, f"{code}.yaml")
    with _safe_open(yaml_path) as f:
        fields = yaml.safe_load(f).get("fields", [])
    string_cols = [field["name"] for field in fields if field["type"] == "String"]

    if string_cols:
        replacements = ", ".join(f"IFNULL({col}, '') AS {col}" for col in string_cols)
        return (
            f"SELECT * REPLACE({replacements}), "
            f"@cap_date AS cap_date, @load_date AS load_date"
        )
    return "SELECT *, @cap_date AS cap_date, @load_date AS load_date"


def _get_bq_query():
    """Build the SQL script that loads data from staging to main tables in a single BQ transaction.
    
    Uses query parameters (@cap_date, @load_date) to avoid SQL injection.
    """
    project = credentials["project_id"]
    staging_dataset = credentials["staging_dataset"]
    main_dataset = credentials["main_dataset"]
    statements = ["BEGIN TRANSACTION;"]
    for product_info in PRODUCT_CONFIG.values():
        table = product_info["bq_table"]
        select_clause = _build_select_clause(product_info["code"])
        statements.append(
            f"DELETE FROM `{project}.{main_dataset}.{table}` "
            f"WHERE cap_date = @cap_date;"
        )
        statements.append(
            f"INSERT INTO `{project}.{main_dataset}.{table}` "
            f"{select_clause} "
            f"FROM `{project}.{staging_dataset}.{table}`;"
        )
    statements.append("COMMIT TRANSACTION;")

    query = "\n\n".join(statements)
    return query

def _execute_bq_query(query, cap_date, load_date):
    """Submit and wait for a BigQuery query job with parameterized cap_date and load_date."""
    try:
        hook = BigQueryHook()
        client = hook.get_client(project_id=credentials["project_id"])

        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("cap_date", "DATE", cap_date),
                bigquery.ScalarQueryParameter("load_date", "DATETIME", load_date),
            ]
        )

        job = client.query(query, job_config=job_config)
        job.result()  # Wait for completion
    except Exception as e:
        raise ce.BQLoadJobException(f"Failed to execute BQ load from staging to main: {e}") from e

# main function called by the PythonOperator in the DAG. Orchestrates the BQ load from staging to main tables.
def staging_to_main():
    try:
      context = get_current_context()
      cap_date = context["ti"].xcom_pull(task_ids="validate_new_data", key="cap_date")
      load_date = datetime.now()
      logger.info(f"Starting staging to main load for CAP RV UK workflow with cap_date={cap_date} and load_date={load_date}")

      bq_query = _get_bq_query()
      logger.info("Constructed BQ query for staging to main load, executing now...")

      _execute_bq_query(bq_query, cap_date, load_date)
      logger.info("Completed staging to main load for CAP RV UK workflow")

      # Success side of the run-status flag. This task is the final step and is
      # only reached if the whole pipeline succeeded (trigger_rule=all_success),
      # so setting SUCCESS here is the definitive "run succeeded" signal read by
      # the terminal email task.
      context["ti"].xcom_push(key="run_status", value="SUCCESS")
      # Clear any stale error from a recovered prior attempt.
      context["ti"].xcom_push(key="error", value=None)

      # Update current_capdate.txt in GCS — this becomes the baseline for next
      # month's validate_new_data check.
      _update_current_capdate_gcs(cap_date)
    except ce.BaseCAPException as e:
        logger.error(f"Staging to main failed: [{e.error_code}] {e.error_message}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "error_code": e.error_code,
            "error_message": e.error_message,
        })
        raise
    except AirflowTaskTimeout as e:
        # execution_timeout exceeded — retryable, but record a specific message.
        logger.error(f"Staging to main timed out (execution_timeout exceeded): {e}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "error_code": TASK_TIMEOUT_ERROR,
            "error_message": f"Task exceeded execution_timeout: {e}",
        })
        raise
    except Exception as e:
        logger.error(f"Staging to main failed with unexpected error: {e}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "error_code": UNKNOWN_ERROR,
            "error_message": str(e),
        })
        raise
    finally:
        # Allow Fluent Bit to collect final log lines before pod exits
        time.sleep(5)




    
    
