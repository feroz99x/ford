"""
CAP HPI Historic Backfill — One-Time Operator (REMOVABLE)
=========================================================

This module is a SELF-CONTAINED, ONE-TIME backfill of ~60 months of historic
CAP HPI valuation data into permanent BigQuery tables. It is intentionally
isolated so the whole feature can be removed in a single PR by deleting:

    plugins/cap_historic_backfill_operator.py   (this file)
    dags/cap_historic_backfill.py               (the DAG)

It does NOT modify or depend on cap_to_gcs_operator.py / gcs_to_bq_staging_operator.py.
The only shared dependency is the read-only `include.exceptions` module.

How it differs from the production daily DAG
--------------------------------------------
  * DATAPOWER + BEARER — calls go through the DataPower gateway
    (env-specific URL from the `datapower_url` config Variable) with an
    Entra/MSAL bearer token, exactly like the production daily operator.
    SubscriberID + Password are still supplied in the SOAP body. (The raw
    soap.cap.co.uk URL also works, but we reuse the proven DataPower path so
    the backfill needs no extra network allowances.)
  * HISTORIC — uses List_ProductPackagesHistoric to enumerate every available
    monthly edition, then Stream_Package per edition (≈60 calls per product).
  * PERMANENT — loads all editions into permanent BigQuery tables, partitioned by
    `edition_date` via Hive partitioning on the GCS path.

Two-phase, restartable design
-----------------------------
  Phase 1 (cap_historic_to_gcs):  list historic editions → download each ZIP →
          extract → upload the data CSV to a Hive-partitioned GCS path.
          Already-present editions are skipped, so retries are cheap.

  Phase 2 (gcs_historic_to_bq):   one BigQuery QUERY job per product reads every
          edition straight from GCS via a temporary EXTERNAL table (no staging
          table), then TRUNCATEs the product's MAIN table and INSERTs all rows,
          deriving `cap_date` from the Hive path and stamping `load_date`.

Note on Codes products (1198/1200): CAP retains ~60 monthly editions of history
for these too (verified via List_ProductPackagesHistoric), and their code sets
change over time — thousands of codes are added/removed across the 5 years — so
they ARE included in this backfill alongside the valuation products (full ~5-year history).
"""

import base64
import io
import os
import re
import tempfile
import time
import zipfile
from datetime import datetime

import requests
import msal
import yaml
from google.cloud import bigquery
from google.cloud import storage

import json
from airflow.sdk import Variable
from airflow.providers.google.cloud.hooks.bigquery import BigQueryHook

from include import exceptions as ce
from include.logging_config import get_logger
from include.path_utils import (
    sanitize_id as _sanitize_id,
    safe_join as _safe_join,
    safe_open as _safe_open,
    safe_listdir as _safe_listdir,
    safe_rmtree as _safe_rmtree,
)
from include.xml_utils import parse_xml

logger = get_logger(__name__)


class PackageUnavailableError(Exception):
    """Stream_Package returned Success=false for one edition.

    Raised when the API explicitly rejects a single edition — most commonly a
    "Permission denied / outside the entitlement boundary" response for editions
    that appear in the historic listing but are outside the subscription's
    download entitlement. This is PERMANENT for that edition, so the backfill
    skips it and continues rather than failing the whole product.

    It is deliberately distinct from SoapRequestException (transport/HTTP errors,
    which ARE transient and should fail the task so the retry can resume).
    """


# ─── CONFIG ──────────────────────────────────────────────────────────────────

credentials = json.loads(Variable.get("astro-cap-rv-uk-workflow"))

# DataPower gateway — same path the production daily operator uses. The bearer
# token is acquired from Entra ID; SubscriberID + Password go in the SOAP body.
# Env-specific (dev vs prod), so read from the config Variable rather than hardcoded.
DATAPOWER_PROXY = credentials["datapower_url"]

# Egress proxy used ONLY for the outbound MSAL token request (not for DataPower,
# which is internal).
PROXY = "http://internet.ford.com:83"
PROXIES = {"http": PROXY, "https": PROXY}

# SOAP envelope target namespace (no trailing slash) — mirrors the production
# operator's `dat:` prefix. Used for the body elements and the SOAPAction header.
NAMESPACE = "https://soap.cap.co.uk/datadownload"

SUBSCRIBER_ID = credentials["cap_subscriber_id"]
PASSWORD = credentials["cap_password"]
BUCKET = credentials["bucket"]
PROJECT_ID = credentials["project_id"]

# Phase 2 loads straight into the SAME main tables the monthly DAG writes to
# (e.g. uk_cap_valuations.car_black_book_CPRVAL). The backfill is expected to run
# BEFORE any monthly run, so it TRUNCATEs each table before reloading it.
MAIN_DATASET = credentials["main_dataset"]

# Base scratch dir (respects $TMPDIR) rather than a hard-coded world-writable
# /tmp path.
TMP_BASE_DIR = os.path.join(tempfile.gettempdir(), "cap_backfill")

