import time
import json
import yaml
from datetime import datetime
from google.cloud import bigquery
from airflow.sdk import Variable, get_current_context
from airflow.sdk.exceptions import AirflowTaskTimeout
from airflow.providers.google.cloud.hooks.bigquery import BigQueryHook
from include import exceptions as ce
from include.constants import SCHEMAS_DIR, TYPE_MAPPING, PRODUCT_CONFIG, TASK_TIMEOUT_ERROR, UNKNOWN_ERROR
from include.logging_config import get_logger
from include.path_utils import safe_join as _safe_join, safe_open as _safe_open

logger = get_logger(__name__)

credentials = json.loads(Variable.get("astro-cap-rv-uk-workflow"))


def _build_bq_schema_fields(yaml_fields):
    """Convert type and add mode to build the schema list used by the gcs-to-bq operator.
    
    Input:  [{"name": "CapCode", "type": "String"}, ...]
    Output: [{"name": "CapCode", "type": "STRING", "mode": "NULLABLE"}, ...]
    """
    bq_fields = []
    try:
        for field in yaml_fields:
                bq_type = TYPE_MAPPING.get(field["type"])
                bq_fields.append({"name": field["name"], "type": bq_type, "mode": "NULLABLE"})
    except Exception as e:
        raise ce.BQJobParamsException(f"Failed to build BQ schema fields: {e}") from e
    return bq_fields


def _get_source_object(product_id, cap_date, code):
    """Build the GCS object path for the data CSV (without gs://bucket/).
    
    Pattern: {cap_date}/{product_id}/{CODE}.{Mon}.csv
    e.g.     2026-06-01/1324/CPRVAL.Jun.csv
    """
    try:
        month = datetime.strptime(cap_date, "%Y-%m-%d").strftime("%b")
    except Exception as e:
        raise ce.BQJobParamsException(f"Failed to build BQ load parameters (GCS source path): {e}") from e
    
    return f"{cap_date}/{product_id}/{code}.{month}.csv"

def _load_yaml_schema(product_info):
    """Load YAML baseline and build BQ schema fields for a product."""
    try:
        # Path built + contained via _safe_join and opened via _safe_open
        # (inline CWE-22 guard) — no raw open() sink here.
        yaml_path = _safe_join(SCHEMAS_DIR, f"{product_info['code']}.yaml")
        with _safe_open(yaml_path) as f:
            yaml_fields = yaml.safe_load(f).get("fields", [])
    except (OSError, yaml.YAMLError, AttributeError) as e:
        raise ce.BQJobParamsException(f"Failed to load schema for BQ job from {yaml_path}: {e}") from e
    return _build_bq_schema_fields(yaml_fields)


def _execute_bq_load(product_id, source_uri, destination_table, bq_schema):
    """Submit and wait for a BigQuery load job."""
    try:
        hook = BigQueryHook()
        client = hook.get_client(project_id=credentials["project_id"])

        job_config = bigquery.LoadJobConfig(
            schema=[
                bigquery.SchemaField(f["name"], f["type"], mode=f["mode"])
                for f in bq_schema
            ],
            source_format=bigquery.SourceFormat.CSV,
            field_delimiter=",",
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            skip_leading_rows=0,  # no header row in CAP CSVs
            date_format="YYYY/MM/DD",  # CAP DateTime fields are date-only (e.g. 2026/03/01)
            autodetect=False,
        )

        load_job = client.load_table_from_uri(
            source_uri,
            destination_table,
            job_config=job_config,
        )
        logger.info(f"Product {product_id}: submitted BQ load job {load_job.job_id}")
        load_job.result()  # wait for completion
        logger.info(f"Product {product_id}: BQ load job completed — {load_job.output_rows} rows loaded.")
    except ce.BaseCAPException:
        raise
    except Exception as e:
        raise ce.BQLoadJobException(f"Product {product_id}: failed loading staging table: {e}") from e


def gcs_to_bq_staging(product_id):
    """Load a single product's CSV from GCS into its BigQuery staging table.
    
    Flow:
      1. Resolve product config (code, bq_table)
      2. Pull cap_date from upstream XCom (validate_new_data task)
      3. Load YAML baseline → build BQ schema
      4. Build GCS source URI
      5. Execute BigQuery load job (CSV → staging table, WRITE_TRUNCATE)
    """
    try:
        context = get_current_context()
        cap_date = context["ti"].xcom_pull(task_ids="validate_new_data", key="cap_date")
        product_info = PRODUCT_CONFIG.get(product_id)

        bq_schema = _load_yaml_schema(product_info)
        source_object = _get_source_object(product_id, cap_date, product_info["code"])

        destination_table = f"{credentials['project_id']}.{credentials['staging_dataset']}.{product_info['bq_table']}"
        source_uri = f"gs://{credentials['bucket']}/{source_object}"
        logger.info(f"Product {product_id}: loading {source_uri} -> {destination_table} ({len(bq_schema)} fields)")

        _execute_bq_load(product_id, source_uri, destination_table, bq_schema)

        # Clear any stale error from a recovered prior attempt.
        context["ti"].xcom_push(key="error", value=None)

    except ce.BaseCAPException as e:
        logger.error(f"Product {product_id}: BQ staging failed: [{e.error_code}] {e.error_message}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "product_id": product_id,
            "error_code": e.error_code,
            "error_message": e.error_message,
        })
        raise
    except AirflowTaskTimeout as e:
        # execution_timeout exceeded — retryable, but record a specific message.
        logger.error(f"Product {product_id}: BQ staging timed out (execution_timeout exceeded): {e}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "product_id": product_id,
            "error_code": TASK_TIMEOUT_ERROR,
            "error_message": f"Task exceeded execution_timeout: {e}",
        })
        raise
    except Exception as e:
        logger.error(f"Product {product_id}: BQ staging failed with unexpected error: {e}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "product_id": product_id,
            "error_code": UNKNOWN_ERROR,
            "error_message": str(e),
        })
        raise
    finally:
        # Allow Fluent Bit to collect final log lines before pod exits
        time.sleep(5)
