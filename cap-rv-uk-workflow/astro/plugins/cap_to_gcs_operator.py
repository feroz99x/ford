import base64
import csv
import os
import re
import tempfile
import time
import zipfile
from airflow.sdk import Variable, get_current_context
from airflow.sdk.exceptions import AirflowFailException, AirflowTaskTimeout
from google.cloud import storage
import json
import yaml
from datetime import datetime
from include import exceptions as ce
from include.constants import PRODUCT_CODE_MAP, SCHEMAS_DIR, TASK_TIMEOUT_ERROR, UNKNOWN_ERROR
from include.path_utils import (
    sanitize_id as _sanitize_id,
    sanitize_filename as _sanitize_filename,
    safe_join as _safe_join,
    safe_open as _safe_open,
    safe_listdir as _safe_listdir,
)
from include.xml_utils import parse_xml
from include.cap_api import (
    acquire_auth_token,
    soap_request,
    credentials,
    NAMESPACE_FILE,
)
from include.logging_config import get_logger

logger = get_logger(__name__)

# Base scratch dir for per-run download + extraction (ephemeral pod storage).
# Derived from the OS temp location (respects $TMPDIR) rather than a hard-coded
# world-writable /tmp path.
TMP_BASE_DIR = os.path.join(tempfile.gettempdir(), "cap_downloads")

def _extract_cap_date(filename):
    """Extract load date from API filename (e.g. '20260601-BlackBook-CSV.zip' -> '2026-06-01')."""
    filename = _sanitize_filename(filename)
    date_str = filename.split("-")[0]
    if len(date_str) == 8 and date_str.isdigit():
        cap_date = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
    else:
        cap_date = datetime.now().strftime("%Y-%m-%d")
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', cap_date):
        raise ce.InputValidationException(f"Invalid cap_date format: {cap_date}")
    return cap_date

def _get_zip_path(product_id, cap_date):
    raw_dir = _safe_join(TMP_BASE_DIR, cap_date, "raw")
    os.makedirs(raw_dir, exist_ok=True)
    return _safe_join(TMP_BASE_DIR, cap_date, "raw", f"{product_id}.zip")

def write_parsed_zip_file_to_local(response, product_id):
        """Parse the SOAP XML response, extract the base64 ZIP content, and save it locally."""
        product_id = _sanitize_id(product_id)

        root = parse_xml(response.content, "SOAP XML response")

        # File element always uses NAMESPACE_FILE (with trailing slash)
        file_elem = root.find(f".//{{{NAMESPACE_FILE}}}File")
        if file_elem is None:
            raise ce.XMLParseException(f"Failed extracting file from SOAP response (no File element): {response.text[:500]}")

        # Extract load date from the API-provided filename
        api_filename = file_elem.findtext(f"{{{NAMESPACE_FILE}}}Name") or ""
        cap_date = _extract_cap_date(api_filename)
        logger.info(f"API filename: {api_filename} -> cap_date: {cap_date}")

        # Each Chunk is independently base64-encoded — decode and concatenate
        chunks = file_elem.findall(f"{{{NAMESPACE_FILE}}}Chunk")
        if not chunks:
            raise ce.XMLParseException(f"Failed extracting data chunks from SOAP response (no Chunk elements): {response.text[:500]}")
        zip_content = b"".join(base64.b64decode(chunk.text) for chunk in chunks if chunk.text)

        try:
            zip_path = _get_zip_path(product_id, cap_date)
            with _safe_open(zip_path, mode="wb") as f:
                f.write(zip_content)
        except OSError as e:
            raise ce.ZipWriteException(f"Failed writing downloaded ZIP to disk at {zip_path}: {e}")

        logger.info(f"Saved ZIP file to: {zip_path} ({len(zip_content):,} bytes)")
        return zip_path, cap_date

def extract_zip_file(product_id, cap_date):
        """Extract the contents of a ZIP file to the specified directory."""
        product_id = _sanitize_id(product_id)
        zip_path = _get_zip_path(product_id, cap_date)
        extracted_dir = _safe_join(TMP_BASE_DIR, cap_date, "extracted")
        os.makedirs(extracted_dir, exist_ok=True)
        try:
            with zipfile.ZipFile(zip_path, "r") as zip_ref:
                zip_ref.extractall(extracted_dir)
        except (zipfile.BadZipFile, OSError) as e:
            raise ce.ZipExtractException(f"Failed extracting ZIP contents from {zip_path}: {e}")
        logger.info(f"Extracted ZIP file to: {extracted_dir}")
        return extracted_dir

