"""Phase 1 orchestration tests for plugins.cap_to_gcs_operator.

These cover the ``cap_data_ingestion`` entrypoint and the ``upload_to_gcs`` I/O
helper by mocking the boundaries (auth, SOAP, disk helpers, GCS client, Airflow
context) and asserting the observable behaviour: which XComs are pushed, how
each error is classified, and which exception is re-raised.
"""
from unittest.mock import MagicMock, patch

import pytest

from include import constants as const
from include import exceptions as ce
from plugins import cap_to_gcs_operator as c


def _ctx():
    """Return a fake Airflow context whose `ti` records XCom pushes."""
    ti = MagicMock()
    return {"ti": ti}, ti


def _happy_patches(ctx):
    """Patch every collaborator of cap_data_ingestion for the success path."""
    response = MagicMock()
    response.content = b"abc"  # 3 bytes -> response_size_bytes == 3
    return patch.multiple(
        c,
        acquire_auth_token=MagicMock(return_value="token"),
        soap_request=MagicMock(return_value=response),
        write_parsed_zip_file_to_local=MagicMock(return_value=("/tmp/x.zip", "2026-06-01")),
        extract_zip_file=MagicMock(),
        get_files_to_upload=MagicMock(return_value=["/tmp/extracted/CPRVAL.Jun.csv"]),
        validate_schema=MagicMock(),
        upload_to_gcs=MagicMock(),
        get_current_context=MagicMock(return_value=ctx),
    )


# ─── cap_data_ingestion ───────────────────────────────────────────────────────

def test_cap_data_ingestion_happy_path_pushes_size_and_clears_error():
    ctx, ti = _ctx()
    with _happy_patches(ctx):
        c.cap_data_ingestion("1324")

    ti.xcom_push.assert_any_call(key="response_size", value={"product_id": "1324", "bytes": 3})
    ti.xcom_push.assert_any_call(key="error", value=None)


def test_cap_data_ingestion_schema_error_becomes_fail_exception():
    ctx, ti = _ctx()
    with _happy_patches(ctx):
        with patch.object(c, "validate_schema", side_effect=ce.SchemaValidationException("bad schema")):
            # Schema mismatch never self-heals -> must surface as AirflowFailException.
            with pytest.raises(c.AirflowFailException):
                c.cap_data_ingestion("1324")

    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.SCHEMA_VALIDATION_ERROR
    assert pushed["product_id"] == "1324"


def test_cap_data_ingestion_other_cap_exception_is_reraised_with_code():
    ctx, ti = _ctx()
    with _happy_patches(ctx):
        with patch.object(c, "upload_to_gcs", side_effect=ce.GCSUploadException("upload boom")):
            with pytest.raises(ce.GCSUploadException):
                c.cap_data_ingestion("1324")

    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.GCS_UPLOAD_ERROR


def test_cap_data_ingestion_timeout_maps_to_timeout_code():
    ctx, ti = _ctx()
    with _happy_patches(ctx):
        with patch.object(c, "soap_request", side_effect=c.AirflowTaskTimeout("slow")):
            with pytest.raises(c.AirflowTaskTimeout):
                c.cap_data_ingestion("1324")

    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.TASK_TIMEOUT_ERROR


def test_cap_data_ingestion_unexpected_error_maps_to_unknown_code():
    ctx, ti = _ctx()
    with _happy_patches(ctx):
        with patch.object(c, "acquire_auth_token", side_effect=ValueError("boom")):
            with pytest.raises(ValueError):
                c.cap_data_ingestion("1324")

    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.UNKNOWN_ERROR


# ─── upload_to_gcs ────────────────────────────────────────────────────────────

def test_upload_to_gcs_uploads_each_file():
    client = MagicMock()
    with patch.object(c.storage, "Client", return_value=client):
        c.upload_to_gcs(["/tmp/a.csv", "/tmp/b.csv"], "1324", "2026-06-01")

    # One blob upload per file.
    assert client.bucket.return_value.blob.return_value.upload_from_filename.call_count == 2


def test_upload_to_gcs_wraps_connection_failure():
    with patch.object(c.storage, "Client", side_effect=Exception("no creds")):
        with pytest.raises(ce.GCSUploadException):
            c.upload_to_gcs(["/tmp/a.csv"], "1324", "2026-06-01")


def test_upload_to_gcs_wraps_upload_failure():
    client = MagicMock()
    client.bucket.return_value.blob.return_value.upload_from_filename.side_effect = Exception("io")
    with patch.object(c.storage, "Client", return_value=client):
        with pytest.raises(ce.GCSUploadException):
            c.upload_to_gcs(["/tmp/a.csv"], "1324", "2026-06-01")
