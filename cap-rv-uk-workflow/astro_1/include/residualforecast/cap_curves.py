"""Normalise wide CAP book CSVs to long curve tables for joining."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from include.residualforecast.cap_config import BLACK_BOOK_GRADE, TERM_MONTHS

_FR_COL = re.compile(r"^Fr(\d+)_(\d+)$")
_MILEAGE_COL = re.compile(r"^Mileage(\d+)$")
_MP_COL = re.compile(r"^MileagePoint(\d+)$")
_MP_VAL = re.compile(r"^MileagePoint(\d+)Value(\d+)$")


def _to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def _norm_year(series: pd.Series) -> pd.Series:
    return _to_num(series).astype("Int64")


def _norm_plate(series: pd.Series) -> pd.Series:
    return _to_num(series).astype("Int64").astype(str)


def used_gold_to_long(df: pd.DataFrame) -> pd.DataFrame:
    """CPRRVU / LPRRVU: CapId + Year + Letter + mileage bands + Fr{term}_{band}."""
    id_cols = {
        "CapId": _to_num(df["CapId"]).astype("Int64"),
        "RegYear": _norm_year(df["Year"]),
        "Plate": _norm_plate(df["Letter"]),
    }
    fr_cols = [c for c in df.columns if _FR_COL.match(c)]
    if not fr_cols:
        raise ValueError("Used Gold CAP frame has no Fr{{term}}_{{band}} columns")

    records: list[pd.DataFrame] = []
    mileage_cols = sorted(
        [c for c in df.columns if _MILEAGE_COL.match(c)],
        key=lambda name: int(_MILEAGE_COL.match(name).group(1)),
    )
    for mile_col in mileage_cols:
        band = int(_MILEAGE_COL.match(mile_col).group(1))
        con_miles = (_to_num(df[mile_col]) * 1000).astype("Int64")
        band_fr = [c for c in fr_cols if c.endswith(f"_{band}")]
        for fr_col in band_fr:
            term = int(_FR_COL.match(fr_col).group(1))
            value = _to_num(df[fr_col])
            part = pd.DataFrame(
                {
                    **id_cols,
                    "Term": term,
                    "ConMiles": con_miles,
                    "Value": value,
                }
            )
            part = part[part["Value"].notna() & (part["Value"] > 0)]
            records.append(part)

    if not records:
        return pd.DataFrame(
            columns=["CapId", "RegYear", "Plate", "Term", "ConMiles", "Value"]
        )
    out = pd.concat(records, ignore_index=True)
    out["CapId"] = out["CapId"].astype("Int64")
    out["Term"] = out["Term"].astype("int64")
    out["ConMiles"] = out["ConMiles"].astype("Int64")
    return out.drop_duplicates(
        subset=["CapId", "RegYear", "Plate", "Term", "ConMiles"], keep="first"
    )


def new_gold_to_long(df: pd.DataFrame) -> pd.DataFrame:
    """CPRRVN / LPRRVN: CapId + mileage points + term values.

    Plate year/letter are not stored in many CAP extracts; Alteryx Tool 39
    attaches the benchmark ``REGYear`` / ``Plate`` from ``Mnth`` at join time.
    """
    cap_ids = _to_num(df["CapId"]).astype("Int64")
    mp_cols = sorted(
        [c for c in df.columns if _MP_COL.match(c)],
        key=lambda name: int(_MP_COL.match(name).group(1)),
    )
    records: list[pd.DataFrame] = []
    for mp_col in mp_cols:
        point = int(_MP_COL.match(mp_col).group(1))
        con_miles = (_to_num(df[mp_col]) * 1000).astype("Int64")
        prefix = f"MileagePoint{point:02d}Value"
        value_cols = sorted(
            [c for c in df.columns if c.startswith(prefix)],
            key=lambda name: int(name.replace(prefix, "")),
        )
        for idx, val_col in enumerate(value_cols, start=1):
            term = TERM_MONTHS[idx - 1] if idx <= len(TERM_MONTHS) else idx * 6
            value = _to_num(df[val_col])
            part = pd.DataFrame(
                {
                    "CapId": cap_ids,
                    "Term": term,
                    "ConMiles": con_miles,
                    "Value": value,
                }
            )
            part = part[part["Value"].notna() & (part["Value"] > 0)]
            records.append(part)

    if not records:
        return pd.DataFrame(columns=["CapId", "Term", "ConMiles", "Value"])
    out = pd.concat(records, ignore_index=True)
    out["CapId"] = out["CapId"].astype("Int64")
    out["Term"] = out["Term"].astype("int64")
    out["ConMiles"] = out["ConMiles"].astype("Int64")
    return out.drop_duplicates(subset=["CapId", "Term", "ConMiles"], keep="first")


def black_book_to_long(df: pd.DataFrame, vehicle_type: str) -> pd.DataFrame:
    """CPRVAL / LPRVAL: current values by plate and mileage band (Term = 0)."""
    grade = BLACK_BOOK_GRADE[vehicle_type]
    id_cols = {
        "CapId": _to_num(df["CapId"]).astype("Int64"),
        "RegYear": _norm_year(df["Year"]),
        "Plate": _norm_plate(df["Letter"]),
    }
    mileage_cols = sorted(
        [c for c in df.columns if _MILEAGE_COL.match(c)],
        key=lambda name: int(_MILEAGE_COL.match(name).group(1)),
    )
    records: list[pd.DataFrame] = []
    for mile_col in mileage_cols:
        band = int(_MILEAGE_COL.match(mile_col).group(1))
        grade_col = f"{grade}{band}"
        if grade_col not in df.columns:
            continue
        con_miles = (_to_num(df[mile_col]) * 1000).astype("Int64")
        value = _to_num(df[grade_col])
        part = pd.DataFrame(
            {
                **id_cols,
                "Term": 0,
                "ConMiles": con_miles,
                "Value": value,
            }
        )
        part = part[part["Value"].notna() & (part["Value"] > 0)]
        records.append(part)

    if not records:
        return pd.DataFrame(
            columns=["CapId", "RegYear", "Plate", "Term", "ConMiles", "Value"]
        )
    out = pd.concat(records, ignore_index=True)
    out["CapId"] = out["CapId"].astype("Int64")
    out["ConMiles"] = out["ConMiles"].astype("Int64")
    return out.drop_duplicates(
        subset=["CapId", "RegYear", "Plate", "ConMiles"], keep="first"
    )
