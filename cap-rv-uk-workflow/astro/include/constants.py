import os

AUTH_TOKEN_ACQUIRE_ERROR = '1000'
SOAP_REQUEST_ERROR = '2000'
XML_PARSE_ERROR = '3000'
ZIP_WRITE_ERROR = '3001'
ZIP_EXTRACT_ERROR = '3002'
INPUT_VALIDATION_ERROR = '4000'
PATH_TRAVERSAL_ERROR = '4001'
SCHEMA_VALIDATION_ERROR = '5000'
ROW_COUNT_VALIDATION_ERROR = '5001'
FILE_FILTER_ERROR = '6000'
GCS_UPLOAD_ERROR = '7000'
BQ_JOB_PARAMS_ERROR = '8000'
BQ_LOAD_JOB_ERROR = '8001'
GCS_CLEANUP_ERROR = '9000'
GCS_CLEANUP_NO_CAP_DATE_ERROR = '9001'
NO_NEW_DATA_ERROR = '9002'
SCHEDULE_REFRESH_ERROR = '9003'
TASK_TIMEOUT_ERROR = '9500'
UNKNOWN_ERROR = '9999'

# ─── SHARED PATH CONSTANTS ────────────────────────────────────────────────────
SCHEMAS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schemas")
METADATA_CAPDATE_PATH = "metadata/current_capdate.txt"

# ─── VALIDATE TASK RESULT FLAGS ────────────────────────────────────────────────
VALIDATE_NO_NEW_DATA = "no_new_data"

# ─── PRODUCT ID → CODE PREFIX MAPPING ─────────────────────────────────────────
# Each product ZIP contains multiple CSVs, but only ONE primary data file per
# product gets loaded to BigQuery. This map tells us which CSV code prefix
# to look for when validating/filtering.
PRODUCT_CODE_MAP = {
    "1198": "CDEVAL",   # Car Codes & Descriptions
    "1200": "LDEVAL",   # LCV Codes & Descriptions
    "1202": "LPRVAL",   # Red Book LCV
    "1204": "CPRRVN",   # Car New Gold Book
    "1206": "LPRRVN",   # LCV New Monitor
    "1242": "CPRRVU",   # Car Used Gold Book Platinum+
    "1324": "CPRVAL",   # Black Book
    "1359": "LPRRVU",   # LCV Used Monitor
}

# ─── CAP FIELD TYPE → BIGQUERY TYPE MAPPING ───────────────────────────────────
# Used by the staging loader. CAP delivers DateTime fields as date-only values
# (YYYY/MM/DD), so they are loaded as DATE using the load job's date_format option.
TYPE_MAPPING = {
    "String": "STRING",
    "Int32": "INT64",
    "Decimal": "FLOAT64",
    "DateTime": "DATE",
    "Boolean": "BOOL",
}

# ─── PRODUCT ID → BQ STAGING TABLE CONFIG ─────────────────────────────────────
PRODUCT_CONFIG = {
    "1198": {"code": "CDEVAL", "bq_table": "car_codes_description_CDEVAL"},
    "1200": {"code": "LDEVAL", "bq_table": "lcv_codes_description_LDEVAL"},
    "1202": {"code": "LPRVAL", "bq_table": "lcv_red_book_LPRVAL"},
    "1204": {"code": "CPRRVN", "bq_table": "car_new_gold_book_CPRRVN"},
    "1206": {"code": "LPRRVN", "bq_table": "lcv_new_monitor_LPRRVN"},
    "1242": {"code": "CPRRVU", "bq_table": "car_used_gold_book_CPRRVU"},
    "1324": {"code": "CPRVAL", "bq_table": "car_black_book_CPRVAL"},
    "1359": {"code": "LPRRVU", "bq_table": "lcv_used_monitor_LPRRVU"},
}

# Task states that mean a unit of work did not complete successfully.
FAILED_STATES = {"failed", "upstream_failed"}

# Tasks that push an "error" XCom on failure, and whether they are mapped (x8).
ERROR_SOURCES = (
    ("validate_new_data", False),
    ("cap_to_gcs", True),
    ("gcs_to_bq_staging", True),
    ("staging_to_main", False),
    ("cleanup_gcs_on_failure", False),
)

# Human-readable book names per product id (used in notification emails).
PRODUCT_NAMES = {
    "1198": "Car Codes & Descriptions",
    "1200": "LCV Codes & Descriptions",
    "1202": "Red Book LCV",
    "1204": "Car New Gold Book",
    "1206": "LCV New Monitor",
    "1242": "Car Used Gold Book Platinum+",
    "1324": "Black Book",
    "1359": "LCV Used Monitor",
}

# Maps each pipeline stage to a friendly label for the failure email so ops can
# see at a glance WHICH operation failed (data retrieval, GCS upload, etc.).
TASK_STAGE_LABELS = {
    "cap_to_gcs": "Data retrieval / GCS upload",
    "gcs_to_bq_staging": "BigQuery staging load",
    "staging_to_main": "Staging \u2192 main promotion",
    "cleanup_gcs_on_failure": "GCS cleanup",
}

# ─── NOTIFICATION EMAIL CONSTANTS ─────────────────────────────────────────────
# Shared detail-row labels + footer so the summary emails (success / failure /
# no-data) stay worded consistently in one place.
DETAIL_LABEL_RUN_ID = "Run ID"
DETAIL_LABEL_CAP_DATE = "CAP date"
EMAIL_FOOTER = "Automated completion summary."

# DataPower response-size reporting thresholds (used in the success email's
# per-product size table).
DATAPOWER_RESPONSE_LIMIT_KB = 25_600   # 25,600 KB confirmed by DataPower team
DATAPOWER_RED_THRESHOLD_PCT = 90       # >= this % of the limit -> red
DATAPOWER_YELLOW_THRESHOLD_PCT = 80    # >= this % of the limit -> yellow
