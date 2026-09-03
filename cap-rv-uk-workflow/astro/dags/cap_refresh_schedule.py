"""CAP Publish Schedule Refresh DAG.

Calls the CAP API (List_MonthlyDownloadDate) to fetch the next ~16 months of
publish dates and stores them in the Airflow Variable 'cap_publish_schedule'.
The main cap_data_ingestion DAG reads this Variable at parse time to construct
its EventsTimetable schedule.

Runs every 6 months (Jan 1 & Jul 1) and can be triggered manually at any time.
"""
import pendulum
from datetime import timedelta
from airflow.sdk import dag
from airflow.timetables.trigger import CronTriggerTimetable
from airflow.providers.standard.operators.python import PythonOperator
from plugins.refresh_schedule_operator import refresh_publish_schedule, send_refresh_email
from include.logging_config import setup_logging, get_logger
from include.resource_specs import k8s_exec_config_resource_requirements_generic_task

setup_logging()
logger = get_logger(__name__)


@dag(
    description="Refresh CAP publish schedule from API",
    schedule=CronTriggerTimetable("0 13 1 10 *", timezone="Europe/London"),
    catchup=False,
    start_date=pendulum.datetime(2026, 7, 1, tz="Europe/London"),
    dagrun_timeout=timedelta(minutes=15),
    tags=["cap_schedule"],
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=2),
    },
)
def cap_refresh_schedule_dag():
    refresh_task = PythonOperator(
        task_id="refresh_publish_schedule",
        python_callable=refresh_publish_schedule,
        execution_timeout=timedelta(minutes=3),
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    )

    email_task = PythonOperator(
        task_id="send_refresh_email",
        python_callable=send_refresh_email,
        trigger_rule="all_done",
        execution_timeout=timedelta(minutes=2),
        retries=0,
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    )

    refresh_task >> email_task


try:
    cap_refresh_schedule_dag = cap_refresh_schedule_dag()
except Exception as e:
    logger.error("Error parsing DAG: %s", e)
    raise
