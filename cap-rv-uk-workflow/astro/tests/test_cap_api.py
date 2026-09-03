"""Phase 2 tests for include.cap_api.

Covers Entra ID token acquisition and the SOAP request builder with MSAL and
the HTTP client fully mocked (no network, no real auth).
"""
from unittest.mock import MagicMock, patch

import pytest

from include import cap_api
from include import exceptions as ce


# ─── acquire_auth_token ───────────────────────────────────────────────────────

def test_acquire_auth_token_returns_access_token():
    app = MagicMock()
    app.acquire_token_for_client.return_value = {"access_token": "tok-123"}
    with patch.object(cap_api.msal, "ConfidentialClientApplication", return_value=app), \
         patch.object(cap_api.requests, "Session", return_value=MagicMock()):
        assert cap_api.acquire_auth_token() == "tok-123"


def test_acquire_auth_token_raises_when_no_access_token():
    app = MagicMock()
    app.acquire_token_for_client.return_value = {"error": "invalid", "error_description": "nope"}
    with patch.object(cap_api.msal, "ConfidentialClientApplication", return_value=app), \
         patch.object(cap_api.requests, "Session", return_value=MagicMock()):
        with pytest.raises(ce.AuthTokenAcquireException):
            cap_api.acquire_auth_token()


def test_acquire_auth_token_wraps_msal_error():
    app = MagicMock()
    app.acquire_token_for_client.side_effect = cap_api.msal.MsalError("boom")
    with patch.object(cap_api.msal, "ConfidentialClientApplication", return_value=app), \
         patch.object(cap_api.requests, "Session", return_value=MagicMock()):
        with pytest.raises(ce.AuthTokenAcquireException):
            cap_api.acquire_auth_token()


# ─── soap_request ─────────────────────────────────────────────────────────────

def test_soap_request_returns_response_on_200():
    resp = MagicMock()
    resp.status_code = 200
    resp.content = b"<ok/>"
    with patch.object(cap_api.requests, "post", return_value=resp) as post:
        out = cap_api.soap_request("tok", "Stream_LatestPackage", params={"ProductID": "1324"})
    assert out is resp
    # The bearer token and SOAPAction header must be sent.
    _, kwargs = post.call_args
    assert kwargs["headers"]["Authorization"] == "Bearer tok"
    assert "Stream_LatestPackage" in kwargs["headers"]["SOAPAction"]


def test_soap_request_raises_on_non_200():
    resp = MagicMock()
    resp.status_code = 500
    resp.text = "server error"
    with patch.object(cap_api.requests, "post", return_value=resp):
        with pytest.raises(ce.SoapRequestException):
            cap_api.soap_request("tok", "List_LatestPackagesForSubscriber")


def test_soap_request_wraps_transport_error():
    # A connection reset / DataPower dropping the connection surfaces as a
    # requests.RequestException and must be re-raised as a typed
    # SoapRequestException (not leak as a generic/unknown error).
    with patch.object(
        cap_api.requests,
        "post",
        side_effect=cap_api.requests.exceptions.ConnectionError("Connection aborted."),
    ):
        with pytest.raises(ce.SoapRequestException):
            cap_api.soap_request("tok", "Stream_LatestPackage", params={"ProductID": "1324"})
