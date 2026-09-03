"""Input file manifest for ALFA residual forecast (PV + CV).

LPS segment files are not wired yet — add when samples arrive.
"""

PV = "PV"
CV = "CV"
VEHICLE_TYPES = (PV, CV)

# Files that rarely change — can live in a shared config/ prefix in GCS.
STATIC_FILES = {
    "forecast_parameters": {
        "glob": "Forecast Parameters.xlsx",
        "sheets": {"Sheet1": 0, "Lookups": 0},
    },
    "lps_header": {
        "glob": "LPS Header.xlsx",
        "sheets": {"Sheet1": 0},
    },
    "cprval_ascii_names": {
        "glob": "CPRVAL ASCII File Names.xlsx",
        "sheets": {"Sheet1": 0},
    },
    "cprrvn_ascii_names": {
        "glob": "CPRRVN ASCII File Names.xlsx",
        "sheets": {"Sheet1": 0},
    },
    "cprrvu_ascii_names": {
        "glob": "CPRRVU ASCII File Names.xlsx",
        "sheets": {"Sheet1": 0},
    },
}

# Refreshed each monthly run.
MONTHLY_FILES = {
    "extract": {
        "glob": "Alfa Extract*.xlsx",
        "sheets": {0: 0},
        "used_by": (PV, CV),
    },
    "tcm_pv": {
        "glob": "TCM Information for Residual Risk Forecasting - Car_ALFA*.xlsx",
        "sheets": {"sheet1": 1},
        "used_by": (PV,),
    },
    "tcm_cv": {
        "glob": "TCM Information for Residual Risk Forecasting - CV_ALFA*.xlsx",
        "sheets": {"sheet1": 1},
        "used_by": (CV,),
    },
}


def files_for_vehicle_type(vehicle_type):
    if vehicle_type not in VEHICLE_TYPES:
        raise ValueError(f"Unknown vehicle type: {vehicle_type}")

    monthly = {
        key: spec
        for key, spec in MONTHLY_FILES.items()
        if vehicle_type in spec["used_by"]
    }
    return {**STATIC_FILES, **monthly}
