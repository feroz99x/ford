"""Residual forecast — monthly run for ALFA/LPS × PV/CV.

Runs on the 1st of each month at 09:00 UK time.
Month and CAP date are taken from the DAG run date (no manual params).
"""

import pendulum
from datetime import timedelta

from airflow.sdk import dag
from airflow.providers.standard.operators.python import PythonOperator
from airflow.timetables.trigger import CronTriggerTimetable

from include.residualforecast import config as cfg
from include.residualforecast.pipeline import copy_inputs, run_segment_forecast

_MONTH = "{{ data_interval_end.format('YYYY-MM') }}"
_CAP_DATE = "{{ data_interval_end.format('YYYY-MM') }}-01"

_TASK_KWARGS = {"forecast_month": _MONTH, "cap_date": _CAP_DATE}


@dag(
    description="Residual forecast — ALFA/LPS × PV/CV",
    schedule=CronTriggerTimetable("0 9 1 * *", timezone="Europe/London"),
    start_date=pendulum.datetime(2026, 7, 1, tz="Europe/London"),
    catchup=False,
    dagrun_timeout=timedelta(hours=2),
    tags=["residual_forecast", "astro_1"],
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
)
def residual_forecast_dag():
    copy = PythonOperator(
        task_id="copy_inputs",
        python_callable=copy_inputs,
        op_kwargs=_TASK_KWARGS,
        execution_timeout=timedelta(minutes=15),
    )
    alfa_pv = PythonOperator(
        task_id="alfa_pv",
        python_callable=run_segment_forecast,
        op_kwargs={"segment": cfg.ALFA, "vehicle_type": cfg.PV, **_TASK_KWARGS},
        execution_timeout=timedelta(minutes=30),
    )
    alfa_cv = PythonOperator(
        task_id="alfa_cv",
        python_callable=run_segment_forecast,
        op_kwargs={"segment": cfg.ALFA, "vehicle_type": cfg.CV, **_TASK_KWARGS},
        execution_timeout=timedelta(minutes=30),
    )
    lps_pv = PythonOperator(
        task_id="lps_pv",
        python_callable=run_segment_forecast,
        op_kwargs={"segment": cfg.LPS, "vehicle_type": cfg.PV, **_TASK_KWARGS},
        execution_timeout=timedelta(minutes=35),
    )
    lps_cv = PythonOperator(
        task_id="lps_cv",
        python_callable=run_segment_forecast,
        op_kwargs={"segment": cfg.LPS, "vehicle_type": cfg.CV, **_TASK_KWARGS},
        execution_timeout=timedelta(minutes=35),
    )

    copy >> [alfa_pv, alfa_cv]
    alfa_pv >> lps_pv
    alfa_cv >> lps_cv


residual_forecast_dag = residual_forecast_dag()
