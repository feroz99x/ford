"""Phase 1 tests for plugins.cleanup_gcs_operator.

Covers the ``cleanup_gcs_on_failure`` entrypoint (its no-new-data guard, success
guard, failure/cleanup path, and missing-cap_date error) and the
``delete_run_gcs_files`` helper.
"""
from unittest.mock import MagicMock, patch

import pytest

from include import constants as const
from include import exceptions as ce
from plugins import cleanup_gcs_operator as cl


def _ctx_with_pulls(pulls):
    """Build a context whose ti.xcom_pull answers from a {(task_ids, key): value} map."""
    ti = MagicMock()

    def _pull(task_ids=None, key=None, **kwargs):
        return pulls.get((task_ids, key))

    ti.xcom_pull.side_effect = _pull
    return {"ti": ti}, ti


# ─── cleanup_gcs_on_failure ───────────────────────────────────────────────────

def test_cleanup_skips_when_no_new_data():
    ctx, ti = _ctx_with_pulls({("validate_new_data", "validate_result"): const.VALIDATE_NO_NEW_DATA})
    with patch.object(cl, "get_current_context", return_value=ctx), \
         patch.object(cl, "delete_run_gcs_files") as delete:
        cl.cleanup_gcs_on_failure()
    delete.assert_not_called()


def test_cleanup_skips_when_run_succeeded():
    ctx, ti = _ctx_with_pulls({("staging_to_main", "run_status"): "SUCCESS"})
    with patch.object(cl, "get_current_context", return_value=ctx), \
         patch.object(cl, "delete_run_gcs_files") as delete:
        cl.cleanup_gcs_on_failure()
    delete.assert_not_called()


def test_cleanup_deletes_files_on_failure():
    ctx, ti = _ctx_with_pulls({
        ("cap_to_gcs", "error"): [{"product_id": "1324", "error_code": "7000", "error_message": "x"}],
        ("validate_new_data", "cap_date"): "2026-06-01",
    })
    with patch.object(cl, "get_current_context", return_value=ctx), \
         patch.object(cl, "delete_run_gcs_files", return_value=3) as delete:
        cl.cleanup_gcs_on_failure()
    ti.xcom_push.assert_any_call(key="run_status", value="FAILED")
    delete.assert_called_once_with("2026-06-01")
    ti.xcom_push.assert_any_call(key="error", value=None)


def test_cleanup_raises_when_cap_date_missing():
    ctx, ti = _ctx_with_pulls({
        ("cap_to_gcs", "error"): [],
        ("validate_new_data", "cap_date"): None,
    })
    with patch.object(cl, "get_current_context", return_value=ctx), \
         patch.object(cl, "delete_run_gcs_files"):
        with pytest.raises(ce.GCSCleanupNoCapDateException):
            cl.cleanup_gcs_on_failure()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.GCS_CLEANUP_NO_CAP_DATE_ERROR


def test_cleanup_reports_when_no_files_deleted():
    ctx, ti = _ctx_with_pulls({
        ("cap_to_gcs", "error"): [],
        ("validate_new_data", "cap_date"): "2026-06-01",
    })
    with patch.object(cl, "get_current_context", return_value=ctx), \
         patch.object(cl, "delete_run_gcs_files", return_value=0):
        cl.cleanup_gcs_on_failure()
    ti.xcom_push.assert_any_call(key="error", value=None)


def test_cleanup_timeout_maps_to_timeout_code():
    ctx, ti = _ctx_with_pulls({
        ("cap_to_gcs", "error"): [],
        ("validate_new_data", "cap_date"): "2026-06-01",
    })
    with patch.object(cl, "get_current_context", return_value=ctx), \
         patch.object(cl, "delete_run_gcs_files", side_effect=cl.AirflowTaskTimeout("slow")):
        with pytest.raises(cl.AirflowTaskTimeout):
            cl.cleanup_gcs_on_failure()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.TASK_TIMEOUT_ERROR


def test_cleanup_unexpected_error_wrapped_as_cleanup_exception():
    ctx, ti = _ctx_with_pulls({
        ("cap_to_gcs", "error"): [],
        ("validate_new_data", "cap_date"): "2026-06-01",
    })
    with patch.object(cl, "get_current_context", return_value=ctx), \
         patch.object(cl, "delete_run_gcs_files", side_effect=ValueError("boom")):
        with pytest.raises(ce.GCSCleanupException):
            cl.cleanup_gcs_on_failure()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.UNKNOWN_ERROR


# ─── delete_run_gcs_files ─────────────────────────────────────────────────────

def test_delete_run_gcs_files_counts_deletes_across_products():
    client = MagicMock()
    # One blob returned per product prefix -> one delete per product.
    client.bucket.return_value.list_blobs.return_value = [MagicMock()]
    with patch.object(cl.storage, "Client", return_value=client):
        deleted = cl.delete_run_gcs_files("2026-06-01")
    assert deleted == len(const.PRODUCT_CODE_MAP)
