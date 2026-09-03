"""Phase 1 orchestration tests for plugins.gcs_to_bq_staging_operator.

Covers the ``gcs_to_bq_staging`` entrypoint, the ``_load_yaml_schema`` loader,
and the ``_execute_bq_load`` BigQuery call — all with boundaries mocked.
"""
from unittest.mock import MagicMock, patch

import pytest

from include import constants as const
from include import exceptions as ce
from plugins import gcs_to_bq_staging_operator as g


def _ctx(cap_date="2026-06-01"):
    ti = MagicMock()
    ti.xcom_pull.return_value = cap_date
    return {"ti": ti}, ti


def _orchestration_patches(ctx):
    return patch.multiple(
        g,
        get_current_context=MagicMock(return_value=ctx),
        _load_yaml_schema=MagicMock(return_value=[{"name": "A", "type": "STRING", "mode": "NULLABLE"}]),
        _get_source_object=MagicMock(return_value="2026-06-01/1324/CPRVAL.Jun.csv"),
        _execute_bq_load=MagicMock(),
    )


# ─── gcs_to_bq_staging ────────────────────────────────────────────────────────

def test_gcs_to_bq_staging_happy_path_clears_error():
    ctx, ti = _ctx()
    with _orchestration_patches(ctx):
        g.gcs_to_bq_staging("1324")
    ti.xcom_push.assert_any_call(key="error", value=None)


def test_gcs_to_bq_staging_load_error_maps_code_and_reraises():
    ctx, ti = _ctx()
    with _orchestration_patches(ctx):
        with patch.object(g, "_execute_bq_load", side_effect=ce.BQLoadJobException("load boom")):
            with pytest.raises(ce.BQLoadJobException):
                g.gcs_to_bq_staging("1324")
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.BQ_LOAD_JOB_ERROR


def test_gcs_to_bq_staging_timeout_maps_to_timeout_code():
    ctx, ti = _ctx()
    with _orchestration_patches(ctx):
        with patch.object(g, "_execute_bq_load", side_effect=g.AirflowTaskTimeout("slow")):
            with pytest.raises(g.AirflowTaskTimeout):
                g.gcs_to_bq_staging("1324")
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.TASK_TIMEOUT_ERROR


def test_gcs_to_bq_staging_unexpected_error_maps_to_unknown_code():
    ctx, ti = _ctx()
    with _orchestration_patches(ctx):
        with patch.object(g, "_load_yaml_schema", side_effect=ValueError("boom")):
            with pytest.raises(ValueError):
                g.gcs_to_bq_staging("1324")
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.UNKNOWN_ERROR


# ─── _load_yaml_schema ────────────────────────────────────────────────────────

def test_load_yaml_schema_reads_real_baseline():
    # CPRVAL.yaml is committed under include/schemas — real read.
    fields = g._load_yaml_schema({"code": "CPRVAL"})
    assert isinstance(fields, list) and fields
    assert {"name", "type", "mode"} <= set(fields[0])


def test_load_yaml_schema_missing_file_raises():
    with pytest.raises(ce.BQJobParamsException):
        g._load_yaml_schema({"code": "DOES_NOT_EXIST"})


# ─── _execute_bq_load ─────────────────────────────────────────────────────────

def test_execute_bq_load_submits_and_waits():
    client = MagicMock()
    load_job = client.load_table_from_uri.return_value
    with patch.object(g, "BigQueryHook") as Hook, patch.object(g, "bigquery", MagicMock()):
        Hook.return_value.get_client.return_value = client
        g._execute_bq_load("1324", "gs://b/x.csv", "p.d.t", [{"name": "A", "type": "STRING", "mode": "NULLABLE"}])
    client.load_table_from_uri.assert_called_once()
    load_job.result.assert_called_once()


def test_execute_bq_load_wraps_failure():
    client = MagicMock()
    client.load_table_from_uri.side_effect = Exception("bq down")
    with patch.object(g, "BigQueryHook") as Hook, patch.object(g, "bigquery", MagicMock()):
        Hook.return_value.get_client.return_value = client
        with pytest.raises(ce.BQLoadJobException):
            g._execute_bq_load("1324", "gs://b/x.csv", "p.d.t", [])
