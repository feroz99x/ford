from include import constants

class BaseCAPException(Exception):
    """Base exception for CAP-related errors."""
    error_code = "UNKNOWN_ERROR"
    error_message = "An unknown error occurred"

    def __init__(self, message=None):
        self.error_message = message or self.error_message
        super().__init__(f"[{self.error_code}] {self.error_message}")
    
    def __str__(self):
        return f"[{self.error_code}] {self.error_message}"


class AuthTokenAcquireException(BaseCAPException):
    """Exception for authentication failures."""
    error_code = constants.AUTH_TOKEN_ACQUIRE_ERROR
    error_message = "An Error Occured while acquiring authentication token"


class SoapRequestException(BaseCAPException):
    """Exception for SOAP request failures (HTTP errors, timeouts)."""
    error_code = constants.SOAP_REQUEST_ERROR
    error_message = "SOAP request failed"


class XMLParseException(BaseCAPException):
    """Exception for XML response parsing failures (missing elements, bad structure)."""
    error_code = constants.XML_PARSE_ERROR
    error_message = "Failed to parse XML response"


class ZipWriteException(BaseCAPException):
    """Exception for failures writing ZIP file to disk."""
    error_code = constants.ZIP_WRITE_ERROR
    error_message = "Failed to write ZIP file to local storage"


class ZipExtractException(BaseCAPException):
    """Exception for failures extracting ZIP contents."""
    error_code = constants.ZIP_EXTRACT_ERROR
    error_message = "Failed to extract ZIP file"


class InputValidationException(BaseCAPException):
    """Exception for input validation failures (invalid IDs, path traversal, unsafe values)."""
    error_code = constants.INPUT_VALIDATION_ERROR
    error_message = "Input validation failed"


class PathTraversalException(InputValidationException):
    """Raised when a resolved path escapes its allowed base directory (CWE-22/CWE-73).

    Subclasses InputValidationException so existing handlers still catch it, but
    carries its own error code so blocked traversal attempts are distinguishable
    in logs/alerts from ordinary bad-input validation.
    """
    error_code = constants.PATH_TRAVERSAL_ERROR
    error_message = "Path traversal attempt blocked"


class SchemaValidationException(BaseCAPException):
    """Exception for schema mismatches — non-retryable (schema won't fix itself on retry)."""
    error_code = constants.SCHEMA_VALIDATION_ERROR
    error_message = "Schema validation failed"


class RowCountValidationException(BaseCAPException):
    """Exception for row count mismatches between metadata and actual data CSV."""
    error_code = constants.ROW_COUNT_VALIDATION_ERROR
    error_message = "Row count validation failed"


class FileFilterException(BaseCAPException):
    """Exception for failures filtering extracted files for upload."""
    error_code = constants.FILE_FILTER_ERROR
    error_message = "Failed to filter files for upload"


class GCSUploadException(BaseCAPException):
    """Exception for failures uploading files to Google Cloud Storage."""
    error_code = constants.GCS_UPLOAD_ERROR
    error_message = "Failed to upload files to GCS"


class BQJobParamsException(BaseCAPException):
    """Exception for failures building BQ load job parameters (schema, source path, config)."""
    error_code = constants.BQ_JOB_PARAMS_ERROR
    error_message = "Failed to build BQ job parameters"


class BQLoadJobException(BaseCAPException):
    """Exception for BigQuery load job execution failures (permissions, data format, timeout)."""
    error_code = constants.BQ_LOAD_JOB_ERROR
    error_message = "BigQuery load job failed"


class GCSCleanupException(BaseCAPException):
    """Exception for GCS cleanup failures (deletion errors, bucket access issues)."""
    error_code = constants.GCS_CLEANUP_ERROR
    error_message = "GCS cleanup failed"


class GCSCleanupNoCapDateException(BaseCAPException):
    """Exception when no cap_date is found in XCom during cleanup (all tasks failed before upload)."""
    error_code = constants.GCS_CLEANUP_NO_CAP_DATE_ERROR
    error_message = "No cap_date found in XCom — cannot determine which GCS files to clean up"


class NoNewDataException(BaseCAPException):
    """Exception when CAP has not published new data on the expected publish date."""
    error_code = constants.NO_NEW_DATA_ERROR
    error_message = "CAP has not published new data — latest API date matches current cap_date"


class ScheduleRefreshException(BaseCAPException):
    """Exception when the schedule refresh API call fails or returns no dates."""
    error_code = constants.SCHEDULE_REFRESH_ERROR
    error_message = "Failed to refresh CAP publish schedule from API"