def get_files_to_upload(extracted_dir, product_id):
    """Filter extracted files to only those matching the product's table code prefix.
    
    Expected pattern: {CODE}.{Month}.csv, {CODE}.{Month}.schema.csv, {CODE}.{Month}.metadata.csv
    """
    code = PRODUCT_CODE_MAP.get(str(product_id))
    if not code:
        raise ce.InputValidationException(f"No table code mapping for product_id: {product_id}")

    try:
        matched_files = []
        for filename in _safe_listdir(extracted_dir):
            if filename.upper().startswith(code):
                matched_files.append(_safe_join(extracted_dir, filename))
    except ce.InputValidationException:
        raise
    except OSError as e:
        raise ce.FileFilterException(f"Failed filtering extracted files for upload from {extracted_dir}: {e}")

    if not matched_files:
        logger.warning(f"No files matching code '{code}' found in {extracted_dir}")

    logger.info(f"Product {product_id} ({code}): {len(matched_files)} files to upload")
    for f in matched_files:
        logger.info(f"  -> {os.path.basename(f)}")

    return matched_files

def upload_to_gcs(files, product_id, cap_date):
    """Upload filtered files to GCS bucket.
    
    Path structure: <cap_date>/<product_id>/<filename>
    """
    bucket_name = credentials["bucket"]

    try:
        client = storage.Client()
        bucket = client.bucket(bucket_name)
    except Exception as e:
        raise ce.GCSUploadException(f"Failed connecting to GCS bucket '{bucket_name}': {e}")

    for filepath in files:
        filename = os.path.basename(filepath)
        gcs_path = f"{cap_date}/{product_id}/{filename}"
        try:
            blob = bucket.blob(gcs_path)
            blob.upload_from_filename(filepath)
            logger.info(f"Uploaded: gs://{bucket_name}/{gcs_path}")
        except Exception as e:
            raise ce.GCSUploadException(f"Failed uploading {filename} to gs://{bucket_name}/{gcs_path}: {e}")

    logger.info(f"Product {product_id}: {len(files)} files uploaded to GCS.")

# ─── DATA INTEGRITY: HELPER FUNCTIONS ─────────────────────────────────────────

def _load_yaml_baseline(code):
    """Load the static YAML schema baseline for a product code.

    The YAML files are committed to GitHub and baked into the Docker image.
    Each contains the expected field names, types, and metadata for one product.
    Example: CPRRVN.yaml has 306 fields for the Car New Gold Book.
    """
    yaml_path = _safe_join(SCHEMAS_DIR, f"{code}.yaml")
    if not os.path.exists(yaml_path):
        raise ce.SchemaValidationException(
            f"No baseline YAML found for code {code} at {yaml_path}"
        )
    with _safe_open(yaml_path, encoding="utf-8") as f:
        return yaml.safe_load(f)

