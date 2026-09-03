"""Phase 1 tests for plugins.validate_new_data_operator.

Covers the ``validate_new_data`` entrypoint (first-run, new-data, no-new-data
and error branches) plus the ``_get_current_capdate_from_gcs`` and
``_get_latest_package_date_from_api`` helpers.
"""
from unittest.mock import MagicMock, patch

import pytest

from include import constants as const
from include import exceptions as ce
from plugins import validate_new_data_operator as v


def _ctx():
    ti = MagicMock()
    return {"ti": ti}, ti


# ─── validate_new_data ────────────────────────────────────────────────────────

def test_validate_new_data_first_run_proceeds():
    ctx, ti = _ctx()
    with patch.object(v, "get_current_context", return_value=ctx), \
         patch.object(v, "_get_latest_package_date_from_api", return_value="2026-07-01"), \
         patch.object(v, "_get_current_capdate_from_gcs", return_value=None):
        v.validate_new_data()
    ti.xcom_push.assert_any_call(key="cap_date", value="2026-07-01")


def test_validate_new_data_new_data_available_proceeds():
    ctx, ti = _ctx()
    with patch.object(v, "get_current_context", return_value=ctx), \
         patch.object(v, "_get_latest_package_date_from_api", return_value="2026-07-01"), \
         patch.object(v, "_get_current_capdate_from_gcs", return_value="2026-06-01"):
        v.validate_new_data()
    ti.xcom_push.assert_any_call(key="cap_date", value="2026-07-01")


def test_validate_new_data_no_new_data_raises_and_flags_result():
    ctx, ti = _ctx()
    with patch.object(v, "get_current_context", return_value=ctx), \
         patch.object(v, "_get_latest_package_date_from_api", return_value="2026-06-01"), \
         patch.object(v, "_get_current_capdate_from_gcs", return_value="2026-06-01"):
        with pytest.raises(ce.NoNewDataException):
            v.validate_new_data()
    ti.xcom_push.assert_any_call(key="validate_result", value=const.VALIDATE_NO_NEW_DATA)


def test_validate_new_data_cap_exception_maps_code():
    ctx, ti = _ctx()
    with patch.object(v, "get_current_context", return_value=ctx), \
         patch.object(v, "_get_latest_package_date_from_api", side_effect=ce.SoapRequestException("boom")):
        with pytest.raises(ce.SoapRequestException):
            v.validate_new_data()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.SOAP_REQUEST_ERROR


def test_validate_new_data_timeout_maps_to_timeout_code():
    ctx, ti = _ctx()
    with patch.object(v, "get_current_context", return_value=ctx), \
         patch.object(v, "_get_latest_package_date_from_api", side_effect=v.AirflowTaskTimeout("slow")):
        with pytest.raises(v.AirflowTaskTimeout):
            v.validate_new_data()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.TASK_TIMEOUT_ERROR


def test_validate_new_data_unexpected_error_maps_to_unknown_code():
    ctx, ti = _ctx()
    with patch.object(v, "get_current_context", return_value=ctx), \
         patch.object(v, "_get_latest_package_date_from_api", side_effect=ValueError("boom")):
        with pytest.raises(ValueError):
            v.validate_new_data()
    pushed = ti.xcom_push.call_args_list[-1].kwargs["value"]
    assert pushed["error_code"] == const.UNKNOWN_ERROR


# ─── _get_current_capdate_from_gcs ────────────────────────────────────────────

def test_get_current_capdate_returns_stripped_content():
    client = MagicMock()
    blob = client.bucket.return_value.blob.return_value
    blob.exists.return_value = True
    blob.download_as_text.return_value = "2026-06-01\n"
    with patch.object(v.storage, "Client", return_value=client):
        assert v._get_current_capdate_from_gcs() == "2026-06-01"


def test_get_current_capdate_returns_none_on_first_run():
    client = MagicMock()
    client.bucket.return_value.blob.return_value.exists.return_value = False
    with patch.object(v.storage, "Client", return_value=client):
        assert v._get_current_capdate_from_gcs() is None


# ─── _get_latest_package_date_from_api ────────────────────────────────────────

def _packages_xml(dates_by_pid):
    parts = [f'<Response xmlns="{v.NAMESPACE}">']
    for pid, date in dates_by_pid.items():
        parts.append(
            f"<PackageDetails><ProductID>{pid}</ProductID>"
            f"<Package_Date>{date}T00:00:00</Package_Date></PackageDetails>"
        )
    parts.append("</Response>")
    return "".join(parts).encode("utf-8")


def _api_response(dates_by_pid):
    resp = MagicMock()
    resp.content = _packages_xml(dates_by_pid)
    return resp


def test_get_latest_package_date_returns_shared_date():
    dates = {pid: "2026-07-01" for pid in const.PRODUCT_CODE_MAP}
    with patch.object(v, "acquire_auth_token", return_value="tok"), \
         patch.object(v, "soap_request", return_value=_api_response(dates)):
        assert v._get_latest_package_date_from_api() == "2026-07-01"


def test_get_latest_package_date_raises_on_missing_product():
    dates = {pid: "2026-07-01" for pid in const.PRODUCT_CODE_MAP}
    dates.pop(next(iter(dates)))  # drop one product -> partial publish
    with patch.object(v, "acquire_auth_token", return_value="tok"), \
         patch.object(v, "soap_request", return_value=_api_response(dates)):
        with pytest.raises(RuntimeError):
            v._get_latest_package_date_from_api()


def test_get_latest_package_date_raises_on_mismatched_dates():
    dates = {pid: "2026-07-01" for pid in const.PRODUCT_CODE_MAP}
    first = next(iter(dates))
    dates[first] = "2026-06-01"  # one product on a different date
    with patch.object(v, "acquire_auth_token", return_value="tok"), \
         patch.object(v, "soap_request", return_value=_api_response(dates)):
        with pytest.raises(RuntimeError):
            v._get_latest_package_date_from_api()
