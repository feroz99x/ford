"""Buckets, GCS paths, file lists, and environment config."""

import json

# --- segments / vehicle types ---
PV = "PV"
CV = "CV"
VEHICLE_TYPES = (PV, CV)
ALFA = "alfa"
LPS = "lps"
SEGMENTS = (ALFA, LPS)

# --- GCS folder layout ---
RF_ROOT = "residual-forecast"
CONFIG_DIR = f"{RF_ROOT}/config"
INPUTS_DIR = f"{RF_ROOT}/inputs"
OUTPUTS_DIR = f"{RF_ROOT}/outputs"

VARIABLE_NAME = "residual_forecast_config"
_DEFAULT_INPUT_BUCKET = "prj-ml-cap-rv-uk-d-tg-rv-fr-inv-input"
_DEFAULT_OUTPUT_BUCKET = "prj-ml-cap-rv-uk-d-tg-rv-fr-inv-output"
_DEFAULT_CAP_BUCKET = "prj-ml-cap-rv-uk-dev-artifacts"
_DEFAULT_ALFA_EXTRACT_BUCKET = "1360-alfa-sales"
_DEFAULT_TCM_BUCKET = "1213-tcm-info-pv-cv"
_DEFAULT_GCP_PROJECT = "ml-cap-rv-uk-i-d-400"
_DEFAULT_COPY_INPUTS = False
_DEFAULT_MIN_FORECAST_POPULATED_PCT = 100.0
# Dev notification recipient — override via residual_forecast_config.email_to
_DEFAULT_EMAIL_TO: list[str] = []

# --- CAP products ---
PRODUCT_CODE = {
    "1324": "CPRVAL",
    "1204": "CPRRVN",
    "1242": "CPRRVU",
    "1202": "LPRVAL",
    "1206": "LPRRVN",
    "1359": "LPRRVU",
}
VALUATION_BOOKS = {
    PV: {"black": "1324", "new_gold": "1204", "used_gold": "1242"},
    CV: {"black": "1202", "new_gold": "1206", "used_gold": "1359"},
}
BLACK_BOOK_GRADE = {PV: "Clean", CV: "Average"}
TERM_MONTHS = list(range(6, 90, 6))

STATIC_FILES = {
    "forecast_parameters": {
        "glob": "Forecast Parameters.xlsx",
        "sheets": {"Sheet1": 0, "Lookups": 0},
    },
    "lps_header": {
        "glob": "LPS Header.xlsx",
        "sheets": {"Sheet1": 0},
    },
}
SEGMENT_MONTHLY_FILES = {
    ALFA: {
        "extract": {"glob": "Alfa Extract*.xlsx", "sheets": {0: 0}, "used_by": (PV, CV)},
        "tcm_pv": {
            "glob": "TCM Information for Residual Risk Forecasting - *Car_ALFA*{month_label}*",
            "sheets": {"sheet1": 1},
            "used_by": (PV,),
        },
        "tcm_cv": {
            "glob": "TCM Information for Residual Risk Forecasting - *CV_ALFA*{month_label}*",
            "sheets": {"sheet1": 1},
            "used_by": (CV,),
        },
    },
    LPS: {
        "extract": {"glob": "LPS Extract*.xlsx", "sheets": {0: 0}, "used_by": (PV, CV)},
        "tcm_pv": {
            "glob": "TCM Information for Residual Risk Forecasting - *Car*{month_label}*",
            "reject_substr": "ALFA",
            "sheets": {"sheet1": 1},
            "used_by": (PV,),
        },
        "tcm_cv": {
            "glob": "TCM Information for Residual Risk Forecasting - *CV*{month_label}*",
            "reject_substr": "ALFA",
            "sheets": {"sheet1": 1},
            "used_by": (CV,),
        },
    },
}


def static_prefix():
    return CONFIG_DIR


def inputs_prefix(forecast_month, segment):
    return f"{INPUTS_DIR}/{forecast_month.strip().rstrip('/')}/{segment.strip().lower()}"