# Where the YAML schema baselines live inside the image (read-only reuse).
SCHEMAS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "include", "schemas"
)

# GCS prefixes. Data CSVs are kept apart from schema/metadata so the BigQuery
# load (single wildcard + Hive partitioning) only ever sees data files.
GCS_DATA_PREFIX = "backfill_data"   # gs://{bucket}/backfill_data/{pid}/edition_date=YYYY-MM-DD/{CODE}.{Mon}.csv
GCS_META_PREFIX = "backfill_meta"   # gs://{bucket}/backfill_meta/{pid}/edition_date=YYYY-MM-DD/{schema,metadata}.csv

# Product config — code prefix + permanent BQ table name (mirrors the daily DAG).
BACKFILL_PRODUCT_CONFIG = {
    "1198": {"code": "CDEVAL", "bq_table": "car_codes_description_CDEVAL"},
    "1200": {"code": "LDEVAL", "bq_table": "lcv_codes_description_LDEVAL"},
    "1202": {"code": "LPRVAL", "bq_table": "lcv_red_book_LPRVAL"},
    "1204": {"code": "CPRRVN", "bq_table": "car_new_gold_book_CPRRVN"},
    "1206": {"code": "LPRRVN", "bq_table": "lcv_new_monitor_LPRRVN"},
    "1242": {"code": "CPRRVU", "bq_table": "car_used_gold_book_CPRRVU"},
    "1324": {"code": "CPRVAL", "bq_table": "car_black_book_CPRVAL"},
    "1359": {"code": "LPRRVU", "bq_table": "lcv_used_monitor_LPRRVU"},
}

# All products carry ~60 monthly editions of history exposed via
# List_ProductPackagesHistoric. The Codes products (1198 CDEVAL / 1200 LDEVAL)
# were verified to retain full history too — their code sets change month to
# month (thousands of codes added/removed over 5 years), so they are backfilled
# the same way as the valuation products.
HISTORIC_PRODUCT_IDS = ["1198", "1200", "1202", "1204", "1206", "1242", "1324", "1359"]

# YAML "FieldType" → BigQuery type for the EXTERNAL-table READ of the CSV.
# DateTime → STRING here on purpose: the external CSV reader has no `date_format`
# option (unlike the monthly load job), so CAP's `YYYY/MM/DD` date fields are read
# as raw text and converted to DATE in the INSERT via PARSE_DATE (see
# _build_insert_select). The main-table DDL stores those columns as DATE.
TYPE_MAPPING = {
    "String": "STRING",
    "Int32": "INT64",
    "Decimal": "FLOAT64",
    "DateTime": "STRING",
    "Boolean": "BOOL",
}

# Per-edition download timeout. Largest valuation ZIP ≈53 MB → ~70 MB base64.
STREAM_TIMEOUT_SECONDS = 600
LIST_TIMEOUT_SECONDS = 120

# DataPower enforces a response-size cap on the proxy (currently 25 MB). Phase 1
# logs the over-the-wire Stream_Package response size per edition plus an
# end-of-run snapshot, so the team can prove worst-case payloads against this
# limit. NOTE: the capped payload is the base64 SOAP envelope (response.content),
# which is ~33%+ larger than the decoded ZIP. Update if the cap changes.
DATAPOWER_RESPONSE_LIMIT_MB = 25


# ─── SMALL HELPERS ───────────────────────────────────────────────────────────

