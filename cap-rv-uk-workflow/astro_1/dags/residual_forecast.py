"""Residual forecast — monthly run for PV and CV combined outputs.

Runs on the 1st of each month at 09:00 UK time.
Forecast month is the calendar month that just closed (previous month relative
to the run date). CAP date is the 1st of that month.

Step 0 (stage_inputs): copy latest ALFA + LPS extracts from the input bucket root
and TCM workbooks into the output bucket ``inputs/{month}/`` when ``copy_inputs`` is
true; otherwise verify inputs on the output bucket. Forecast reads config + inputs
from the output bucket.
Steps 1–6 run in-memory per segment; only the combined ALL Excel files are written.
CAP files are read from prj-ml-cap-rv-uk-dev-artifacts/{cap_date}/.

Manual trigger: pass DAG conf ``{"forecast_month": "2026-06"}`` (optional
``cap_date`` override). Scheduled runs ignore conf and use the closed month.
"""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import dag
from airflow.timetables.trigger import CronTriggerTimetable

import include.residualforecast.gcp_config as cfg
from include.resource_specs import k8s_exec_config_resource_requirements_forecast_task
from include.residualforecast.gcp_config import (
    cap_date_for_run,
    dag_run_conf,
    forecast_month_for_run,
    resolve_env_config,
)
from include.residualforecast.operators import run_vehicle_forecast
from include.residualforecast.operators.data_prep_operators import stage_monthly_inputs


def _run_params(context):
    conf = dag_run_conf(context)
    month = forecast_month_for_run(context["data_interval_end"], conf)
    cap_date = cap_date_for_run(month, conf)
    return month, cap_date, conf


def _stage_inputs_task(**context):
    month, _, conf = _run_params(context)
    skip_staging = not resolve_env_config().get("copy_inputs", False)
    if conf.get("forecast_month") or conf.get("month"):
        print(f"[stage_inputs] forecast_month override from DAG conf: {month}")
    stage_monthly_inputs(
        forecast_month=month,
        skip_staging=skip_staging,
        preview=True,
    )


def _run_vehicle_forecast_task(vehicle_type, **context):
    month, cap_date, conf = _run_params(context)
    print(
        f"[{vehicle_type}] Starting forecast (forecast_month={month}, cap_date={cap_date})",
        flush=True,
    )
    if conf.get("forecast_month") or conf.get("month"):
        print(f"[{vehicle_type}] forecast_month override from DAG conf: {month}", flush=True)
    if conf.get("cap_date"):
        print(f"[{vehicle_type}] cap_date override from DAG conf: {cap_date}", flush=True)
    run_vehicle_forecast(
        vehicle_type=vehicle_type,
        forecast_month=month,
        cap_date=cap_date,
        preview=True,
    )


@dag(
    description="Residual forecast — stage inputs, then PV/CV combined ALL outputs",
    schedule=CronTriggerTimetable("0 9 1 * *", timezone="Europe/London"),
    start_date=pendulum.datetime(2026, 7, 1, tz="Europe/London"),
    catchup=False,
    dagrun_timeout=timedelta(hours=2),
    tags=["residual_forecast"],
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
)
def residual_forecast_dag():
    stage_inputs = PythonOperator(
        task_id="stage_inputs",
        python_callable=_stage_inputs_task,
        execution_timeout=timedelta(minutes=20),
        do_xcom_push=False,
    )
    pv_forecast = PythonOperator(
        task_id="pv_forecast",
        python_callable=_run_vehicle_forecast_task,
        op_kwargs={"vehicle_type": cfg.PV},
        execution_timeout=timedelta(minutes=45),
        executor_config=k8s_exec_config_resource_requirements_forecast_task,
        do_xcom_push=False,
    )
    cv_forecast = PythonOperator(
        task_id="cv_forecast",
        python_callable=_run_vehicle_forecast_task,
        op_kwargs={"vehicle_type": cfg.CV},
        execution_timeout=timedelta(minutes=45),
        executor_config=k8s_exec_config_resource_requirements_forecast_task,
        do_xcom_push=False,
    )

    stage_inputs >> [pv_forecast, cv_forecast]


residual_forecast_dag = residual_forecast_dag()
