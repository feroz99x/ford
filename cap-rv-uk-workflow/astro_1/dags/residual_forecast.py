"""Residual forecast — read Excel inputs and join extract + TCM (ALFA/LPS × PV/CV).

Date rules (from the DAG run date, e.g. run on 2026-09-02):
  forecast_month → 2026-09   (YYYY-MM of the run)
  cap_date       → 2026-09-01 (1st day of that month, for CAP GCS paths later)

Override either via Trigger DAG params (forecast_month / cap_date).

Schedule: 09:00 Europe/London on the 1st of each month.
"""

import pendulum
from datetime import timedelta

from airflow.sdk import dag, Param
from airflow.providers.standard.operators.python import PythonOperator
from airflow.timetables.trigger import CronTriggerTimetable
from airflow.utils.task_group import TaskGroup

from include.residualforecast import input_config as cfg
from include.residualforecast.join_portfolio import join_portfolio

# Month of the run (override with params.forecast_month for replays).
_MONTH = "{{ params.forecast_month or data_interval_end.format('YYYY-MM') }}"
# CAP folder date = 1st of that month (override with params.cap_date if needed).
_CAP_DATE = (
    "{{ params.cap_date or "
    "(params.forecast_month or data_interval_end.format('YYYY-MM')) ~ '-01' }}"
)

READ_KWARGS = {
    "forecast_month": _MONTH,
    "cap_date": _CAP_DATE,
}


@dag(
    description="Residual forecast — read inputs and join extract+TCM (ALFA+LPS, PV+CV)",
    schedule=CronTriggerTimetable("0 9 1 * *", timezone="Europe/London"),
    start_date=pendulum.datetime(2026, 7, 1, tz="Europe/London"),
    catchup=False,
    dagrun_timeout=timedelta(minutes=30),
    tags=["residual_forecast", "astro_1"],
    params={
        "forecast_month": Param(
            default="",
            type="string",
            title="Forecast month (optional)",
            description="YYYY-MM input folder. Empty = month of the DAG run.",
        ),
        "cap_date": Param(
            default="",
            type="string",
            title="CAP date (optional)",
            description="YYYY-MM-DD CAP publish folder. Empty = 1st of forecast month.",
        ),
    },
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
)
def residual_forecast_dag():
    with TaskGroup("alfa"):
        PythonOperator(
            task_id="pv_join_portfolio",
            python_callable=join_portfolio,
            op_kwargs={"vehicle_type": cfg.PV, "segment": cfg.ALFA, **READ_KWARGS},
            execution_timeout=timedelta(minutes=10),
        )
        PythonOperator(
            task_id="cv_join_portfolio",
            python_callable=join_portfolio,
            op_kwargs={"vehicle_type": cfg.CV, "segment": cfg.ALFA, **READ_KWARGS},
            execution_timeout=timedelta(minutes=10),
        )

    with TaskGroup("lps"):
        PythonOperator(
            task_id="pv_join_portfolio",
            python_callable=join_portfolio,
            op_kwargs={"vehicle_type": cfg.PV, "segment": cfg.LPS, **READ_KWARGS},
            execution_timeout=timedelta(minutes=10),
        )
        PythonOperator(
            task_id="cv_join_portfolio",
            python_callable=join_portfolio,
            op_kwargs={"vehicle_type": cfg.CV, "segment": cfg.LPS, **READ_KWARGS},
            execution_timeout=timedelta(minutes=10),
        )


residual_forecast_dag = residual_forecast_dag()
