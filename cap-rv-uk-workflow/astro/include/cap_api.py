"""Shared CAP Data Download API utilities.

Provides authentication (Entra ID) and SOAP request helpers used by
both the ingestion operator (cap_to_gcs) and the validation operator
(validate_new_data).
"""
import json
import msal
import requests
from airflow.sdk import Variable
from include import exceptions as ce
from include.logging_config import get_logger

logger = get_logger(__name__)

# ─── SHARED CONFIGURATION ─────────────────────────────────────────────────────
credentials = json.loads(Variable.get("astro-cap-rv-uk-workflow"))
PROXY = "http://internet.ford.com:83"
DATAPOWER_PROXY = credentials["datapower_url"]
NAMESPACE = "https://soap.cap.co.uk/datadownload"
NAMESPACE_FILE = "https://soap.cap.co.uk/datadownload/"


def acquire_auth_token():
    """Acquire Entra ID token using client credentials."""
    session = requests.Session()
    session.proxies = {"http": PROXY, "https": PROXY}
    session.verify = True

    app = msal.ConfidentialClientApplication(
        client_id=credentials["entra_id_client_id"],
        client_credential=credentials["entra_id_client_credential"],
        authority=credentials["entra_id_authority"],
        http_client=session,
    )

    try:
        result = app.acquire_token_for_client(scopes=[credentials["entra_id_scope"]])
    except (requests.RequestException, msal.MsalError) as e:
        raise ce.AuthTokenAcquireException(f"Failed acquiring Entra ID auth token: {e}")

    if "access_token" not in result:
        raise ce.AuthTokenAcquireException(
            f"Failed acquiring Entra ID auth token: "
            f"{result.get('error')} - {result.get('error_description')}"
        )

    logger.info("Bearer Token acquired successfully.")
    return result["access_token"]


def soap_request(token, operation, params=None):
    """Send a SOAP XML envelope to DataPower proxy with bearer token."""
    param_xml = f"""
      <dat:SubscriberID>{credentials['cap_subscriber_id']}</dat:SubscriberID>
      <dat:Password>{credentials['cap_password']}</dat:Password>"""
    if params:
        for key, value in params.items():
            param_xml += f"\n      <dat:{key}>{value}</dat:{key}>"

    soap_body = f"""<?xml version="1.0" encoding="utf-8"?>
                    <soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
                                xmlns:dat="{NAMESPACE}">
                        <soap:Body>
                            <dat:{operation}>
                            {param_xml}
                            </dat:{operation}>
                        </soap:Body>
                    </soap:Envelope>
                """

    headers = {
        "Content-Type": "text/xml; charset=utf-8",
        "SOAPAction": f"https://soap.cap.co.uk/datadownload/{operation}",
        "Authorization": f"Bearer {token}",
    }

    logger.info(f"Sending SOAP request: {operation} with params: {params}")
    try:
        response = requests.post(
            DATAPOWER_PROXY, data=soap_body, headers=headers, verify=True, timeout=300
        )
    except requests.exceptions.RequestException as e:
        # Transport-level failure (connection reset/aborted, DataPower closing
        # the connection on an oversized response, DNS/proxy/timeout, etc.)
        logger.error(f"SOAP {operation} transport error: {e}")
        raise ce.SoapRequestException(
            f"Transport error on SOAP {operation}: {e}"
        ) from e
    logger.info(f"Status of SOAP request: {response.status_code}")
    if response.status_code != 200:
        logger.error(f"SOAP request failed with response: {response.text[:1000]}")
        raise ce.SoapRequestException(
            f"Failed SOAP {operation} (HTTP {response.status_code}): {response.text[:200]}"
        )
    return response
