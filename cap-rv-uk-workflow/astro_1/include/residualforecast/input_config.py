"""Input file manifest and GCS path layout for residual forecast.

GCS layout (input bucket):
  residual-forecast/config/              static Excel (Forecast Parameters, LPS Header)
  residual-forecast/inputs/{month}/alfa/   ALFA monthly Excel
  residual-forecast/inputs/{month}/lps/    LPS monthly Excel

GCS layout (output bucket):
  residual-forecast/outputs/{month}/alfa/
  residual-forecast/outputs/{month}/lps/
  residual-forecast/outputs/{month}/combined/

CAP valuation CSVs are read from the CAP ingestion bucket (separate project),
not from the input bucket. Column names come from .schema.csv on that bucket.
"""

PV = "PV"
CV = "CV"
VEHICLE_TYPES = (PV, CV)

ALFA = "alfa"
LPS = "lps"
SEGMENTS = (ALFA, LPS)

RF_ROOT = "residual-forecast"
CONFIG_DIR = f"{RF_ROOT}/config"
INPUTS_DIR = f"{RF_ROOT}/inputs"
OUTPUTS_DIR = f"{RF_ROOT}/outputs"


def static_prefix():
    return CONFIG_DIR


def inputs_prefix(forecast_month, segment):
    return f"{INPUTS_DIR}/{forecast_month.strip().rstrip('/')}/{segment.strip().lower()}"


def outputs_prefix(forecast_month, segment):
    return f"{OUTPUTS_DIR}/{forecast_month.strip().rstrip('/')}/{segment.strip().lower()}"


def combined_outputs_prefix(forecast_month):
    return f"{OUTPUTS_DIR}/{forecast_month.strip().rstrip('/')}/combined"


def segment_report_filename(vehicle_type):
    """Per-segment Excel deliverable (sheet ``Accounts``)."""
    if vehicle_type == PV:
        return "Analysed Accounts.xlsx"
    return "CV Analysed Accounts.xlsx"


def combined_report_filename(vehicle_type):
    """LPS + ALFA combined deliverable for one vehicle type."""
    if vehicle_type == PV:
        return "PV Analysed Accounts ALL.xlsx"
    return "CV Analysed Accounts ALL.xlsx"


# Shared across all segments — lives under residual-forecast/config/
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

# Monthly files per segment (under residual-forecast/inputs/{month}/{segment}/).
SEGMENT_MONTHLY_FILES = {
    ALFA: {
        "extract": {
            "glob": "Alfa Extract*.xlsx",
            "sheets": {0: 0},
            "used_by": (PV, CV),
        },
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
        "extract": {
            "glob": "LPS Extract*.xlsx",
            "sheets": {0: 0},
            "used_by": (PV, CV),
        },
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


def files_for_run(segment, vehicle_type):
    """Return static + monthly file specs for a segment and vehicle type (PV or CV)."""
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


# Backward-compatible alias used by local tests.
def files_for_vehicle_type(vehicle_type, segment=ALFA):
    return files_for_run(segment, vehicle_type)
