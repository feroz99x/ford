
import json
import pendulum
from datetime import timedelta
from airflow.sdk import dag, Variable
from airflow.timetables.events import EventsTimetable
from airflow.providers.standard.operators.python import PythonOperator
from include.logging_config import setup_logging, get_logger
from include.resource_specs import (
    k8s_exec_config_resource_requirements_download_upload_extract,
    k8s_exec_config_resource_requirements_generic_task,
)
from plugins.cap_to_gcs_operator import cap_data_ingestion
from plugins.cleanup_gcs_operator import cleanup_gcs_on_failure
from plugins.gcs_to_bq_staging_operator import gcs_to_bq_staging
from plugins.staging_to_main_operator import staging_to_main
from plugins.send_email_operator import send_completion_email
from plugins.validate_new_data_operator import validate_new_data
from include.callbacks import notify_dagrun_failure

setup_logging()
logger = get_logger(__name__)

PRODUCT_IDS = [
    "1198",  # Car Codes & Descriptions - CSV
    "1200",  # LCV Codes & Descriptions - CSV
    "1202",  # Red Book LCV - CSV
    "1204",  # Car New Gold Book - CSV
    "1206",  # LCV New Monitor - CSV
    "1242",  # Car Used Gold Book Platinum+ - CSV
    "1324",  # Black Book - CSV
    "1359",  # LCV Used Monitor - CSV
]

# Read dates from Variable (update dynamically by refresh dag)
_raw = Variable.get("cap_publish_schedule", default="[]")
_dates = [
    pendulum.parse(d).set(hour=13, minute=0, tz="Europe/London") for d in json.loads(_raw) # change time after testing
]


@dag(
    description="CAP Data Ingestion DAG",
    schedule=EventsTimetable(
        event_dates=_dates,
        description="CAP monthly publish dates (from Variable)",
    ),
    catchup=False,
    start_date=pendulum.datetime(2026, 7, 1, tz="Europe/London"),
    dagrun_timeout=timedelta(minutes=40),
    on_failure_callback=notify_dagrun_failure,
    tags=["cap_data_ingestion"],
    default_args={
        # Baseline for transient faults (3 attempts total); tasks override
        # where they need more resilience (see cap_to_gcs / cleanup).
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
        # Per-task failure emails are intentionally disabled. A single terminal
        # `send_email` task sends one consolidated success/failure summary.
    },
)
def cap_data_ingestion_dag():
    # Phase 0: Validate new data is available from CAP API
    # Compares latest API package date against current_capdate.txt in GCS.
    # If no new data → raises AirflowSkipException (skips pipeline, email still fires).
    validate_task = PythonOperator(
        task_id="validate_new_data",
        python_callable=validate_new_data,
        execution_timeout=timedelta(minutes=3),
        retries=0,
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    )

    # Phase 1: Download, validate, and upload each product (mapped x8, parallel)
    # trigger_rule: all_success (default) — only runs if validate succeeds
    ingest_tasks = PythonOperator.partial(
        task_id="cap_to_gcs",
        python_callable=cap_data_ingestion,
        execution_timeout=timedelta(minutes=8),
        # External DataPower/Entra dependency + variable payload size. A longer
        # retry_delay gives a transient network/auth blip time to clear before
        # re-attempting the download.
        retries=2,
        retry_delay=timedelta(minutes=2),
        map_index_template="{{ task.op_kwargs['product_id'] }}",
        executor_config=k8s_exec_config_resource_requirements_download_upload_extract,
    ).expand(op_kwargs=[{"product_id": pid} for pid in PRODUCT_IDS])

    # Phase 2: Load each product from GCS into BQ staging tables (mapped x8)
    # trigger_rule: all_success (default) — only runs if ALL 8 ingest tasks succeed
    staging_tasks = PythonOperator.partial(
        task_id="gcs_to_bq_staging",
        python_callable=gcs_to_bq_staging,
        execution_timeout=timedelta(minutes=4),
        map_index_template="{{ task.op_kwargs['product_id'] }}",
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    ).expand(op_kwargs=[{"product_id": pid} for pid in PRODUCT_IDS])

    # Phase 3: Merge all staging tables into main
    # trigger_rule: all_success (default) — only runs if ALL 8 staging tasks succeed
    staging_to_main_task = PythonOperator(
        task_id="staging_to_main",
        python_callable=staging_to_main,
        execution_timeout=timedelta(minutes=4),
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    )

    # Cleanup: waits for ALL upstreams to finish, then deletes GCS files
    # if any task failed. Success guard inside the operator no-ops on success.
    # trigger_rule: all_done — runs regardless of upstream outcome (waits for all)
    cleanup = PythonOperator(
        task_id="cleanup_gcs_on_failure",
        python_callable=cleanup_gcs_on_failure,
        trigger_rule="all_done",
        execution_timeout=timedelta(minutes=3),
        retries=3,
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    )

    # Terminal: sends one consolidated success/failure email
    # trigger_rule: all_done — always fires after cleanup + staging_to_main settle
    send_email = PythonOperator(
        task_id="send_completion_email",
        python_callable=send_completion_email,
        trigger_rule="all_done",
        execution_timeout=timedelta(minutes=2),
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    )

    # Wire dependencies:
    #   ingest_tasks(x8) ──► staging_tasks(x8) ──► staging_to_main
    #   [ingest_tasks, staging_tasks, staging_to_main] ──► cleanup (all_done)
    #   cleanup ──► send_email (all_done)
    #
    # staging_tasks won't run unless ALL 8 ingest tasks succeed (default all_success).
    # staging_to_main won't run unless ALL 8 staging tasks succeed (all_success).
    # cleanup waits for all 17 upstream slots to settle, then checks run_status
    # XCom: SUCCESS → no-op, else → delete GCS + push FAILED.
    # send_email always fires last and reports the outcome.
    validate_task >> ingest_tasks >> staging_tasks >> staging_to_main_task
    [validate_task, ingest_tasks, staging_tasks, staging_to_main_task] >> cleanup
    cleanup >> send_email


try:
    cap_data_ingestion_dag = cap_data_ingestion_dag()
except Exception as e:
    # Only catches DAG parse-time errors, not task execution errors
    logger.error("Error parsing DAG: %s", e)
    raise