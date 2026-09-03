"""Residual Forecast — Step 1: read & validate all required input files.

This is the first task of the Residual Forecast DAG. For the requested vehicle
type(s) it:

  1. resolves the input bucket / project (Airflow Variable override → defaults),
  2. lists the run-date folder in GCS and matches each required file,
  3. reads the configured worksheet(s) of each found file,
  4. builds an XCom-safe manifest (found / missing / unreadable + sheet shapes),
  5. logs a clear human-readable summary, and
  6. fails ONLY when a file that should be there (status=AVAILABLE) is missing or
     unreadable — while surfacing the known ``NEEDS_SOURCING`` gaps as prominent
     warnings so the business can be asked to provide them.

The large extract/TCM DataFrames are deliberately NOT pushed to XCom (they can
be 45k–195k rows). Only the compact manifest is pushed. Downstream transform
steps will re-read (or stage) the data as needed.
"""
import json
import time

from airflow.sdk import Variable, get_current_context
from airflow.sdk.exceptions import AirflowTaskTimeout

from include.logging_config import get_logger
from include.residual_forecast import input_config as cfg
from include.residual_forecast import gcs_reader
from include.residual_forecast.exceptions import (
    BaseResidualForecastException,
    InputFileReadException,
    MissingInputFileException,
)

logger = get_logger(__name__)


def _resolve_gcs_config():
    """Resolve bucket + project from the optional Variable, falling back to defaults.

    The Variable ``residual_forecast_config`` (JSON) may provide "bucket" and/or
    "project_id". Anything absent falls back to the documented dev defaults so
    the DAG parses and runs without requiring the Variable to exist yet.
    """
    bucket = cfg.DEFAULT_GCS_BUCKET
    project_id = cfg.DEFAULT_GCP_PROJECT
    try:
        raw = Variable.get("residual_forecast_config", default=None)
    except Exception as e:  # noqa: BLE001 — Variable backend may be unavailable
        logger.warning("Could not read 'residual_forecast_config' Variable (%s); using defaults.", e)
        raw = None
    if raw:
        try:
            data = json.loads(raw) if isinstance(raw, str) else dict(raw)
            bucket = data.get("bucket", bucket)
            project_id = data.get("project_id", project_id)
        except (ValueError, TypeError) as e:
            logger.warning("Invalid 'residual_forecast_config' JSON (%s); using defaults.", e)
    return bucket, project_id


def _log_summary(vehicle_types, bucket, prefix, manifest, buckets):
    """Emit a readable multi-line summary of the read result."""
    logger.info("=" * 78)
    logger.info("Residual Forecast — Step 1 input read summary")
    logger.info("  vehicle types : %s", ", ".join(vehicle_types))
    logger.info("  source        : gs://%s/%s", bucket, prefix.rstrip("/") + "/")
    logger.info("  required files: %d", len(manifest))
    logger.info("  read OK       : %d  %s", len(buckets["ok"]), buckets["ok"])
    if buckets["missing_sourcing"]:
        logger.warning(
            "  NEEDS SOURCING (expected-missing, please provide): %s",
            buckets["missing_sourcing"],
        )
    if buckets["missing_expected"]:
        logger.error("  MISSING (unexpected!): %s", buckets["missing_expected"])
    if buckets["unreadable"]:
        logger.error("  UNREADABLE (found but parse failed): %s", buckets["unreadable"])
    for key in buckets["ok"]:
        for sheet, meta in manifest[key]["sheets"].items():
            logger.info(
                "    %-22s sheet=%-14s rows=%-7d cols=%d",
                key, sheet, meta["rows"], meta["cols"],
            )
    logger.info("=" * 78)


def read_residual_forecast_inputs(vehicle_types=None, run_date_prefix=None):
    """Step-1 task callable: read & validate all required input files from GCS.

    Args:
        vehicle_types: list of vehicle types to validate (default: both PV & CV).
        run_date_prefix: GCS date-folder prefix (default: config default). In the
            DAG this is normally the run/logical date passed via op_kwargs.

    Pushes XCom:
        key="input_manifest"  -> the full per-file manifest (XCom-safe metadata)
        key="input_summary"   -> the classified buckets (ok / missing / unreadable)

    Raises:
        MissingInputFileException: an AVAILABLE file is absent (real gap).
        InputFileReadException: a found file could not be parsed.
    """
    context = get_current_context()
    ti = context["ti"]

    vehicle_types = list(vehicle_types) if vehicle_types else list(cfg.VEHICLE_TYPES)
    run_date_prefix = run_date_prefix or cfg.DEFAULT_RUN_DATE_PREFIX

    try:
        bucket, project_id = _resolve_gcs_config()
        logger.info(
            "Reading Residual Forecast inputs for %s from gs://%s/%s (project=%s)",
            vehicle_types, bucket, run_date_prefix, project_id,
        )

        _dataframes, manifest = gcs_reader.read_inputs(
            vehicle_types=vehicle_types,
            bucket=bucket,
            run_date_prefix=run_date_prefix,
            project_id=project_id,
        )
        buckets = gcs_reader.classify_manifest(manifest)
        _log_summary(vehicle_types, bucket, run_date_prefix, manifest, buckets)

        # Push compact results only (never the DataFrames themselves).
        ti.xcom_push(key="input_manifest", value=manifest)
        ti.xcom_push(key="input_summary", value=buckets)
        ti.xcom_push(key="error", value=None)

        # Gate: unexpected missing / unreadable files fail the task.
        if buckets["unreadable"]:
            raise InputFileReadException(
                "Input file(s) found but unreadable: "
                + ", ".join(f"{k} ({manifest[k]['error']})" for k in buckets["unreadable"])
            )
        if buckets["missing_expected"]:
            details = ", ".join(
                f"{k} (pattern '{manifest[k]['filename_glob']}')"
                for k in buckets["missing_expected"]
            )
            raise MissingInputFileException(
                f"Expected input file(s) not found in gs://{bucket}/{run_date_prefix}: {details}"
            )

        # Known gaps: warn loudly but do not fail Step 1 (so the rest can proceed
        # where possible and the business can be asked to supply them).
        if buckets["missing_sourcing"]:
            logger.warning(
                "%d input file(s) still NEED SOURCING (not yet provided): %s. "
                "Ask the business to upload these to gs://%s/%s.",
                len(buckets["missing_sourcing"]), buckets["missing_sourcing"],
                bucket, run_date_prefix,
            )

        logger.info(
            "Step 1 complete: %d/%d required files read OK.",
            len(buckets["ok"]), len(manifest),
        )
        return {"summary": buckets, "manifest_keys": list(manifest.keys())}

    except BaseResidualForecastException as e:
        logger.error("Step 1 failed: [%s] %s", e.error_code, e.error_message)
        ti.xcom_push(key="error", value={
            "error_code": e.error_code,
            "error_message": e.error_message,
        })
        raise
    except AirflowTaskTimeout as e:
        logger.error("Step 1 timed out: %s", e)
        ti.xcom_push(key="error", value={
            "error_code": "RF-9500",
            "error_message": f"read_residual_forecast_inputs timed out: {e}",
        })
        raise
    except Exception as e:  # noqa: BLE001
        logger.error("Step 1 failed with unexpected error: %s", e)
        ti.xcom_push(key="error", value={
            "error_code": "RF-9999",
            "error_message": str(e),
        })
        raise
    finally:
        # Allow Fluent Bit to collect final log lines before the pod exits
        # (same convention as the CAP-ingestion operators).
        time.sleep(5)
