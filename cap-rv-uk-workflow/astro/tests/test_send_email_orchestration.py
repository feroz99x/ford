"""Phase 1 orchestration test for send_email_operator.send_completion_email.

Drives the three outcomes (success / failure / no-new-data) by controlling the
XComs the function reads, and asserts the correct email is dispatched. The
builder helpers themselves are covered separately in test_send_email_operator.
"""
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from include import constants as const
from plugins import send_email_operator as se


def _context(pulls):
    ti = MagicMock()

    def _pull(task_ids=None, key=None, **kwargs):
        return pulls.get((task_ids, key))

    ti.xcom_pull.side_effect = _pull
    dag_run = MagicMock()
    dag_run.run_id = "run-1"
    dag_run.start_date = datetime(2026, 6, 1, tzinfo=timezone.utc)
    dag = MagicMock()
    dag.dag_id = "cap_data_ingestion"
    return {"ti": ti, "dag_run": dag_run, "dag": dag}, ti


def _subject_sent(send_email_mock):
    return send_email_mock.call_args.args[0]


def test_send_completion_email_success_path():
    ctx, ti = _context({
        ("validate_new_data", "cap_date"): "2026-06-01",
        ("staging_to_main", "run_status"): "SUCCESS",
        ("cleanup_gcs_on_failure", "run_status"): None,
        ("cap_to_gcs", "response_size"): [{"product_id": "1324", "bytes": 1000}],
    })
    with patch.object(se, "get_current_context", return_value=ctx), \
         patch.object(se, "send_email") as send:
        se.send_completion_email()
    assert "SUCCESS" in _subject_sent(send)
    ti.xcom_push.assert_any_call(key="email_sent", value=True)


def test_send_completion_email_failure_path():
    ctx, ti = _context({
        ("validate_new_data", "cap_date"): "2026-06-01",
        ("staging_to_main", "run_status"): None,
        ("cleanup_gcs_on_failure", "run_status"): "FAILED",
        ("cap_to_gcs", "error"): [{"task_id": "cap_to_gcs", "product_id": "1324",
                                   "error_code": "7000", "error_message": "x"}],
        ("validate_new_data", "validate_result"): None,
    })
    with patch.object(se, "get_current_context", return_value=ctx), \
         patch.object(se, "send_email") as send:
        se.send_completion_email()
    assert "FAILED" in _subject_sent(send)


def test_send_completion_email_no_new_data_path():
    ctx, ti = _context({
        ("validate_new_data", "cap_date"): "2026-06-01",
        ("staging_to_main", "run_status"): None,
        ("cleanup_gcs_on_failure", "run_status"): "FAILED",
        ("validate_new_data", "validate_result"): const.VALIDATE_NO_NEW_DATA,
    })
    with patch.object(se, "get_current_context", return_value=ctx), \
         patch.object(se, "send_email") as send:
        se.send_completion_email()
    assert "NO NEW DATA" in _subject_sent(send)