def _read_schema_csv(path):
    """Read a CAP .schema.csv file from the extracted ZIP.

    These files have a header row (FieldName,FieldType) followed by one row
    per column in the data CSV. The data CSVs themselves are headerless, so
    the schema file is the only source of column names and types.

    Returns a list of dicts: [{"name": "CapCode", "type": "String"}, ...]
    The order matters — it must match the column order in the data CSV.
    """
    fields = []
    with _safe_open(path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row["FieldName"].strip()
            ftype = row["FieldType"].strip()
            if name:
                fields.append({"name": name, "type": ftype})
    return fields

def _read_metadata_csv(path):
    """Read a CAP .metadata.csv file from the extracted ZIP.

    Contains key-value pairs:
      Filename     → e.g. CPRRVN.Jun.csv
      Build date   → e.g. 2026/05/21
      Total Records → e.g. 6286  (used for row count validation)
    """
    metadata = {}
    with _safe_open(path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            metadata[row["Key"].strip()] = row["Value"].strip()
    return metadata

def _count_csv_rows(path):
    """Count non-empty lines in a headerless data CSV.

    CAP data CSVs have no header row — every line is a data record.
    We count lines and compare against "Total Records" from the metadata
    to detect truncated or corrupted downloads.
    """
    count = 0
    with _safe_open(path, encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                count += 1
    return count

# ─── DATA INTEGRITY: MAIN VALIDATION FUNCTION ────────────────────────────────

def _compare_schema_fields(baseline_fields, actual_fields):
    """Positionally compare baseline vs. actual schema fields.

    Order matters because the data CSVs are HEADERLESS — column position IS the
    schema. Returns a list of human-readable error strings (empty if they match).
    """
    errors = []

    # Check total field count first
    if len(baseline_fields) != len(actual_fields):
        errors.append(
            f"Field count mismatch: baseline={len(baseline_fields)}, "
            f"actual={len(actual_fields)}"
        )

    max_len = max(len(baseline_fields), len(actual_fields))
    for i in range(max_len):
        if i >= len(baseline_fields):
            errors.append(
                f"Field [{i}]: NEW field in actual — "
                f"{actual_fields[i]['name']} ({actual_fields[i]['type']})"
            )
        elif i >= len(actual_fields):
            errors.append(
                f"Field [{i}]: MISSING from actual — "
                f"expected {baseline_fields[i]['name']} ({baseline_fields[i]['type']})"
            )
        else:
            b = baseline_fields[i]
            a = actual_fields[i]
            if b["name"] != a["name"]:
                errors.append(
                    f"Field [{i}]: name mismatch — baseline={b['name']}, actual={a['name']}"
                )
            if b["type"] != a["type"]:
                errors.append(
                    f"Field [{i}] ({b['name']}): type mismatch — "
                    f"baseline={b['type']}, actual={a['type']}"
                )
    return errors


def _validate_row_count(code, product_id, schema_csv_path):
    """Check the data CSV line count against metadata "Total Records".

    Derives the metadata and data file paths from the schema filename, e.g.
    CPRRVN.Jun.schema.csv → CPRRVN.Jun.metadata.csv + CPRRVN.Jun.csv.
    Raises RowCountValidationException (retryable) on mismatch. If either file is
    missing, the check is skipped with a warning (parity with prior behavior).
    """
    prefix = os.path.basename(schema_csv_path).replace(".schema.csv", "")
    extracted_dir = os.path.dirname(schema_csv_path)
    metadata_csv_path = _safe_join(extracted_dir, f"{prefix}.metadata.csv")
    data_csv_path = _safe_join(extracted_dir, f"{prefix}.csv")

    if not (os.path.exists(metadata_csv_path) and os.path.exists(data_csv_path)):
        logger.warning(
            f"Skipping row count check for {code} (product {product_id}): "
            f"metadata or data CSV not found"
        )
        return

    metadata = _read_metadata_csv(metadata_csv_path)
    expected_rows = int(metadata.get("Total Records", "0"))
    actual_rows = _count_csv_rows(data_csv_path)

    if expected_rows != actual_rows:
        raise ce.RowCountValidationException(
            f"Row count mismatch for {code} (product {product_id}): "
            f"metadata says {expected_rows:,}, actual CSV has {actual_rows:,}"
        )
    logger.info(
        f"Row count validation PASSED for {code} (product {product_id}): "
        f"{actual_rows:,} rows match metadata"
    )


def validate_schema(product_id, files_to_upload):
    """Validate downloaded data against the static YAML baseline.

    Called after extract_zip_file() and before GCS upload. Uses the file list
    already filtered by get_files_to_upload() to locate schema/metadata/data.

    Performs two independent checks:

      Check 1 — SCHEMA VALIDATION (non-retryable on failure)
        Loads the YAML baseline from include/schemas/{CODE}.yaml.
        Finds the matching {CODE}.{Month}.schema.csv from the filtered file list.
        Compares every field name and type positionally (order matters because
        the data CSVs are headerless — column position IS the schema).
        On mismatch → raises SchemaValidationException.
        This exception is caught in cap_data_ingestion() which disables retries,
        because a schema change from CAP will never self-heal on retry.

      Check 2 — ROW COUNT VALIDATION (retryable on failure)
        Reads "Total Records" from {CODE}.{Month}.metadata.csv.
        Counts actual lines in {CODE}.{Month}.csv.
        On mismatch → raises RowCountValidationException.
        This is retryable because a truncated download might succeed next time.

    If both checks pass, the function returns normally and the pipeline
    proceeds to upload the validated files to GCS.
    """
    product_id = str(product_id)
    code = PRODUCT_CODE_MAP.get(product_id)
    if not code:
        raise ce.SchemaValidationException(f"Unknown product_id: {product_id}")

    # Step 1: Load the expected schema from the YAML baseline.
    # These YAML files are baked into the Docker image and only change when
    # the team explicitly accepts a schema change from CAP HPI.
    baseline = _load_yaml_baseline(code)
    baseline_fields = baseline["fields"]

    # Step 2: Find the .schema.csv from the already-filtered file list.
    # get_files_to_upload() already scanned the extracted dir for files
    # matching this product's code prefix — reuse that result.
    schema_matches = [f for f in files_to_upload if f.endswith(".schema.csv")]
    if not schema_matches:
        raise ce.SchemaValidationException(
            f"No schema CSV found for {code} in filtered files"
        )
    schema_csv_path = schema_matches[0]

    # Step 3: Compare fields positionally — baseline vs. actual.
    # Order matters because the data CSVs are HEADERLESS. If CAP reorders,
    # adds, removes, or retypes a column, we catch it here.
    actual_fields = _read_schema_csv(schema_csv_path)
    errors = _compare_schema_fields(baseline_fields, actual_fields)

    # If any schema errors were found, fail with a detailed message.
    # SchemaValidationException is non-retryable — see cap_data_ingestion().
    if errors:
        detail = "; ".join(errors)
        raise ce.SchemaValidationException(
            f"Schema mismatch for {code} (product {product_id}): {detail}"
        )

    logger.info(
        f"Schema validation PASSED for {code} (product {product_id}): "
        f"{len(actual_fields)} fields match baseline"
    )

    # Step 4: Row count validation.
    _validate_row_count(code, product_id, schema_csv_path)

# ─── MAIN INGESTION FUNCTION (called by each mapped task instance) ────────────

def cap_data_ingestion(product_id):
    """Download, extract, and validate a single CAP product.

    This function is the python_callable for the PythonOperator mapped over
    all 8 product IDs. Each mapped task instance runs this independently.

    Flow:
      1. Acquire Entra ID auth token
      2. SOAP request to Stream_LatestPackage → XML response with base64 ZIP
      3. Parse XML, decode chunks, write ZIP to ephemeral disk
      4. Extract ZIP contents to ephemeral disk
      5. DATA INTEGRITY: validate schema + row count against static baselines
      6. (future) Upload validated files to GCS

    Error handling:
      - SchemaValidationException → non-retryable (disables Airflow retries)
      - RowCountValidationException → retryable (default 3 retries apply)
      - All other exceptions → retryable (network issues, auth failures, etc.)
    """
    try:
        logger.info(f"Starting ingestion for product_id: {product_id}")
        auth_token = acquire_auth_token()
        logger.info(f"Downloading product_id: {product_id} (this may take several minutes)...")

        response = soap_request(auth_token, "Stream_LatestPackage", params={"ProductID": product_id})

        # Size of the raw DataPower SOAP payload — monitored so the Data Power
        # team can be alerted before it exceeds the gateway-safe limit.
        response_size_bytes = len(response.content)
        logger.debug(f"Product {product_id}: DataPower response size = {response_size_bytes:,} bytes")

        zip_file_path, cap_date = write_parsed_zip_file_to_local(response, product_id)
        logger.info(f"Product: {product_id} downloaded successfully. ZIP file saved at: {zip_file_path} (cap_date: {cap_date})")

        extract_zip_file(product_id, cap_date)
        logger.info(f"Product: {product_id} extracted successfully.")

        # Filter to only the 3 relevant files per product code
        extracted_dir = _safe_join(TMP_BASE_DIR, cap_date, "extracted")
        files_to_upload = get_files_to_upload(extracted_dir, product_id)

        # Data Integrity Check
        validate_schema(product_id, files_to_upload)
        logger.info(f"Product: {product_id} data integrity checks passed.")

        # Upload filtered files to GCS
        upload_to_gcs(files_to_upload, product_id, cap_date)

        context = get_current_context()
        # Push the response size so the success email can report per-product
        # payload sizes and flag any product over the DataPower alert threshold.
        context["ti"].xcom_push(key="response_size", value={
            "product_id": product_id,
            "bytes": response_size_bytes,
        })
        # Clear any stale error XCom from a prior failed/timed-out attempt that
        # has now recovered, so a failure elsewhere won't mis-list this product.
        context["ti"].xcom_push(key="error", value=None)
        logger.info(f"Product: {product_id} ingestion complete (cap_date={cap_date}).")

    except ce.BaseCAPException as e:
        # Known CAP exceptions — error_code and error_message are already set
        logger.error(f"Product {product_id}: ingestion failed: [{e.error_code}] {e.error_message}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "product_id": product_id,
            "error_code": e.error_code,
            "error_message": e.error_message,
            "error_stack_trace": str(e),
        })
        # Schema mismatch will never self-heal on retry — fail immediately
        if isinstance(e, ce.SchemaValidationException):
            raise AirflowFailException(str(e)) from e
        raise
    except AirflowTaskTimeout as e:
        # execution_timeout exceeded — retryable, but record a specific reason.
        logger.error(f"Product {product_id}: ingestion timed out (execution_timeout exceeded): {e}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "product_id": product_id,
            "error_code": TASK_TIMEOUT_ERROR,
            "error_message": f"Task exceeded execution_timeout: {e}",
            "error_stack_trace": str(e),
        })
        raise
    except Exception as e:
        # Unexpected errors — no error_code available
        logger.error(f"Product {product_id}: ingestion failed with unexpected error: {e}")
        context = get_current_context()
        context["ti"].xcom_push(key="error", value={
            "product_id": product_id,
            "error_code": UNKNOWN_ERROR,
            "error_message": f"An unexpected error occurred: {e}",
            "error_stack_trace": str(e),
        })
        raise
    finally:
        # Allow Fluent Bit to collect final log lines before pod exits
        time.sleep(5)
