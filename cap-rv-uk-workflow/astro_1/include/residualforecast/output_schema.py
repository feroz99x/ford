"""Step 5 — column layout for Analysed Accounts Excel exports."""

from __future__ import annotations

import pandas as pd

from include.residualforecast import input_config as cfg
from include.residualforecast.forecast_pl import (
    AUCTION_COSTS_KEY,
    AUCTION_PERFORMANCE_KEY,
)

ACCOUNTS_SHEET = "Accounts"

# Core columns shared by PV/CV reference outputs (Alteryx Tool 360 export).
CORE_OUTPUT_COLUMNS = [
    "Mnth",
    "PROPOSAL",
    "CAPID",
    "ANNUALMILES",
    "INITIALMILES",
    "CTERM",
    "MANUFACTURER",
    "MODEL",
    "DERIVATIVE",
    "ENGINESIZE",
    "DOORS",
    "TRANSMISSION",
    "ENGINETYPE",
    "BODYSTYLE",
    "PUCHASEDATE",
    "NEWUSED",
    "Fuel Type",
    "Registration Date",
    "Mileage Allowed",
    "Maturity Date - Current",
    "MODELYEAR",
    "REGDATE",
    "MATURITYDATE",
    "MonthstoMaturity",
    "RegYear",
    "RegMonth",
    "Plate",
    "Auction Performance",
    "Auction Costs",
    "ForecastValue",
    "Forecast96",
    "P/L",
    "Status",
    "AfterCharges",
    "Status2",
    "MatMnth",
    "OFPBALLOON",
    "DLRCODE",
    "DLRNAME",
    "PROGNUM",
    "Finance Company",
]

TAIL_OUTPUT_COLUMNS = [
    "ASSET_TYPE_CD",
    "Market",
    "Vehicle Model (LA)",
    "Vehicle Identification Number (VIN)",
    "Asset Type",
]

CV_EXTRA_COLUMNS = [
    "0080_series",
    "0020_modelcode",
    "0001_productcode",
    "0001_product",
    "0080_entitywers",
]

LPS_EXTRA_COLUMNS = [
    "F27",
    "Field_34",
    "Field_34_2",
]


def output_columns_for_vehicle_type(vehicle_type, include_optional=True):
    """Return ordered export columns for a vehicle type."""
    cols = list(CORE_OUTPUT_COLUMNS)
    if include_optional:
        if vehicle_type == "CV":
            cols.extend(CV_EXTRA_COLUMNS)
        else:
            cols.extend(LPS_EXTRA_COLUMNS)
    cols.extend(TAIL_OUTPUT_COLUMNS)
    return cols


def format_analysed_accounts(
    portfolio: pd.DataFrame,
    forecast_params: dict,
    vehicle_type: str,
) -> pd.DataFrame:
    """Shape the portfolio DataFrame into the Analysed Accounts layout."""
    out = pd.DataFrame(index=portfolio.index)

    for col in CORE_OUTPUT_COLUMNS:
        if col in portfolio.columns:
            out[col] = portfolio[col]
        elif col not in (AUCTION_PERFORMANCE_KEY, AUCTION_COSTS_KEY):
            out[col] = pd.NA

    out[AUCTION_PERFORMANCE_KEY] = float(
        forecast_params.get(AUCTION_PERFORMANCE_KEY, 1.0)
    )
    out[AUCTION_COSTS_KEY] = float(forecast_params.get(AUCTION_COSTS_KEY, 0.0))

    segment_extra = CV_EXTRA_COLUMNS if vehicle_type == cfg.CV else LPS_EXTRA_COLUMNS
    for col in segment_extra + TAIL_OUTPUT_COLUMNS:
        if col in portfolio.columns:
            out[col] = portfolio[col]
        elif col not in out.columns:
            out[col] = pd.NA

    ordered = [c for c in output_columns_for_vehicle_type(vehicle_type) if c in out.columns]
    extra = [c for c in out.columns if c not in ordered]
    return out[ordered + extra]
