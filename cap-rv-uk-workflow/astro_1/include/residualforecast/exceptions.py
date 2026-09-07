class ResidualForecastError(Exception):
    error_code = "RF-9999"

    def __init__(self, message, error_code=None):
        self.error_code = error_code or self.error_code
        self.error_message = message
        super().__init__(f"[{self.error_code}] {message}")


class MissingInputFileError(ResidualForecastError):
    error_code = "RF-1000"


class InputReadError(ResidualForecastError):
    error_code = "RF-1001"


class OutputWriteError(ResidualForecastError):
    error_code = "RF-1002"


class StageInputError(ResidualForecastError):
    error_code = "RF-1003"
