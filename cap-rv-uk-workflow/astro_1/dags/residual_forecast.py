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
from include.residualforecast.cap_valuation import cap_valuation
from include.residualforecast.combine_segments import combine_segment_reports
from include.residualforecast.forecast_pl import forecast_profit_loss
from include.residualforecast.join_portfolio import join_portfolio
from include.residualforecast.stage_inputs import stage_monthly_inputs
from include.residualforecast.write_report import write_segment_report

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

# Local/dev CAP folder; empty uses GCS CAP ingestion bucket + cap_date.
_CAP_DIR = "{{ params.cap_dir or '' }}"
_LOCAL_OUTPUT = "{{ params.local_output_dir or '' }}"


def _pipeline_kwargs(vehicle_type, segment):
    return {
        "vehicle_type": vehicle_type,
        "segment": segment,
        **READ_KWARGS,
        "cap_dir": _CAP_DIR,
        "local_output_dir": _LOCAL_OUTPUT,
    }


@dag(
    description="Residual forecast — read inputs and join extract+TCM (ALFA+LPS, PV+CV)",
    schedule=CronTriggerTimetable("0 9 1 * *", timezone="Europe/London"),
    start_date=pendulum.datetime(2026, 7, 1, tz="Europe/London"),
    catchup=False,
    dagrun_timeout=timedelta(hours=2),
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
        "cap_dir": Param(
            default="",
            type="string",
            title="CAP local folder (optional)",
            description="Filesystem path to capfiles for Step 3. Empty = read CAP from GCS using cap_date.",
        ),
        "local_output_dir": Param(
            default="",
            type="string",
            title="Local output folder (optional)",
            description="Write Excel reports locally instead of GCS (dev only).",
        ),
        "skip_staging": Param(
            default=False,
            type="boolean",
            title="Skip input staging",
            description="Skip copying upstream ALFA/TCM files when inputs are already staged.",
        ),
    },
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
)
def residual_forecast_dag():
    stage_inputs = PythonOperator(
        task_id="stage_inputs",
        python_callable=stage_monthly_inputs,
        op_kwargs={
            "forecast_month": _MONTH,
            "skip_staging": "{{ params.skip_staging }}",
        },
        execution_timeout=timedelta(minutes=15),
    )

    with TaskGroup("alfa"):
        alfa_pv_join = PythonOperator(
            task_id="pv_join_portfolio",
            python_callable=join_portfolio,
            op_kwargs={"vehicle_type": cfg.PV, "segment": cfg.ALFA, **READ_KWARGS},
            execution_timeout=timedelta(minutes=10),
        )
        alfa_cv_join = PythonOperator(
            task_id="cv_join_portfolio",
            python_callable=join_portfolio,
            op_kwargs={"vehicle_type": cfg.CV, "segment": cfg.ALFA, **READ_KWARGS},
            execution_timeout=timedelta(minutes=10),
        )
        alfa_pv_cap = PythonOperator(
            task_id="pv_cap_valuation",
            python_callable=cap_valuation,
            op_kwargs=_pipeline_kwargs(cfg.PV, cfg.ALFA),
            execution_timeout=timedelta(minutes=15),
        )
        alfa_pv_pl = PythonOperator(
            task_id="pv_forecast_pl",
            python_callable=forecast_profit_loss,
            op_kwargs=_pipeline_kwargs(cfg.PV, cfg.ALFA),
            execution_timeout=timedelta(minutes=20),
        )
        alfa_pv_write = PythonOperator(
            task_id="pv_write_report",
            python_callable=write_segment_report,
            op_kwargs=_pipeline_kwargs(cfg.PV, cfg.ALFA),
            execution_timeout=timedelta(minutes=25),
        )
        alfa_cv_cap = PythonOperator(
            task_id="cv_cap_valuation",
            python_callable=cap_valuation,
            op_kwargs=_pipeline_kwargs(cfg.CV, cfg.ALFA),
            execution_timeout=timedelta(minutes=15),
        )
        alfa_cv_pl = PythonOperator(
            task_id="cv_forecast_pl",
            python_callable=forecast_profit_loss,
            op_kwargs=_pipeline_kwargs(cfg.CV, cfg.ALFA),
            execution_timeout=timedelta(minutes=20),
        )
        alfa_cv_write = PythonOperator(
            task_id="cv_write_report",
            python_callable=write_segment_report,
            op_kwargs=_pipeline_kwargs(cfg.CV, cfg.ALFA),
            execution_timeout=timedelta(minutes=25),
        )
        alfa_pv_join >> alfa_pv_cap >> alfa_pv_pl >> alfa_pv_write
        alfa_cv_join >> alfa_cv_cap >> alfa_cv_pl >> alfa_cv_write

    with TaskGroup("lps"):
        lps_pv_join = PythonOperator(
            task_id="pv_join_portfolio",
            python_callable=join_portfolio,
            op_kwargs={"vehicle_type": cfg.PV, "segment": cfg.LPS, **READ_KWARGS},
            execution_timeout=timedelta(minutes=10),
        )
        lps_cv_join = PythonOperator(
            task_id="cv_join_portfolio",
            python_callable=join_portfolio,
            op_kwargs={"vehicle_type": cfg.CV, "segment": cfg.LPS, **READ_KWARGS},
            execution_timeout=timedelta(minutes=10),
        )
        lps_pv_cap = PythonOperator(
            task_id="pv_cap_valuation",
            python_callable=cap_valuation,
            op_kwargs=_pipeline_kwargs(cfg.PV, cfg.LPS),
            execution_timeout=timedelta(minutes=15),
        )
        lps_pv_pl = PythonOperator(
            task_id="pv_forecast_pl",
            python_callable=forecast_profit_loss,
            op_kwargs=_pipeline_kwargs(cfg.PV, cfg.LPS),
            execution_timeout=timedelta(minutes=20),
        )
        lps_pv_write = PythonOperator(
            task_id="pv_write_report",
            python_callable=write_segment_report,
            op_kwargs=_pipeline_kwargs(cfg.PV, cfg.LPS),
            execution_timeout=timedelta(minutes=25),
        )
        lps_cv_cap = PythonOperator(
            task_id="cv_cap_valuation",
            python_callable=cap_valuation,
            op_kwargs=_pipeline_kwargs(cfg.CV, cfg.LPS),
            execution_timeout=timedelta(minutes=15),
        )
        lps_cv_pl = PythonOperator(
            task_id="cv_forecast_pl",
            python_callable=forecast_profit_loss,
            op_kwargs=_pipeline_kwargs(cfg.CV, cfg.LPS),
            execution_timeout=timedelta(minutes=20),
        )
        lps_cv_write = PythonOperator(
            task_id="cv_write_report",
            python_callable=write_segment_report,
            op_kwargs=_pipeline_kwargs(cfg.CV, cfg.LPS),
            execution_timeout=timedelta(minutes=25),
        )
        lps_pv_join >> lps_pv_cap >> lps_pv_pl >> lps_pv_write
        lps_cv_join >> lps_cv_cap >> lps_cv_pl >> lps_cv_write

    pv_combine = PythonOperator(
        task_id="pv_combine_segments",
        python_callable=combine_segment_reports,
        op_kwargs={
            "vehicle_type": cfg.PV,
            **READ_KWARGS,
            "local_output_dir": _LOCAL_OUTPUT,
        },
        execution_timeout=timedelta(minutes=15),
    )
    cv_combine = PythonOperator(
        task_id="cv_combine_segments",
        python_callable=combine_segment_reports,
        op_kwargs={
            "vehicle_type": cfg.CV,
            **READ_KWARGS,
            "local_output_dir": _LOCAL_OUTPUT,
        },
        execution_timeout=timedelta(minutes=15),
    )
    [alfa_pv_write, lps_pv_write] >> pv_combine
    [alfa_cv_write, lps_cv_write] >> cv_combine

    stage_inputs >> [
        alfa_pv_join,
        alfa_cv_join,
        lps_pv_join,
        lps_cv_join,
    ]


residual_forecast_dag = residual_forecast_dag()