def _localname(tag):
    """Return the local (namespace-stripped) name of an XML tag."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _normalize_edition_date(package_date):
    """Normalize a CAP Package_Date into YYYY-MM-DD for stable GCS pathing.

    CAP returns values like '2026-06-01T00:00:00' or '2026-06-01'. We only need
    the calendar date for partitioning; the original string is still sent to the
    API unchanged.
    """
    if not package_date:
        raise ce.XMLParseException("Empty Package_Date in historic listing")
    text = package_date.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%dT%H:%M:%S.%f"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    # Last resort: take the leading 10 chars if they look like a date.
    head = text[:10]
    if re.match(r"\d{4}[-/]\d{2}[-/]\d{2}", head):
        return head.replace("/", "-")
    raise ce.XMLParseException(f"Unrecognized Package_Date format: {package_date!r}")


# ─── DATAPOWER SOAP CLIENT (POST + Entra bearer token) ───────────────────────

def acquire_auth_token():
    """Acquire an Entra ID bearer token via MSAL client credentials.

    Identical to the production daily operator: the outbound token request goes
    through the Ford egress proxy; the resulting token authorizes calls to the
    DataPower gateway.
    """
    session = requests.Session()
    session.proxies = PROXIES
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
        raise ce.AuthTokenAcquireException(f"Token request failed: {e}")

    if "access_token" not in result:
        raise ce.AuthTokenAcquireException(
            f"Token error: {result.get('error')} - {result.get('error_description')}"
        )

    logger.info("Bearer token acquired successfully.")
    return result["access_token"]


def _soap_request(token, operation, params=None, timeout=STREAM_TIMEOUT_SECONDS):
    """POST a SOAP 1.1 envelope to the DataPower gateway with a bearer token.

    Mirrors the production operator's `soap_request`: same envelope shape, same
    `dat:` namespace prefix, same DataPower target and Authorization header.
    SubscriberID + Password are supplied in the SOAP body.

    SOAP POST (rather than the ASMX HTTP-GET binding) is required because the GET
    binding returns HTTP 500 for List_ProductPackagesHistoric (array return type).

    Returns the requests.Response on HTTP 200, otherwise raises SoapRequestException.
    """
    param_xml = (
        f"      <dat:SubscriberID>{SUBSCRIBER_ID}</dat:SubscriberID>\n"
        f"      <dat:Password>{PASSWORD}</dat:Password>"
    )
    if params:
        for key, value in params.items():
            param_xml += f"\n      <dat:{key}>{value}</dat:{key}>"

    soap_body = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"\n'
        f'               xmlns:dat="{NAMESPACE}">\n'
        "  <soap:Body>\n"
        f"    <dat:{operation}>\n"
        f"{param_xml}\n"
        f"    </dat:{operation}>\n"
        "  </soap:Body>\n"
        "</soap:Envelope>"
    )
    headers = {
        "Content-Type": "text/xml; charset=utf-8",
        "SOAPAction": f"{NAMESPACE}/{operation}",
        "Authorization": f"Bearer {token}",
    }

    # Log without leaking the password.
    safe_params = {k: v for k, v in (params or {}).items()}
    logger.info(f"DataPower SOAP POST {operation} params={safe_params}")

    response = requests.post(
        DATAPOWER_PROXY,
        data=soap_body.encode("utf-8"),
        headers=headers,
        verify=True,
        timeout=timeout,
    )
    if response.status_code != 200:
        logger.error(f"{operation} failed [{response.status_code}]: {response.text[:500]}")
        raise ce.SoapRequestException(
            f"{operation} failed with status {response.status_code}: {response.text[:200]}"
        )
    return response


def _parse_package_element(elem):
    """Parse a single <Package> element into an edition dict, or None if it has no date.

    Output dict: {"date": <raw Package_Date>, "edition_date": "YYYY-MM-DD",
                  "filename": <str|None>, "size": <int|None>}
    """
    date = filename = size = None
    for child in elem:
        ln = _localname(child.tag)
        if ln == "Package_Date":
            date = child.text
        elif ln == "Package_Filename":
            filename = child.text
        elif ln == "Package_Size":
            size = child.text
    if not date:
        return None
    return {
        "date": date,
        "edition_date": _normalize_edition_date(date),
        "filename": filename,
        "size": int(size) if size and size.isdigit() else None,
    }


def list_product_packages_historic(token, product_id):
    """Return all historic editions for a product.

    Output: list of {"date": <raw Package_Date>, "edition_date": "YYYY-MM-DD",
                     "filename": <str|None>, "size": <int|None>}
    sorted ascending by edition_date.
    """
    product_id = _sanitize_id(product_id)
    response = _soap_request(
        token,
        "List_ProductPackagesHistoric",
        params={"ProductID": product_id},
        timeout=LIST_TIMEOUT_SECONDS,
    )

    root = parse_xml(response.content, "List_ProductPackagesHistoric response")

    editions = []
    for elem in root.iter():
        if _localname(elem.tag) != "Package":
            continue
        edition = _parse_package_element(elem)
        if edition:
            editions.append(edition)

    if not editions:
        raise ce.XMLParseException(
            f"No <Package> entries for product {product_id}. Raw: {response.text[:500]}"
        )

    editions.sort(key=lambda e: e["edition_date"])
    logger.info(
        f"Product {product_id}: {len(editions)} historic editions "
        f"({editions[0]['edition_date']} → {editions[-1]['edition_date']})"
    )
    return editions


def _scan_stream_response(root):
    """Extract the first <File> element plus Success/ErrMsg flags from a Stream_Package tree.

    Returns (file_elem, success, err_msg). Namespace agnostic so it tolerates
    either binding's element namespaces.
    """
    file_elem = None
    success = None
    err_msg = None
    for elem in root.iter():
        ln = _localname(elem.tag)
        if ln == "File" and file_elem is None:
            file_elem = elem
        elif ln == "Success":
            success = (elem.text or "").strip().lower()
        elif ln == "ErrMsg":
            err_msg = elem.text
    return file_elem, success, err_msg


def _read_file_chunks(file_elem):
    """Return (name, [chunk_text, ...]) from a <File> element's children."""
    name = ""
    chunks = []
    for child in file_elem:
        ln = _localname(child.tag)
        if ln == "Name":
            name = child.text or ""
        elif ln == "Chunk" and child.text:
            chunks.append(child.text)
    return name, chunks


