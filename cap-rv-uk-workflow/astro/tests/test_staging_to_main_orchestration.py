"""Phase 1 orchestration tests for plugins.staging_to_main_operator.

Covers the ``staging_to_main`` entrypoint plus the ``_update_current_capdate_gcs``
and ``_execute_bq_query`` I/O helpers, with all boundaries mocked.
"""
from unittest.mock import MagicMock, patch

import pytest

from include import constants as const
from include import exceptions as ce
from plugins import staging_to_main_operator as sm


def _ctx(cap_date="2026-06-01"):
    ti = MagicMock()
    ti.xcom_pull.return_value = cap_date
    return {"ti": ti}, ti


def _orchestration_patches(ctx):
    return patch.multiple(
        sm,
        get_current_context=MagicMock(return_value=ctx),
        _get_bq_query=MagicMock(return_value="BEGIN TRANSACTION; ... COMMIT TRANSACTION;"),
        _execute_bq_query=MagicMock(),
        _update_current_capdate_gcs=MagicMock(),
    )


# ─── staging_to_main ──────────────────────────────────────────────────────────

def test_staging_to_main_happy_path_flags_success_and_updates_capdate():
    ctx, ti = _ctx()
    update = MagicMock()
    with patch.multiple(
        sm,
        get_current_context=MagicMock(return_value=ctx),
        _get_bq_query=MagicMock(return_value="BEGIN TRANSACTION; ... COMMIT TRANSACTION;"),
        _execute_bq_query=MagicMock(),
        _update_current_capdate_gcs=update,
    ):
        sm.staging_to_main()
    ti.xcom_push.assert_any_call(key="run_status", value="SUCCESS")
    ti.xcom_push.assert_any_call(key="error", value=None)
    update.assert_called_once_with("2026-06-01")


def test_staging_to_main_cap_exception_maps_code_and_reraises():
    ctx, ti = _ctx()
    with _orchestration_patches(ctx):
        with patch.object(sm, "_execute_bq_query", side_effect=ce.BQLoadJobException("boom")):
            with pytest.raises(ce.BQLoadJobException):
                sm.staging_to_main()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.BQ_LOAD_JOB_ERROR


def test_staging_to_main_timeout_maps_to_timeout_code():
    ctx, ti = _ctx()
    with _orchestration_patches(ctx):
        with patch.object(sm, "_execute_bq_query", side_effect=sm.AirflowTaskTimeout("slow")):
            with pytest.raises(sm.AirflowTaskTimeout):
                sm.staging_to_main()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.TASK_TIMEOUT_ERROR


def test_staging_to_main_unexpected_error_maps_to_unknown_code():
    ctx, ti = _ctx()
    with _orchestration_patches(ctx):
        with patch.object(sm, "_get_bq_query", side_effect=ValueError("boom")):
            with pytest.raises(ValueError):
                sm.staging_to_main()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.UNKNOWN_ERROR


# ─── _update_current_capdate_gcs ──────────────────────────────────────────────

def test_update_current_capdate_gcs_writes_capdate():
    client = MagicMock()
    with patch.object(sm.storage, "Client", return_value=client):
        sm._update_current_capdate_gcs("2026-06-01")
    blob = client.bucket.return_value.blob.return_value
    blob.upload_from_string.assert_called_once()
    assert blob.upload_from_string.call_args.args[0] == "2026-06-01"


# ─── _execute_bq_query ────────────────────────────────────────────────────────

def test_execute_bq_query_runs_and_waits():
    client = MagicMock()
    job = client.query.return_value
    with patch.object(sm, "BigQueryHook") as Hook, patch.object(sm, "bigquery", MagicMock()):
        Hook.return_value.get_client.return_value = client
        sm._execute_bq_query("SELECT 1", "2026-06-01", "2026-06-01T00:00:00")
    client.query.assert_called_once()
    job.result.assert_called_once()


def test_execute_bq_query_wraps_failure():
    client = MagicMock()
    client.query.side_effect = Exception("bq down")
    with patch.object(sm, "BigQueryHook") as Hook, patch.object(sm, "bigquery", MagicMock()):
        Hook.return_value.get_client.return_value = client
        with pytest.raises(ce.BQLoadJobException):
            sm._execute_bq_query("SELECT 1", "2026-06-01", "2026-06-01T00:00:00")