def outputs_prefix(forecast_month, segment):
    return f"{OUTPUTS_DIR}/{forecast_month.strip().rstrip('/')}/{segment.strip().lower()}"


def combined_outputs_prefix(forecast_month):
    return f"{OUTPUTS_DIR}/{forecast_month.strip().rstrip('/')}/combined"


def segment_report_filename(vehicle_type):
    if vehicle_type == PV:
        return "Analysed Accounts.xlsx"
    return "CV Analysed Accounts.xlsx"


def combined_report_filename(vehicle_type):
    if vehicle_type == PV:
        return "PV Analysed Accounts ALL.xlsx"
    return "CV Analysed Accounts ALL.xlsx"


def month_label(forecast_month: str) -> str:
    """Human month tag in filenames, e.g. ``2026-06`` → ``June 26``."""
    import pandas as pd

    period = pd.Period(str(forecast_month).strip(), freq="M")
    return f"{period.strftime('%B')} {str(period.year)[2:]}"


def files_for_run(segment, vehicle_type, forecast_month=None):
    if segment not in SEGMENTS:
        raise ValueError(f"Unknown segment: {segment}")
    if vehicle_type not in VEHICLE_TYPES:
        raise ValueError(f"Unknown vehicle type: {vehicle_type}")
    label = month_label(forecast_month) if forecast_month else None
    monthly = {}
    for key, spec in SEGMENT_MONTHLY_FILES[segment].items():
        if vehicle_type not in spec["used_by"]:
            continue
        entry = dict(spec)
        glob_pattern = entry.get("glob", "")
        if label and "{month_label}" in glob_pattern:
            entry["glob"] = glob_pattern.format(month_label=label)
        monthly[key] = entry
    return {**STATIC_FILES, **monthly}


def _dev_defaults():
    return {
        "input_bucket": _DEFAULT_INPUT_BUCKET,
        "output_bucket": _DEFAULT_OUTPUT_BUCKET,
        "cap_bucket": _DEFAULT_CAP_BUCKET,
        "alfa_extract_bucket": _DEFAULT_ALFA_EXTRACT_BUCKET,
        "tcm_bucket": _DEFAULT_TCM_BUCKET,
        "gcp_project": _DEFAULT_GCP_PROJECT,
        "copy_inputs": _DEFAULT_COPY_INPUTS,
        "min_forecast_populated_pct": _DEFAULT_MIN_FORECAST_POPULATED_PCT,
        "email_to": _DEFAULT_EMAIL_TO,
    }


def _parse_email_to(value) -> list[str]:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _apply_config_override(config: dict, key: str, value) -> None:
    if key == "copy_inputs":
        config[key] = bool(value)
        return
    if key == "min_forecast_populated_pct":
        config[key] = float(value)
        return
    if key == "email_to":
        config[key] = _parse_email_to(value)
        return
    if value:
        config[key] = value


def _load_variable_overrides(variable_name: str) -> dict | None:
    try:
        from airflow.sdk import Variable

        raw = Variable.get(variable_name, default=None)
    except Exception:
        return None
    if not raw:
        return None
    try:
        return json.loads(raw) if isinstance(raw, str) else dict(raw)
    except (TypeError, ValueError):
        return None


def resolve_env_config():
    config = _dev_defaults()
    overrides = _load_variable_overrides(VARIABLE_NAME)
    if not overrides:
        return config
    for key in config:
        if key in overrides:
            _apply_config_override(config, key, overrides[key])
    return config


def build_paths(forecast_month, segment, env=None):
    env = env or resolve_env_config()
    month = forecast_month.strip().rstrip("/")
    seg = segment.strip().lower().rstrip("/")
    return {
        "input_bucket": env["input_bucket"],
        "output_bucket": env["output_bucket"],
        # Config + monthly inputs are staged into and read from the output bucket.
        "working_bucket": env["output_bucket"],
        "cap_bucket": env["cap_bucket"],
        "alfa_extract_bucket": env["alfa_extract_bucket"],
        "tcm_bucket": env["tcm_bucket"],
        "gcp_project": env["gcp_project"],
        "static_prefix": static_prefix(),
        "input_prefix": inputs_prefix(month, seg),
        "output_prefix": outputs_prefix(month, seg),
        "combined_output_prefix": combined_outputs_prefix(month),
        "forecast_month": month,
        "segment": seg,
    }