def _parse_stream_file(response):
    """Parse a Stream_Package response into (filename, zip_bytes).

    Concatenates the independently base64-encoded <Chunk> elements. Namespace
    agnostic so it tolerates either binding's element namespaces.
    """
    root = parse_xml(response.content, "Stream_Package response")

    file_elem, success, err_msg = _scan_stream_response(root)

    # CAP returns Success as "0"/"1" (and occasionally "false"/"true"). Treat a
    # falsey value as a per-edition rejection and surface the API's ErrMsg.
    if success in ("false", "0"):
        raise PackageUnavailableError(
            (err_msg or "").strip() or "Stream_Package returned Success=false"
        )

    if file_elem is None:
        raise ce.XMLParseException(f"No <File> element in response. Raw: {response.text[:500]}")

    name, chunks = _read_file_chunks(file_elem)

    if not chunks:
        raise ce.XMLParseException(f"No <Chunk> elements in response. Raw: {response.text[:500]}")

    zip_bytes = b"".join(base64.b64decode(c) for c in chunks)
    return name, zip_bytes


def stream_package(token, product_id, package_date):
    """Download one historic edition. Returns (filename, zip_bytes, response_bytes).

    `response_bytes` is the raw over-the-wire HTTP response size (the base64 SOAP
    envelope) — i.e. the payload DataPower's response-size cap applies to. It is
    ~33%+ larger than the decoded ZIP and is logged so we can measure worst-case
    payloads against the gateway limit.
    """
    product_id = _sanitize_id(product_id)
    response = _soap_request(
        token,
        "Stream_Package",
        params={"ProductID": product_id, "Date": package_date},
        timeout=STREAM_TIMEOUT_SECONDS,
    )
    name, zip_bytes = _parse_stream_file(response)
    return name, zip_bytes, len(response.content)


# ─── EXTRACT / LIGHT VALIDATION ──────────────────────────────────────────────

def _extract_zip_bytes(zip_bytes, dest_dir):
    """Extract an in-memory ZIP to dest_dir. Returns the list of member names."""
    os.makedirs(dest_dir, exist_ok=True)
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            zf.extractall(dest_dir)
            return zf.namelist()
    except (zipfile.BadZipFile, OSError) as e:
        raise ce.ZipExtractException(f"Failed to extract edition ZIP into {dest_dir}: {e}")


def _find_edition_files(extracted_dir, code):
    """Locate the data / schema / metadata CSVs for `code` in an extracted dir.

    Returns dict with keys data_csv, schema_csv, metadata_csv (values may be None).
    """
    found = {"data_csv": None, "schema_csv": None, "metadata_csv": None}
    for name in _safe_listdir(extracted_dir):
        upper = name.upper()
        if not upper.startswith(code):
            continue
        path = _safe_join(extracted_dir, name)
        lower = name.lower()
        if lower.endswith(".schema.csv"):
            found["schema_csv"] = path
        elif lower.endswith(".metadata.csv"):
            found["metadata_csv"] = path
        elif lower.endswith(".csv"):
            found["data_csv"] = path
    return found


def _load_baseline_field_count(code):
    """Return the expected field count from the YAML baseline, or None if absent."""
    yaml_path = _safe_join(SCHEMAS_DIR, f"{code}.yaml")
    if not os.path.exists(yaml_path):
        logger.warning(f"No YAML baseline for {code}; skipping field-count check.")
        return None
    with _safe_open(yaml_path, encoding="utf-8") as f:
        baseline = yaml.safe_load(f)
    return len(baseline.get("fields", []))


def _schema_csv_field_count(schema_csv_path):
    """Count data rows (= field count) in a .schema.csv (has a header row)."""
    count = 0
    with _safe_open(schema_csv_path, encoding="utf-8-sig") as f:
        for i, line in enumerate(f):
            if i == 0:  # header: FieldName,FieldType
                continue
            if line.strip():
                count += 1
    return count


def _edition_passes_field_check(code, files):
    """Light guard so a structurally-odd edition can't break the BQ load.

    A historic edition with a different column count than the current baseline
    would fail the single WRITE_TRUNCATE load for the whole product. Rather than
    abort everything, we log a clear warning and let the caller skip that edition.
    Returns True if safe to load, False to skip.
    """
    expected = _load_baseline_field_count(code)
    if expected is None or not files.get("schema_csv"):
        return True  # nothing to compare against — don't block
    actual = _schema_csv_field_count(files["schema_csv"])
    if actual != expected:
        logger.warning(
            f"{code}: edition field-count mismatch (baseline={expected}, actual={actual}). "
            f"SKIPPING this edition's BQ data upload to protect the load job."
        )
        return False
    return True


# ─── GCS HELPERS ─────────────────────────────────────────────────────────────

def _gcs_bucket():
    try:
        return storage.Client().bucket(BUCKET)
    except Exception as e:
        raise ce.GCSUploadException(f"Failed to connect to GCS bucket '{BUCKET}': {e}")


