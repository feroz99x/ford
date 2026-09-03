"""
CAP HPI Historic Backfill DAG — ONE-TIME, REMOVABLE
===================================================

Manually-triggered DAG that backfills ~60 months of historic CAP HPI valuation
data into permanent BigQuery tables. It ships in the same image / deployment /
namespace as the daily ingestion DAG (no .tekton changes needed) and reuses the
existing Airflow Variable, GCS/BQ connections, and K8s executor config.

Removable in one PR by deleting this file plus:
    plugins/cap_historic_backfill_operator.py

Runs ONE product per DAG run. Pass the product id in the trigger configuration
JSON (Trigger DAG w/ config in the UI), e.g.:

    { "product_id": "1324" }

The UI also renders a dropdown (via the `product_id` Param) listing the valid
ids. Running a single product per run keeps load off DataPower (no parallel
pods) — trigger the DAG once per product id.

Flow (single product):

    cap_historic_to_gcs  ──►  gcs_historic_to_bq  ──►  backfill_complete

The Codes products (1198/1200) are valid ids too — they were verified to retain
full history. See cap_historic_backfill_operator.HISTORIC_PRODUCT_IDS.
"""

import time
from datetime import timedelta

from airflow.sdk import dag, Param
from airflow.providers.standard.operators.python import PythonOperator
from kubernetes.client import models as k8s

from include.logging_config import setup_logging, get_logger
from include.resource_specs import (
    k8s_exec_config_resource_requirements_generic_task,
)
from include.callbacks import notify_on_failure
from plugins.cap_historic_backfill_operator import (
    HISTORIC_PRODUCT_IDS,
    cap_historic_to_gcs,
    gcs_historic_to_bq,
)

setup_logging()
logger = get_logger(__name__)

# Templated product id pulled from the trigger config / Param.
PRODUCT_ID_TEMPLATE = "{{ params.product_id }}"

# Backfill-specific pod spec (kept local so this feature stays self-contained and
# removable, and so the shared daily spec is untouched). One run processes ~60
# editions of a single product into the SAME pod's /tmp, so it needs much more
# ephemeral storage than the daily one-file task — hence the generous bump.
k8s_exec_config_backfill_download = {
    "pod_override": k8s.V1Pod(
        spec=k8s.V1PodSpec(
            containers=[
                k8s.V1Container(
                    name="base",
                    resources=k8s.V1ResourceRequirements(
                        requests={"cpu": "1000m", "memory": "2Gi", "ephemeral-storage": "5Gi"},
                        limits={"cpu": "1000m", "memory": "2Gi", "ephemeral-storage": "5Gi"},
                    ),
                )
            ]
        )
    )
}


@dag(
    description="CAP HPI one-time historic backfill — ONE product per run (~60 months → permanent BQ table)",
    schedule=None,
    start_date=None,
    catchup=False,
    tags=["cap_data_ingestion", "backfill", "one_time"],
    params={
        "product_id": Param(
            default=HISTORIC_PRODUCT_IDS[0],
            type="string",
            enum=HISTORIC_PRODUCT_IDS,
            title="CAP Product ID",
            description="Single CAP product id to backfill in this run.",
        ),
    },
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": notify_on_failure,
    },
)
def cap_historic_backfill_dag():
    # Phase 1: list historic editions for the chosen product + download each to GCS.
    historic_to_gcs = PythonOperator(
        task_id="cap_historic_to_gcs",
        python_callable=cap_historic_to_gcs,
        op_kwargs={"product_id": PRODUCT_ID_TEMPLATE},
        executor_config=k8s_exec_config_backfill_download,
    )

    # Phase 2: load all staged editions for the product into its permanent BQ table.
    historic_to_bq = PythonOperator(
        task_id="gcs_historic_to_bq",
        python_callable=gcs_historic_to_bq,
        op_kwargs={"product_id": PRODUCT_ID_TEMPLATE},
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    )

    backfill_complete = PythonOperator(
        task_id="backfill_complete",
        python_callable=lambda: (
            logger.info("Historic backfill complete — permanent table loaded."),
            time.sleep(5),
        ),
        trigger_rule="all_success",
        executor_config=k8s_exec_config_resource_requirements_generic_task,
    )

    historic_to_gcs >> historic_to_bq >> backfill_complete


try:
    cap_historic_backfill_dag = cap_historic_backfill_dag()
except Exception as e:
    # Only catches DAG parse-time errors, not task execution errors.
    logger.error("Error parsing CAP historic backfill DAG: %s", e)
    raise