def cap_date_from_month(forecast_month):
    month = str(forecast_month).strip().rstrip("/")
    return f"{month}-01"


def closed_forecast_month(data_interval_end) -> str:
    """Calendar month that just closed (DAG runs on the 1st → previous month)."""
    from datetime import timedelta

    end = data_interval_end
    if hasattr(end, "replace") and hasattr(end, "subtract"):
        prev = end.replace(day=1).subtract(days=1)
        return prev.format("YYYY-MM")
    first_of_month = end.replace(day=1)
    prev = first_of_month - timedelta(days=1)
    return prev.strftime("%Y-%m")


def dag_run_conf(context: dict | None) -> dict:
    """Return Trigger-DAG / manual-run conf as a plain dict."""
    if not context:
        return {}
    dag_run = context.get("dag_run")
    if dag_run is None:
        return {}
    conf = getattr(dag_run, "conf", None) or {}
    return conf if isinstance(conf, dict) else dict(conf)


def forecast_month_for_run(data_interval_end, dag_run_conf: dict | None = None) -> str:
    """Forecast month from DAG conf override or closed month from schedule."""
    conf = dag_run_conf or {}
    override = conf.get("forecast_month") or conf.get("month")
    if override:
        return str(override).strip().rstrip("/")
    return closed_forecast_month(data_interval_end)


def cap_date_for_run(forecast_month: str, dag_run_conf: dict | None = None) -> str:
    """CAP folder date from DAG conf override or 1st of forecast month."""
    conf = dag_run_conf or {}
    override = conf.get("cap_date")
    if override:
        return str(override).strip().rstrip("/")
    return cap_date_from_month(forecast_month)


def min_forecast_populated_pct(env: dict | None = None) -> float:
    """Minimum % of rows that must have ForecastValue before write (default 100)."""
    env = env or resolve_env_config()
    return float(env.get("min_forecast_populated_pct", MIN_FORECAST_POPULATED_PCT))


def email_recipients(env: dict | None = None) -> list[str]:
    """Notification recipients from ``residual_forecast_config.email_to``."""
    env = env or resolve_env_config()
    recipients = env.get("email_to") or []
    if isinstance(recipients, str):
        return [item.strip() for item in recipients.split(",") if item.strip()]
    return [str(item).strip() for item in recipients if str(item).strip()]


# --- forecast parameters (shared by P/L and Excel export) ---

AUCTION_PERFORMANCE_KEY = "Auction Performance"
AUCTION_COSTS_KEY = "Auction Costs"
DEFAULT_AUCTION_PERFORMANCE = 0.993
DEFAULT_AUCTION_COSTS = 221.0
MIN_FORECAST_POPULATED_PCT = 100.0


def forecast_auction_performance(
    forecast_params: dict,
    default: float = DEFAULT_AUCTION_PERFORMANCE,
) -> float:
    """Auction-performance multiplier from Forecast Parameters.xlsx."""
    if AUCTION_PERFORMANCE_KEY in forecast_params:
        return float(forecast_params[AUCTION_PERFORMANCE_KEY])
    return default


def forecast_auction_costs(
    forecast_params: dict,
    default: float = DEFAULT_AUCTION_COSTS,
) -> float:
    if AUCTION_COSTS_KEY in forecast_params:
        return float(forecast_params[AUCTION_COSTS_KEY])
    return default


# --- errors (plain exceptions, easy to read in logs) ---


class ResidualForecastError(Exception):
    def __init__(self, message):
        super().__init__(message)


class MissingInputFileError(ResidualForecastError):
    pass


class InputReadError(ResidualForecastError):
    pass


class OutputWriteError(ResidualForecastError):
    pass


class StageInputError(ResidualForecastError):
    pass
