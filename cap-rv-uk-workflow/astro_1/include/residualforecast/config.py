"""Paths, buckets, file manifests, and CAP product IDs."""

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
_DEFAULT_CAP_BUCKET = "prj-ml-cap-rv-uk-d-dev-ml-cap-rv-uk"
_DEFAULT_ALFA_EXTRACT_BUCKET = "1360-alfa-sales"
_DEFAULT_TCM_BUCKET = "1213-tcm-info-pv-cv"
_DEFAULT_GCP_PROJECT = "ml-cap-rv-uk-i-d-400"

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

# --- input file specs ---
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
            "glob": "TCM Information for Residual Risk Forecasting - *Car_ALFA*.xlsx",
            "sheets": {"sheet1": 1},
            "used_by": (PV,),
        },
        "tcm_cv": {
            "glob": "TCM Information for Residual Risk Forecasting - *CV_ALFA*.xlsx",
            "sheets": {"sheet1": 1},
            "used_by": (CV,),
        },
    },
    LPS: {
        "extract": {"glob": "LPS Extract*.xlsx", "sheets": {0: 0}, "used_by": (PV, CV)},
        "tcm_pv": {
            "glob": "TCM Information for Residual Risk Forecasting - Car*.xlsx",
            "reject_substr": "ALFA",
            "sheets": {"sheet1": 1},
            "used_by": (PV,),
        },
        "tcm_cv": {
            "glob": "TCM Information for Residual Risk Forecasting - CV*.xlsx",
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


def files_for_run(segment, vehicle_type):
    if segment not in SEGMENTS:
        raise ValueError(f"Unknown segment: {segment}")
    if vehicle_type not in VEHICLE_TYPES:
        raise ValueError(f"Unknown vehicle type: {vehicle_type}")
    monthly = {
        key: spec
        for key, spec in SEGMENT_MONTHLY_FILES[segment].items()
        if vehicle_type in spec["used_by"]
    }
    return {**STATIC_FILES, **monthly}


def files_for_vehicle_type(vehicle_type, segment=ALFA):
    return files_for_run(segment, vehicle_type)


def _dev_defaults():
    return {
        "input_bucket": _DEFAULT_INPUT_BUCKET,
        "output_bucket": _DEFAULT_OUTPUT_BUCKET,
        "cap_bucket": _DEFAULT_CAP_BUCKET,
        "alfa_extract_bucket": _DEFAULT_ALFA_EXTRACT_BUCKET,
        "tcm_bucket": _DEFAULT_TCM_BUCKET,
        "gcp_project": _DEFAULT_GCP_PROJECT,
    }


def resolve_env_config():
    config = _dev_defaults()
    try:
        from airflow.sdk import Variable

        raw = Variable.get(VARIABLE_NAME, default=None)
    except Exception:
        raw = None
    if raw:
        try:
            data = json.loads(raw) if isinstance(raw, str) else dict(raw)
            for key in config:
                if key in data and data[key]:
                    config[key] = data[key]
        except (TypeError, ValueError):
            pass
    return config


def build_paths(forecast_month, segment, env=None):
    env = env or resolve_env_config()
    month = forecast_month.strip().rstrip("/")
    seg = segment.strip().lower().rstrip("/")
    return {
        "input_bucket": env["input_bucket"],
        "output_bucket": env["output_bucket"],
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


def cap_date_from_month(forecast_month: str) -> str:
    """CAP GCS folder date = 1st day of forecast month."""
    month = str(forecast_month).strip().rstrip("/")
    return f"{month}-01"
