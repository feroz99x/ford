"""Residual Forecast DAG (Alteryx → Airflow migration).

Scope of THIS commit: **Step 1 only — read & validate all required input files
from GCS** for the ALFA segment, both vehicle types (PV and CV). Downstream
transform/join/forecast/output steps will be added incrementally after Step 1
is confirmed working.

Design (see docs/residual-forecast/alteryx-to-airflow-migration-research.md §9 & §10):
  * ONE DAG covering both vehicle types.
  * Per-vehicle-type ``TaskGroup``s so PV and CV stay failure-independent — a CV
    input gap must not block the PV branch.
  * Step 1 currently runs once per vehicle type (``read_inputs`` in each group).
    Later steps (transform → combine ALFA+LPS → forecast → write outputs) will
    hang off each group's ``read_inputs`` task.

Input location (dev): gs://prj-ml-cap-rv-uk-d-dev-ml-cap-rv-uk/<run-date>/...
Overridable via the ``residual_forecast_config`` Airflow Variable
(JSON: {"bucket": "...", "project_id": "..."}).
"""
import pendulum
from datetime import timedelta

from airflow.sdk import dag, Param
from airflow.providers.standard.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup

from include.logging_config import setup_logging, get_logger
from include.resource_specs import k8s_exec_config_resource_requirements_generic_task
from include.residual_forecast import input_config as cfg
from plugins.residual_forecast.read_inputs_operator import read_residual_forecast_inputs

setup_logging()
logger = get_logger(__name__)

# The run-date folder (object prefix) that holds this run's input files. Defaults
# to the documented sample folder; override per-run via "Trigger DAG w/ config".
RUN_DATE_PREFIX_TEMPLATE = "{{ params.run_date_prefix }}"


@dag(
    description="Residual Forecast — Step 1: read input files from GCS (ALFA PV + CV)",
    schedule=None,  # manual while under construction
    start_date=pendulum.datetime(2026, 7, 1, tz="Europe/London"),
    catchup=False,
    dagrun_timeout=timedelta(minutes=30),
    tags=["residual_forecast", "alteryx_migration"],
    params={
        "run_date_prefix": Param(
            default=cfg.DEFAULT_RUN_DATE_PREFIX,
            type="string",
            title="Run-date folder (GCS prefix)",
            description="Object-name prefix in the input bucket holding this run's files, e.g. 2026-07-01.",
        ),
    },
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=2),
    },
)
def residual_forecast_dag():
    # ── PV branch ─────────────────────────────────────────────────────────────
    with TaskGroup("pv") as pv_group:
        PythonOperator(
            task_id="read_inputs",
            python_callable=read_residual_forecast_inputs,
            op_kwargs={
                "vehicle_types": [cfg.PV],
                "run_date_prefix": RUN_DATE_PREFIX_TEMPLATE,
            },
            execution_timeout=timedelta(minutes=10),
            executor_config=k8s_exec_config_resource_requirements_generic_task,
        )
        # Later: transform_pv >> combine_pv >> forecast_pv >> write_outputs_pv

    # ── CV branch ─────────────────────────────────────────────────────────────
    with TaskGroup("cv") as cv_group:
        PythonOperator(
            task_id="read_inputs",
            python_callable=read_residual_forecast_inputs,
            op_kwargs={
                "vehicle_types": [cfg.CV],
                "run_date_prefix": RUN_DATE_PREFIX_TEMPLATE,
            },
            execution_timeout=timedelta(minutes=10),
            executor_config=k8s_exec_config_resource_requirements_generic_task,
        )
        # Later: transform_cv >> combine_cv >> forecast_cv >> write_outputs_cv

    # PV and CV run independently — intentionally no dependency edge between them.
    _ = (pv_group, cv_group)


try:
    residual_forecast_dag = residual_forecast_dag()
except Exception as e:
    # Only catches DAG parse-time errors, not task execution errors.
    logger.error("Error parsing Residual Forecast DAG: %s", e)
    raise
