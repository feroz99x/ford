"""Unit tests for include.exceptions.

Verify each exception carries the right error code, renders the
``[code] message`` string, and honours the custom-message override, plus the
PathTraversalException inheritance contract.
"""
import pytest

from include import constants
from include import exceptions as ce


# (exception class, expected error code) pairs.
EXCEPTION_CODE_CASES = [
    (ce.AuthTokenAcquireException, constants.AUTH_TOKEN_ACQUIRE_ERROR),
    (ce.SoapRequestException, constants.SOAP_REQUEST_ERROR),
    (ce.XMLParseException, constants.XML_PARSE_ERROR),
    (ce.ZipWriteException, constants.ZIP_WRITE_ERROR),
    (ce.ZipExtractException, constants.ZIP_EXTRACT_ERROR),
    (ce.InputValidationException, constants.INPUT_VALIDATION_ERROR),
    (ce.PathTraversalException, constants.PATH_TRAVERSAL_ERROR),
    (ce.SchemaValidationException, constants.SCHEMA_VALIDATION_ERROR),
    (ce.RowCountValidationException, constants.ROW_COUNT_VALIDATION_ERROR),
    (ce.FileFilterException, constants.FILE_FILTER_ERROR),
    (ce.GCSUploadException, constants.GCS_UPLOAD_ERROR),
    (ce.BQJobParamsException, constants.BQ_JOB_PARAMS_ERROR),
    (ce.BQLoadJobException, constants.BQ_LOAD_JOB_ERROR),
    (ce.GCSCleanupException, constants.GCS_CLEANUP_ERROR),
    (ce.GCSCleanupNoCapDateException, constants.GCS_CLEANUP_NO_CAP_DATE_ERROR),
    (ce.NoNewDataException, constants.NO_NEW_DATA_ERROR),
    (ce.ScheduleRefreshException, constants.SCHEDULE_REFRESH_ERROR),
]


@pytest.mark.parametrize("exc_cls, expected_code", EXCEPTION_CODE_CASES)
def test_exception_carries_expected_error_code(exc_cls, expected_code):
    assert exc_cls.error_code == expected_code


@pytest.mark.parametrize("exc_cls, expected_code", EXCEPTION_CODE_CASES)
def test_default_str_uses_code_and_default_message(exc_cls, expected_code):
    exc = exc_cls()
    assert str(exc) == f"[{expected_code}] {exc_cls.error_message}"


@pytest.mark.parametrize("exc_cls, expected_code", EXCEPTION_CODE_CASES)
def test_custom_message_override_is_rendered(exc_cls, expected_code):
    exc = exc_cls("boom")
    assert str(exc) == f"[{expected_code}] boom"
    assert exc.error_message == "boom"


@pytest.mark.parametrize("exc_cls, _code", EXCEPTION_CODE_CASES)
def test_all_exceptions_derive_from_base(exc_cls, _code):
    assert issubclass(exc_cls, ce.BaseCAPException)
    assert isinstance(exc_cls(), Exception)


def test_base_exception_defaults():
    exc = ce.BaseCAPException()
    assert exc.error_code == "UNKNOWN_ERROR"
    assert str(exc) == "[UNKNOWN_ERROR] An unknown error occurred"


def test_path_traversal_is_a_specialised_input_validation_error():
    """Existing InputValidationException handlers must still catch traversal, but
    the code differs so blocked traversal is distinguishable in logs."""
    exc = ce.PathTraversalException()
    assert isinstance(exc, ce.InputValidationException)
    assert exc.error_code != ce.InputValidationException.error_code