def _data_blob_path(product_id, edition_date, data_filename):
    return f"{GCS_DATA_PREFIX}/{product_id}/edition_date={edition_date}/{data_filename}"


def _meta_blob_path(product_id, edition_date, filename):
    return f"{GCS_META_PREFIX}/{product_id}/edition_date={edition_date}/{filename}"


def _upload_file(bucket, local_path, blob_path):
    try:
        bucket.blob(blob_path).upload_from_filename(local_path)
        logger.info(f"Uploaded gs://{BUCKET}/{blob_path}")
    except Exception as e:
        raise ce.GCSUploadException(f"Failed to upload {local_path} -> {blob_path}: {e}")


# ─── PHASE 1: list + download all editions → GCS ─────────────────────────────
def _edition_already_staged(bucket, product_id, edition_date):
    """True if a data CSV already exists in GCS for this edition (idempotency guard)."""
    existing = list(bucket.list_blobs(
        prefix=f"{GCS_DATA_PREFIX}/{product_id}/edition_date={edition_date}/"
    ))
    return bool(existing)


def _archive_meta_files(bucket, product_id, edition_date, files):
    """Upload the schema/metadata CSVs to the audit prefix (skips missing ones)."""
    for key in ("schema_csv", "metadata_csv"):
        if files[key]:
            _upload_file(
                bucket, files[key],
                _meta_blob_path(product_id, edition_date, os.path.basename(files[key])),
            )


def _stage_one_edition(bucket, product_id, code, ed, progress):
    """Download, extract, validate and stage a single historic edition in GCS.

    Returns {"status": <str>, "resp_bytes": <int|None>} where status is one of
    "downloaded", "skipped_nodata", "skipped_badschema", "skipped_unavailable".
    resp_bytes is the over-the-wire response size when a Stream_Package call
    completed (recorded for DataPower metrics), or None when nothing streamed.
    """
    edition_date = ed["edition_date"]
    work_dir = _safe_join(TMP_BASE_DIR, product_id, edition_date)
    edition_start = time.monotonic()
    try:
        # Re-acquire a fresh token per edition so it never expires mid-backfill
        # (valid 120 min).
        token = acquire_auth_token()
        _, zip_bytes, resp_bytes = stream_package(token, product_id, ed["date"])
        zip_mb = len(zip_bytes) / 1_048_576
        resp_mb = resp_bytes / 1_048_576

        extracted_dir = _safe_join(work_dir, "extracted")
        members = _extract_zip_bytes(zip_bytes, extracted_dir)
        files = _find_edition_files(extracted_dir, code)

        if not files["data_csv"]:
            logger.warning(
                f"{code} {edition_date} {progress}: no data CSV in package "
                f"({len(members)} files: {members}) — skipping."
            )
            return {"status": "skipped_nodata", "resp_bytes": resp_bytes}

        # Guard the downstream single-load job from structurally-odd editions.
        if not _edition_passes_field_check(code, files):
            logger.warning(
                f"{code} {edition_date} {progress}: field-count mismatch vs baseline "
                f"— archiving schema/metadata only, NOT loading this edition's data."
            )
            # Still archive schema/metadata for audit.
            _archive_meta_files(bucket, product_id, edition_date, files)
            return {"status": "skipped_badschema", "resp_bytes": resp_bytes}

        # Upload data CSV to the Hive-partitioned data prefix...
        data_name = os.path.basename(files["data_csv"])
        _upload_file(
            bucket, files["data_csv"],
            _data_blob_path(product_id, edition_date, data_name),
        )
        # ...and schema/metadata to the separate audit prefix.
        _archive_meta_files(bucket, product_id, edition_date, files)
        logger.info(
            f"{code} {edition_date} {progress}: done in "
            f"{time.monotonic() - edition_start:.1f}s (response {resp_mb:.1f} MB over the wire, "
            f"{zip_mb:.1f} MB ZIP, {len(members)} files) — uploaded to GCS."
        )
        return {"status": "downloaded", "resp_bytes": resp_bytes}
    except PackageUnavailableError as e:
        # The historic listing includes this edition, but the subscription
        # is not entitled to stream it (e.g. outside the entitlement date
        # boundary). Permanent for this edition — skip and keep going so the
        # entitled editions still complete.
        logger.warning(
            f"{code} {edition_date} {progress}: not entitled / unavailable "
            f"— skipping. API said: {e}"
        )
        return {"status": "skipped_unavailable", "resp_bytes": None}
    finally:
        # Free LOCAL /tmp for this edition. This only deletes ephemeral
        # scratch — it does NOT touch GCS, so the idempotent "skip if
        # already in GCS" check is unaffected. Without this, ~60 extracted
        # editions pile up and the pod is Evicted on its ephemeral-storage
        # limit.
        if os.path.isdir(work_dir):
            _safe_rmtree(TMP_BASE_DIR, product_id, edition_date, ignore_errors=True)
            logger.info(f"{code} {edition_date} {progress}: cleared local temp.")


