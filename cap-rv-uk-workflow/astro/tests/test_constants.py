"""Unit tests for include.constants.

These assert the internal consistency of the product / type / error-code maps
that the whole pipeline relies on. They import no Airflow / GCP dependencies.
"""
import os

from include import constants


def test_product_maps_share_the_same_product_ids():
    """PRODUCT_CODE_MAP, PRODUCT_CONFIG and PRODUCT_NAMES must cover the same 8 ids."""
    assert set(constants.PRODUCT_CODE_MAP) == set(constants.PRODUCT_CONFIG)
    assert set(constants.PRODUCT_CODE_MAP) == set(constants.PRODUCT_NAMES)
    assert len(constants.PRODUCT_CODE_MAP) == 8


def test_product_config_code_matches_code_map():
    """The code prefix in PRODUCT_CONFIG must agree with PRODUCT_CODE_MAP for every id."""
    for product_id, code in constants.PRODUCT_CODE_MAP.items():
        assert constants.PRODUCT_CONFIG[product_id]["code"] == code


def test_product_config_bq_tables_are_unique_and_carry_code_suffix():
    """Each product maps to a distinct BQ table whose name ends in its code prefix."""
    tables = [cfg["bq_table"] for cfg in constants.PRODUCT_CONFIG.values()]
    assert len(tables) == len(set(tables))
    for product_id, cfg in constants.PRODUCT_CONFIG.items():
        assert cfg["bq_table"].endswith(cfg["code"])


def test_type_mapping_covers_expected_cap_types():
    """CAP field types must map to the expected BigQuery types (DateTime -> DATE)."""
    assert constants.TYPE_MAPPING == {
        "String": "STRING",
        "Int32": "INT64",
        "Decimal": "FLOAT64",
        "DateTime": "DATE",
        "Boolean": "BOOL",
    }


def test_error_codes_are_unique_string_constants():
    """Every declared error code is a distinct string (used verbatim in emails/XComs)."""
    codes = [
        constants.AUTH_TOKEN_ACQUIRE_ERROR,
        constants.SOAP_REQUEST_ERROR,
        constants.XML_PARSE_ERROR,
        constants.ZIP_WRITE_ERROR,
        constants.ZIP_EXTRACT_ERROR,
        constants.INPUT_VALIDATION_ERROR,
        constants.PATH_TRAVERSAL_ERROR,
        constants.SCHEMA_VALIDATION_ERROR,
        constants.ROW_COUNT_VALIDATION_ERROR,
        constants.FILE_FILTER_ERROR,
        constants.GCS_UPLOAD_ERROR,
        constants.BQ_JOB_PARAMS_ERROR,
        constants.BQ_LOAD_JOB_ERROR,
        constants.GCS_CLEANUP_ERROR,
        constants.GCS_CLEANUP_NO_CAP_DATE_ERROR,
        constants.NO_NEW_DATA_ERROR,
        constants.SCHEDULE_REFRESH_ERROR,
        constants.TASK_TIMEOUT_ERROR,
        constants.UNKNOWN_ERROR,
    ]
    assert all(isinstance(code, str) for code in codes)
    assert len(codes) == len(set(codes))


def test_schemas_dir_points_at_include_schemas_folder():
    assert constants.SCHEMAS_DIR.endswith(os.path.join("include", "schemas"))


def test_error_sources_flag_mapped_tasks_correctly():
    """cap_to_gcs and gcs_to_bq_staging are the mapped (x8) error sources."""
    mapped = {name for name, is_mapped in constants.ERROR_SOURCES if is_mapped}
    assert mapped == {"cap_to_gcs", "gcs_to_bq_staging"}


def test_task_stage_labels_cover_the_error_source_tasks():
    """Every stage label refers to a known error-source task."""
    error_source_names = {name for name, _ in constants.ERROR_SOURCES}
    assert set(constants.TASK_STAGE_LABELS).issubset(error_source_names)
