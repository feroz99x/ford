"""Residual Forecast — custom exceptions.

Mirrors the ``error_code`` / ``error_message`` shape of the CAP-ingestion
exceptions (see ``include/exceptions.py``) so the same failure-reporting and
email conventions apply, but kept in a separate module + code range (RF-*) so
the two pipelines' error catalogues don't collide.
"""


class BaseResidualForecastException(Exception):
    """Base class for Residual Forecast pipeline errors."""

    error_code = "RF-9999"
    error_message = "An unknown Residual Forecast error occurred"

    def __init__(self, message=None):
        self.error_message = message or self.error_message
        super().__init__(f"[{self.error_code}] {self.error_message}")

    def __str__(self):
        return f"[{self.error_code}] {self.error_message}"


class MissingInputFileException(BaseResidualForecastException):
    """One or more required input files were not found in GCS.

    Non-retryable: a missing monthly file will not appear on retry — someone has
    to upload it. Raised by the Step-1 read/validate task.
    """

    error_code = "RF-1000"
    error_message = "Required input file(s) missing from GCS"


class InputFileReadException(BaseResidualForecastException):
    """A required input file was found but could not be read/parsed.

    Retryable-ish: a partial upload might read cleanly next time, but a genuinely
    corrupt or wrong-format file will not.
    """

    error_code = "RF-1001"
    error_message = "Failed to read/parse an input file"


class InputConfigException(BaseResidualForecastException):
    """The requested configuration was invalid (e.g. unknown vehicle type)."""

    error_code = "RF-4000"
    error_message = "Invalid Residual Forecast input configuration"