def _log_payload_snapshot(code, product_id, measured, total_response_bytes,
                          max_response_bytes, max_response_edition, response_rows):
    """Log the DataPower over-the-wire payload table + snapshot for this run."""
    # ── DataPower payload-size snapshot (for the response-limit request) ──
    # Reports the worst-case over-the-wire response (base64 SOAP envelope),
    # which is the size the DataPower cap applies to — NOT the decoded ZIP.
    if measured <= 0:
        logger.info(
            f"{code} (product {product_id}) DATAPOWER PAYLOAD SNAPSHOT — "
            f"no responses measured this run (all editions skipped / already present)."
        )
        return

    avg_bytes = total_response_bytes / measured
    pct_of_cap = (max_response_bytes / 1_000_000) / DATAPOWER_RESPONSE_LIMIT_MB * 100

    # Fixed-width, copy-paste-friendly table. Column/vertical-select in
    # Notepad++ to grab the EDITION + size columns (trim the log prefix
    # before and the @timestamp suffix after), then paste into Excel.
    # RESP_BYTES has NO thousands separators so Excel reads it as a number.
    table_lines = [
        f"{'EDITION':<12} {'RESP_BYTES':>12} {'RESP_MIB':>10} {'RESP_MB':>10}"
    ]
    for ed_date, b in sorted(response_rows):
        table_lines.append(
            f"{ed_date:<12} {b:>12} {b / 1_048_576:>10.2f} {b / 1_000_000:>10.2f}"
        )
    logger.info(
        f"{code} (product {product_id}) DATAPOWER PAYLOAD TABLE "
        f"({measured} editions):\n" + "\n".join(table_lines)
    )

    logger.info(
        f"{code} (product {product_id}) DATAPOWER PAYLOAD SNAPSHOT — "
        f"measured {measured} Stream_Package response(s) over the wire: "
        f"MAX = {max_response_bytes:,} bytes "
        f"({max_response_bytes / 1_048_576:.2f} MiB / {max_response_bytes / 1_000_000:.2f} MB) "
        f"on edition {max_response_edition}; "
        f"AVG = {avg_bytes / 1_048_576:.2f} MiB ({avg_bytes / 1_000_000:.2f} MB); "
        f"DataPower cap = {DATAPOWER_RESPONSE_LIMIT_MB} MB "
        f"(max ≈ {pct_of_cap:.0f}% of the {DATAPOWER_RESPONSE_LIMIT_MB} MB cap)."
    )

def cap_historic_to_gcs(product_id):
    """Download every historic edition for one product and stage it in GCS.

    Idempotent: editions whose data CSV already exists in GCS are skipped, so a
    retry only re-downloads what's missing.
    """
    product_id = _sanitize_id(product_id)
    cfg = BACKFILL_PRODUCT_CONFIG.get(product_id)
    if not cfg:
        raise ce.InputValidationException(f"Product {product_id} is not configured for backfill")
    code = cfg["code"]

    try:
        # Acquire a bearer token for the listing call. Stream calls below
        # re-acquire per edition so a long (~60 download) backfill never trips
        # over the 120-minute token expiry.
        token = acquire_auth_token()
        editions = list_product_packages_historic(token, product_id)
        bucket = _gcs_bucket()

        downloaded = skipped_existing = skipped_badschema = skipped_unavailable = 0
        total = len(editions)
        phase_start = time.monotonic()
        # DataPower payload metrics: track the over-the-wire response sizes.
        measured = 0
        total_response_bytes = 0
        max_response_bytes = 0
        max_response_edition = None
        response_rows = []  # (edition_date, response_bytes) for the end-of-run table
        logger.info(f"{code} (product {product_id}) phase 1 starting: {total} editions to process.")

        for idx, ed in enumerate(editions, start=1):
            edition_date = ed["edition_date"]
            progress = f"[{idx}/{total}]"

            # Idempotency: does a data CSV already exist for this edition?
            if _edition_already_staged(bucket, product_id, edition_date):
                skipped_existing += 1
                logger.info(f"{code} {edition_date} {progress}: already in GCS — skipping.")
                continue

            result = _stage_one_edition(bucket, product_id, code, ed, progress)

            # Record DataPower payload metrics for every response that came
            # over the wire (counted regardless of any downstream skip).
            resp_bytes = result["resp_bytes"]
            if resp_bytes is not None:
                measured += 1
                total_response_bytes += resp_bytes
                response_rows.append((edition_date, resp_bytes))
                if resp_bytes > max_response_bytes:
                    max_response_bytes = resp_bytes
                    max_response_edition = edition_date

            status = result["status"]
            if status == "downloaded":
                downloaded += 1
            elif status == "skipped_badschema":
                skipped_badschema += 1
            elif status == "skipped_unavailable":
                skipped_unavailable += 1

        logger.info(
            f"{code} (product {product_id}) phase 1 DONE in "
            f"{time.monotonic() - phase_start:.1f}s — {downloaded} downloaded, "
            f"{skipped_existing} already present, {skipped_unavailable} not entitled, "
            f"{skipped_badschema} skipped (field-count), of {total} editions."
        )

        logger.info(
            f"Product {product_id} ({code}) phase 1 done: "
            f"{downloaded} downloaded, {skipped_existing} already present, "
            f"{skipped_badschema} skipped (field-count)."
        )

        _log_payload_snapshot(
            code, product_id, measured, total_response_bytes,
            max_response_bytes, max_response_edition, response_rows,
        )
    finally:
        time.sleep(5)  # let Fluent Bit flush logs before the pod exits


