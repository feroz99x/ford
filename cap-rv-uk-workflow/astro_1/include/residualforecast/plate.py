"""UK CAP plate codes from registration or benchmark dates (Alteryx Tool 71 / 39)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def cap_plate_from_dates(dates: pd.Series) -> pd.DataFrame:
    """Return ``RegYear`` and ``Plate`` for each date using UK plate-era rules."""
    dt = pd.to_datetime(dates, errors="coerce")
    reg_year = dt.dt.year
    reg_month = dt.dt.month

    offset = np.select(
        [reg_month < 3, reg_month < 9],
        [49, 0],
        default=50,
    )

    year_suffix = reg_year - 2000
    plate = offset + year_suffix

    return pd.DataFrame(
        {
            "RegYear": reg_year.astype("Int64"),
            "Plate": plate.astype("Int64").astype(str),
        },
        index=dt.index,
    )


def add_car_plate_columns(portfolio: pd.DataFrame, regdate_col: str = "REGDATE") -> pd.DataFrame:
    """Add ``RegYear``, ``Plate``, ``RegMonth`` from the car registration date."""
    out = portfolio.copy()
    plates = cap_plate_from_dates(out[regdate_col])
    out["RegYear"] = plates["RegYear"]
    out["Plate"] = plates["Plate"]
    out["RegMonth"] = pd.to_datetime(out[regdate_col], errors="coerce").dt.month.astype(
        "Int64"
    )
    return out


def add_current_plate_columns(portfolio: pd.DataFrame, mnth_col: str = "Mnth") -> pd.DataFrame:
    """Add ``CurrentRegYear`` and ``CurrentPlate`` from benchmark month ``Mnth``."""
    out = portfolio.copy()
    plates = cap_plate_from_dates(out[mnth_col])
    out["CurrentRegYear"] = plates["RegYear"]
    out["CurrentPlate"] = plates["Plate"]
    return out


def is_current_plate(portfolio: pd.DataFrame) -> pd.Series:
    """True when the car's plate era matches the benchmark current plate."""
    return (portfolio["RegYear"] == portfolio["CurrentRegYear"]) & (
        portfolio["Plate"].astype(str) == portfolio["CurrentPlate"].astype(str)
    )
