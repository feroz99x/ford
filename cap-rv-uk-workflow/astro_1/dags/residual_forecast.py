"""ALFA residual forecast — step 1: read and standardise inputs (PV + CV)."""

import pendulum
from datetime import timedelta

from airflow.sdk import dag, Param
from airflow.providers.standard.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup

from include.residualforecast import input_config as cfg
from include.residualforecast.read_inputs import read_inputs

# All GCS paths — change here only, not in include/residualforecast.
_BUCKET = "prj-ml-cap-rv-uk-d-dev-ml-cap-rv-uk"
_GCP_PROJECT = "ml-cap-rv-uk-i-d-400"

# Excel inputs (extract, TCM, Forecast Parameters, etc.)
_INPUT_PREFIX = "residual-forecast/inputs/2026-07-01"

# CAP CSVs from cap_data_ingestion: gs://{_BUCKET}/{cap_date}/{product_id}/
_CAP_DATE = "2026-06-01"

# Analysed Accounts output (step 5 — not written yet)
_OUTPUT_PREFIX = "residual-forecast/outputs/2026-07-01"

INPUT_BUCKET = "{{ params.input_bucket }}"
INPUT_PREFIX = "{{ params.input_prefix }}"
GCP_PROJECT = "{{ params.gcp_project }}"
CAP_DATE = "{{ params.cap_date }}"
OUTPUT_BUCKET = "{{ params.output_bucket }}"
OUTPUT_PREFIX = "{{ params.output_prefix }}"


@dag(
    description="ALFA residual forecast — read inputs from GCS (PV + CV)",
    schedule=None,
    start_date=pendulum.datetime(2026, 7, 1, tz="Europe/London"),
    catchup=False,
    dagrun_timeout=timedelta(minutes=30),
    tags=["residual_forecast", "astro_1"],
    params={
        "input_bucket": Param(
            default=_BUCKET,
            type="string",
            title="GCS bucket",
        ),
        "input_prefix": Param(
            default=_INPUT_PREFIX,
            type="string",
            title="Excel input prefix",
            description="Folder with Alfa Extract, TCM, Forecast Parameters, etc.",
        ),
        "cap_date": Param(
            default=_CAP_DATE,
            type="string",
            title="CAP publish date",
            description="CAP files live at gs://<bucket>/<cap_date>/<product_id>/",
        ),
        "gcp_project": Param(
            default=_GCP_PROJECT,
            type="string",
            title="GCP project",
        ),
        "output_bucket": Param(
            default=_BUCKET,
            type="string",
            title="GCS output bucket",
        ),
        "output_prefix": Param(
            default=_OUTPUT_PREFIX,
            type="string",
            title="GCS output prefix",
        ),
    },
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=2),
    },
)
def residual_forecast_dag():
    read_kwargs = {
        "input_bucket": INPUT_BUCKET,
        "input_prefix": INPUT_PREFIX,
        "gcp_project": GCP_PROJECT,
        "cap_date": CAP_DATE,
        "output_bucket": OUTPUT_BUCKET,
        "output_prefix": OUTPUT_PREFIX,
    }

    with TaskGroup("pv") as pv_group:
        PythonOperator(
            task_id="read_inputs",
            python_callable=read_inputs,
            op_kwargs={"vehicle_type": cfg.PV, **read_kwargs},
            execution_timeout=timedelta(minutes=10),
        )

    with TaskGroup("cv") as cv_group:
        PythonOperator(
            task_id="read_inputs",
            python_callable=read_inputs,
            op_kwargs={"vehicle_type": cfg.CV, **read_kwargs},
            execution_timeout=timedelta(minutes=10),
        )

    _ = (pv_group, cv_group)


residual_forecast_dag = residual_forecast_dag()