# ─── PHASE 2: load all editions from GCS → main BigQuery table (Option B) ────

def _resolve_schema_path(code):
    """Resolve {code}.yaml inside SCHEMAS_DIR, guarding against path traversal.

    `code` comes from BACKFILL_PRODUCT_CONFIG (controlled), but we resolve and
    confirm the file sits directly in SCHEMAS_DIR — parity with the monthly
    operators and defence in depth.
    """
    return _safe_join(SCHEMAS_DIR, f"{code}.yaml")


def _load_yaml_fields(code):
    """Load the ordered business-column field list from a product's YAML baseline."""
    with _safe_open(_resolve_schema_path(code), encoding="utf-8") as f:
        return yaml.safe_load(f).get("fields", [])


def _build_bq_schema(code):
    """Build the EXTERNAL-table read schema for the CAP data CSV's business columns.

    Read from the YAML baseline (the same contract the daily DAG validates
    against). This describes ONLY the columns physically present in the headerless
    data CSV — it excludes cap_date / load_date, which are added in the INSERT.

    NOTE: DateTime fields are read as STRING here (raw `YYYY/MM/DD` text). The
    external-table CSV reader has no `date_format` option (unlike the monthly load
    job), so the text → DATE conversion happens in the INSERT via PARSE_DATE — see
    _build_insert_select().
    """
    schema = []
    for field in _load_yaml_fields(code):
        bq_type = TYPE_MAPPING.get(field["type"])
        if bq_type is None:
            raise ce.SchemaValidationException(
                f"{code}: no BQ type mapping for YAML type '{field['type']}' (field {field['name']})"
            )
        schema.append(bigquery.SchemaField(field["name"], bq_type, mode="NULLABLE"))
    return schema


def _build_insert_select(code):
    """Build the INSERT…SELECT body that maps the external CSV → the main table.

    Two transforms, both derived from the YAML so there's no per-column upkeep
    (mirrors staging_to_main_operator, plus the date parse the backfill needs
    because it reads via an external table rather than a load job):

      * String   columns → IFNULL(col, '')                        NULL → '' (blank)
      * DateTime columns → PARSE_DATE('%Y/%m/%d', NULLIF(col, '')) text → DATE,
                           empty → NULL (matches the monthly load behaviour).
                           STRICT PARSE_DATE: a non-YYYY/MM/DD value fails the load
                           rather than silently altering CAP data.

    Numeric / Boolean columns pass through unchanged. `* EXCEPT(edition_date)
    REPLACE(...)` keeps the main table's column order; the Hive `edition_date`
    becomes `cap_date` and `@load_date` is stamped as the run timestamp.
    """
    replacements = []
    for field in _load_yaml_fields(code):
        name = field["name"]
        ftype = field["type"]
        if ftype == "String":
            replacements.append(f"IFNULL({name}, '') AS {name}")
        elif ftype == "DateTime":
            replacements.append(f"PARSE_DATE('%Y/%m/%d', NULLIF({name}, '')) AS {name}")

    replace_clause = f" REPLACE({', '.join(replacements)})" if replacements else ""
    return (
        f"SELECT * EXCEPT(edition_date){replace_clause}, "
        f"edition_date AS cap_date, @load_date AS load_date"
    )


def gcs_historic_to_bq(product_id):
    """Load every staged historic edition for one product straight into its main
    BigQuery table — no staging table (Option B).

    A single BigQuery query job:
      1. Reads the GCS data files through a TEMPORARY EXTERNAL TABLE. Nothing is
         materialised — BigQuery reads the CSVs live for the duration of the query.
         The business-column schema comes from the YAML baseline; Hive partitioning
         (AUTO) adds the partition column `edition_date` (DATE) from the folder path
         (`.../edition_date=YYYY-MM-DD/...`).
      2. TRUNCATEs the main table, then INSERTs every row, deriving the two columns
         that are not in the CSV:
            * cap_date  = edition_date (from the Hive path)
            * load_date = @load_date  (run timestamp)

    The INSERT uses `SELECT * EXCEPT(edition_date) REPLACE(...)` to (a) blank NULL
    String columns to '', and (b) PARSE_DATE the DateTime columns (read as raw
    text) into real DATE columns — then appends `edition_date AS cap_date` and
    `@load_date AS load_date`, preserving the main table's column order.

    TRUNCATE is safe + intentional: the backfill runs BEFORE any monthly DAG run,
    so there is no monthly data to preserve, and it makes a re-trigger fully
    idempotent (clear + reload the whole product table).
    """
    product_id = _sanitize_id(product_id)
    cfg = BACKFILL_PRODUCT_CONFIG.get(product_id)
    if not cfg:
        raise ce.InputValidationException(f"Product {product_id} is not configured for backfill")
    code = cfg["code"]

    source_prefix = f"gs://{BUCKET}/{GCS_DATA_PREFIX}/{product_id}/"
    source_uri = f"{source_prefix}*"
    main_table = f"{PROJECT_ID}.{MAIN_DATASET}.{cfg['bq_table']}"
    load_date = datetime.now()
    ext_alias = "cap_backfill_ext"  # name used to reference the temp external table in SQL

    try:
        # ── Guard: make sure Phase 1 actually staged data for this product ───
        bucket = _gcs_bucket()
        staged = list(bucket.list_blobs(prefix=f"{GCS_DATA_PREFIX}/{product_id}/"))
        if not staged:
            raise ce.GCSUploadException(
                f"No staged editions under {source_prefix}; run phase 1 first."
            )
        # Count the distinct edition_date partitions we are about to load.
        edition_dates = {
            blob.name.split("edition_date=")[1].split("/")[0]
            for blob in staged if "edition_date=" in blob.name
        }
        logger.info(
            f"{code} (product {product_id}) phase 2 starting: loading "
            f"{len(edition_dates)} edition(s) from {source_uri} into {main_table} "
            f"(TRUNCATE + INSERT, load_date={load_date:%Y-%m-%d %H:%M:%S})."
        )

        # ── Define the TEMPORARY external table over the GCS data files ──────
        # Lives only for this query job (passed via table_definitions); no object
        # is created in the dataset, nothing to clean up afterwards.
        external = bigquery.ExternalConfig(bigquery.ExternalSourceFormat.CSV)
        external.source_uris = [source_uri]
        external.schema = _build_bq_schema(code)          # business cols; DateTime read as STRING (see helper)
        external.options.field_delimiter = ","
        external.options.skip_leading_rows = 0            # CAP data CSVs are headerless
        hive_opts = bigquery.HivePartitioningOptions()
        hive_opts.mode = "AUTO"                           # infers edition_date (DATE) from path
        hive_opts.source_uri_prefix = source_prefix
        external.hive_partitioning = hive_opts

        # ── One multi-statement script: clear then load GCS → main ──────────
        # The SELECT blanks NULL String columns ('') and parses DateTime columns
        # to DATE (YYYY/MM/DD), matching the main-table DDL + downstream rules.
        select_clause = _build_insert_select(code)
        query = f"""
            TRUNCATE TABLE `{main_table}`;
            INSERT INTO `{main_table}`
            {select_clause}
            FROM `{ext_alias}`;
        """
        job_config = bigquery.QueryJobConfig(
            table_definitions={ext_alias: external},
            query_parameters=[
                bigquery.ScalarQueryParameter("load_date", "DATETIME", load_date),
            ],
        )

        hook = BigQueryHook()
        client = hook.get_client(project_id=PROJECT_ID)
        query_job = client.query(query, job_config=job_config)
        logger.info(
            f"{code} (product {product_id}): submitted BQ job {query_job.job_id} — waiting..."
        )
        query_job.result()  # block until the whole script completes

        # A multi-statement script's parent job does not expose
        # num_dml_affected_rows, so confirm the load with an explicit count.
        # The table was just TRUNCATEd then reloaded, so COUNT(*) == rows loaded
        # and COUNT(DISTINCT cap_date) == editions actually present.
        # NB: `row_count`, not `rows` — ROWS is a reserved keyword in BigQuery.
        count_row = next(iter(client.query(
            f"SELECT COUNT(*) AS row_count, COUNT(DISTINCT cap_date) AS editions "
            f"FROM `{main_table}`"
        ).result()))
        logger.info(
            f"{code} (product {product_id}) phase 2 DONE — {count_row['row_count']:,} row(s) "
            f"across {count_row['editions']} edition(s) now in {main_table} "
            f"(expected {len(edition_dates)} edition(s) from GCS)."
        )
        if count_row["editions"] != len(edition_dates):
            logger.warning(
                f"{code} (product {product_id}): edition count mismatch — "
                f"{count_row['editions']} in BQ vs {len(edition_dates)} staged in GCS."
            )
    except ce.BaseCAPException:
        # Already a typed, meaningful error — let it propagate as-is.
        raise
    except Exception as e:
        raise ce.BQLoadJobException(
            f"Phase 2 load failed for {code} (product {product_id}): {e}"
        ) from e
    finally:
        time.sleep(5)  # let Fluent Bit flush logs before the pod exits
