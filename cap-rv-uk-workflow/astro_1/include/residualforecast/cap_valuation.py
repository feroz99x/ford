"""Step 3 — attach CAP valuation curves and compute ForecastValue."""

from __future__ import annotations

import numpy as np
import pandas as pd

from include.residualforecast import config as cfg
from include.residualforecast.config import VALUATION_BOOKS
from include.residualforecast.cap_curves import (
    black_book_to_long,
    new_gold_to_long,
    used_gold_to_long,
)
from include.residualforecast.exceptions import ResidualForecastError
from include.residualforecast.read_cap import read_cap_product, read_cap_product_from_gcs

CAPID_COL = "CAPID"
MONTHS_TO_MATURITY_COL = "MonthstoMaturity"
NEWUSED_COL = "NEWUSED"


def cap_plate_from_dates(dates: pd.Series) -> pd.DataFrame:
    dt = pd.to_datetime(dates, errors="coerce")
    reg_year = dt.dt.year
    reg_month = dt.dt.month
    offset = np.select([reg_month < 3, reg_month < 9], [49, 0], default=50)
    plate = offset + (reg_year - 2000)
    return pd.DataFrame(
        {"RegYear": reg_year.astype("Int64"), "Plate": plate.astype("Int64").astype(str)},
        index=dt.index,
    )


def add_car_plate_columns(portfolio: pd.DataFrame, regdate_col: str = "REGDATE") -> pd.DataFrame:
    out = portfolio.copy()
    plates = cap_plate_from_dates(out[regdate_col])
    out["RegYear"] = plates["RegYear"]
    out["Plate"] = plates["Plate"]
    out["RegMonth"] = pd.to_datetime(out[regdate_col], errors="coerce").dt.month.astype("Int64")
    return out


def add_current_plate_columns(portfolio: pd.DataFrame, mnth_col: str = "Mnth") -> pd.DataFrame:
    out = portfolio.copy()
    plates = cap_plate_from_dates(out[mnth_col])
    out["CurrentRegYear"] = plates["RegYear"]
    out["CurrentPlate"] = plates["Plate"]
    return out


def is_current_plate(portfolio: pd.DataFrame) -> pd.Series:
    return (portfolio["RegYear"] == portfolio["CurrentRegYear"]) & (
        portfolio["Plate"].astype(str) == portfolio["CurrentPlate"].astype(str)
    )


def term_bounds(months_to_maturity: pd.Series) -> pd.DataFrame:
    """Alteryx 6-month term roundup / rounddown (Tool 71)."""
    m = pd.to_numeric(months_to_maturity, errors="coerce").fillna(0).astype(int)
    ceil6 = np.ceil(m / 6.0) * 6
    floor6 = np.floor(m / 6.0) * 6
    roundup = ceil6.where(ceil6 != 6, 12).astype(int)
    rounddown = floor6.where(floor6 != 6, 0).astype(int)
    return pd.DataFrame(
        {
            "remaining6monthsroundup": roundup,
            "remaining6monthsrounddown": rounddown,
        },
        index=m.index,
    )


def compute_testtotalallowed(portfolio: pd.DataFrame) -> pd.Series:
    """Projected mileage at maturity rounded up to nearest 1,000 (Alteryx Tool 71)."""
    annual = pd.to_numeric(portfolio["ANNUALMILES"], errors="coerce").fillna(0)
    term = pd.to_numeric(portfolio["CTERM"], errors="coerce").fillna(0)
    newused = portfolio[NEWUSED_COL].astype(str).str.strip().str.upper()
    if "Original Mileage" in portfolio.columns:
        orig = pd.to_numeric(portfolio["Original Mileage"], errors="coerce").fillna(0)
    else:
        orig = pd.to_numeric(portfolio.get("INITIALMILES"), errors="coerce").fillna(0)
    extra = orig.where(newused != "N", 0)
    raw = annual / 12.0 * term + extra
    return (np.ceil(raw / 1000.0) * 1000).astype("Int64")


def valuation_branch(months_to_maturity: pd.Series, on_current_plate: pd.Series) -> pd.Series:
    """Return ``black_blend``, ``new_gold``, or ``used_gold`` per row."""
    m = pd.to_numeric(months_to_maturity, errors="coerce").fillna(0)
    labels = np.where(
        m < 12,
        "black_blend",
        np.where(on_current_plate.to_numpy(), "new_gold", "used_gold"),
    )
    return pd.Series(labels, index=m.index, dtype="object")


def _prepare_portfolio(portfolio: pd.DataFrame) -> pd.DataFrame:
    out = add_car_plate_columns(portfolio)
    out = add_current_plate_columns(out)
    out["OnCurrentPlate"] = is_current_plate(out)
    bounds = term_bounds(out[MONTHS_TO_MATURITY_COL])
    out = pd.concat([out, bounds], axis=1)
    out["testtotalallowed"] = compute_testtotalallowed(out)
    out["valuation_branch"] = valuation_branch(
        out[MONTHS_TO_MATURITY_COL], out["OnCurrentPlate"]
    )
    out["_cap_id"] = pd.to_numeric(out[CAPID_COL], errors="coerce").astype("Int64")
    return out


def _lookup_curve_value(
    portfolio: pd.DataFrame,
    curves: pd.DataFrame,
    term_series: pd.Series,
    *,
    reg_year_col: str | None = None,
    plate_col: str | None = None,
) -> pd.Series:
    """Merge CAP curve values; interpolate across mileage bands when exact match missing."""
    work = portfolio.copy()
    work["_term"] = pd.to_numeric(term_series, errors="coerce").astype("Int64")
    work["_miles"] = work["testtotalallowed"].astype("Int64")

    curve_subset = curves.drop_duplicates(
        subset=[c for c in curves.columns if c in {"CapId", "RegYear", "Plate", "Term", "ConMiles"}]
    )

    left_on = ["_cap_id", "_term", "_miles"]
    right_on = ["CapId", "Term", "ConMiles"]
    if reg_year_col and plate_col:
        left_on = ["_cap_id", reg_year_col, plate_col, "_term", "_miles"]
        right_on = ["CapId", "RegYear", "Plate", "Term", "ConMiles"]

    merged = work.merge(
        curve_subset,
        left_on=left_on,
        right_on=right_on,
        how="left",
    )
    values = pd.to_numeric(merged["Value"], errors="coerce")
    values.index = work.index

    missing_idx = values[values.isna()].index
    for idx in missing_idx:
        row = work.loc[idx]
        cap_id = row["_cap_id"]
        term = row["_term"]
        target = row["_miles"]
        if pd.isna(cap_id) or pd.isna(term):
            continue

        subset = curve_subset[
            (curve_subset["CapId"] == cap_id) & (curve_subset["Term"] == term)
        ]
        if reg_year_col and plate_col:
            subset = subset[
                (subset["RegYear"] == row[reg_year_col])
                & (subset["Plate"].astype(str) == str(row[plate_col]))
            ]
        subset = subset.sort_values("ConMiles")
        if subset.empty:
            continue

        miles = subset["ConMiles"].to_numpy(dtype=float)
        vals = subset["Value"].to_numpy(dtype=float)
        if target <= miles[0]:
            values.loc[idx] = vals[0]
        elif target >= miles[-1]:
            values.loc[idx] = vals[-1]
        else:
            hi = int(np.searchsorted(miles, target, side="right"))
            lo = hi - 1
            span = miles[hi] - miles[lo]
            weight = (float(target) - miles[lo]) / span if span else 0.0
            values.loc[idx] = vals[lo] + weight * (vals[hi] - vals[lo])

    return values


def _interpolate_term(
    low_val: pd.Series,
    high_val: pd.Series,
    months: pd.Series,
    term_low: pd.Series,
    term_high: pd.Series,
) -> pd.Series:
    """Linear interpolation between two term values (Alteryx Tool 64)."""
    m = pd.to_numeric(months, errors="coerce")
    lo = pd.to_numeric(term_low, errors="coerce")
    hi = pd.to_numeric(term_high, errors="coerce")
    v_lo = pd.to_numeric(low_val, errors="coerce")
    v_hi = pd.to_numeric(high_val, errors="coerce")

    exact = m == hi
    span = (hi - lo).replace(0, np.nan)
    weight = (hi - m) / span
    blended = v_lo + weight * (v_hi - v_lo)
    return blended.where(~exact, v_hi)


def make_cap_reader(
    cap_dir=None,
    cap_bucket=None,
    cap_date=None,
    gcp_project=None,
    client=None,
):
    """Return a callable that loads one CAP product from local disk or GCS."""
    from pathlib import Path

    if cap_dir and str(cap_dir).strip():
        directory = Path(str(cap_dir).strip())
        return lambda product_id: read_cap_product(directory, product_id)

    if cap_bucket and cap_date and gcp_project:
        return lambda product_id: read_cap_product_from_gcs(
            cap_bucket,
            cap_date,
            product_id,
            gcp_project,
            client=client,
        )

    raise ResidualForecastError(
        "CAP source required: set cap_dir (local) or cap_date with cap_bucket (GCS)"
    )


def attach_cap_valuation(
    portfolio: pd.DataFrame,
    vehicle_type: str,
    cap_dir=None,
    cap_reader=None,
    *,
    cap_products: dict | None = None,
) -> dict:
    """Attach CAP ``ForecastValue`` and supporting columns to the Step-2 portfolio."""
    if vehicle_type not in cfg.VEHICLE_TYPES:
        raise ResidualForecastError(f"Unknown vehicle type: {vehicle_type}")

    if cap_reader is None:
        cap_reader = make_cap_reader(cap_dir=cap_dir)
    books = cap_products or VALUATION_BOOKS[vehicle_type]

    work = _prepare_portfolio(portfolio)
    forecast = pd.Series(np.nan, index=work.index, dtype="float64")

    used_curves = used_gold_to_long(cap_reader(books["used_gold"]))
    new_curves = new_gold_to_long(cap_reader(books["new_gold"]))
    black_curves = black_book_to_long(cap_reader(books["black"]), vehicle_type)

    used_mask = work["valuation_branch"] == "used_gold"
    if used_mask.any():
        used_df = work.loc[used_mask]
        low = _lookup_curve_value(
            used_df,
            used_curves,
            used_df["remaining6monthsrounddown"],
            reg_year_col="RegYear",
            plate_col="Plate",
        )
        high = _lookup_curve_value(
            used_df,
            used_curves,
            used_df["remaining6monthsroundup"],
            reg_year_col="RegYear",
            plate_col="Plate",
        )
        forecast.loc[used_mask] = _interpolate_term(
            low,
            high,
            used_df[MONTHS_TO_MATURITY_COL],
            used_df["remaining6monthsrounddown"],
            used_df["remaining6monthsroundup"],
        )

    new_mask = work["valuation_branch"] == "new_gold"
    if new_mask.any():
        new_df = work.loc[new_mask]
        low = _lookup_curve_value(
            new_df,
            new_curves,
            new_df["remaining6monthsrounddown"],
        )
        high = _lookup_curve_value(
            new_df,
            new_curves,
            new_df["remaining6monthsroundup"],
        )
        forecast.loc[new_mask] = _interpolate_term(
            low,
            high,
            new_df[MONTHS_TO_MATURITY_COL],
            new_df["remaining6monthsrounddown"],
            new_df["remaining6monthsroundup"],
        )

    blend_mask = work["valuation_branch"] == "black_blend"
    if blend_mask.any():
        blend_df = work.loc[blend_mask]
        black_val = _lookup_curve_value(
            blend_df,
            black_curves,
            pd.Series(0, index=blend_df.index),
            reg_year_col="RegYear",
            plate_col="Plate",
        )
        used_12 = _lookup_curve_value(
            blend_df,
            used_curves,
            pd.Series(12, index=blend_df.index),
            reg_year_col="RegYear",
            plate_col="Plate",
        )
        m = pd.to_numeric(blend_df[MONTHS_TO_MATURITY_COL], errors="coerce").fillna(0)
        weight = m / 12.0
        forecast.loc[blend_mask] = used_12 * weight + black_val * (1.0 - weight)

    work["ForecastValue"] = forecast.round(6)
    populated = float(work["ForecastValue"].notna().mean() * 100) if len(work) else 0.0

    summary = {
        "portfolio_rows": len(work),
        "forecast_populated_pct": round(populated, 2),
        "valuation_branch_counts": work["valuation_branch"].value_counts().to_dict(),
        "cap_products": books,
    }
    return {"portfolio": work, "summary": summary}


def cap_valuation(
    vehicle_type,
    segment=None,
    forecast_month=None,
    cap_date=None,
    benchmark_date=None,
    cap_dir=None,
    input_bucket=None,
    output_bucket=None,
    gcp_project=None,
    static_prefix=None,
    input_prefix=None,
    output_prefix=None,
    preview=True,
    head=10,
):
    """Airflow task: join portfolio (Step 2) to CAP curves (Step 3)."""
    from include.residualforecast.join_portfolio import join_portfolio

    if cap_dir is None:
        cap_dir = ""

    joined = join_portfolio(
        vehicle_type=vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        cap_date=cap_date,
        benchmark_date=benchmark_date,
        input_bucket=input_bucket,
        output_bucket=output_bucket,
        gcp_project=gcp_project,
        static_prefix=static_prefix,
        input_prefix=input_prefix,
        output_prefix=output_prefix,
        preview=False,
    )

    from include.residualforecast.config import resolve_env_config

    env = resolve_env_config()
    paths = joined.get("paths") or {}
    cap_reader = make_cap_reader(
        cap_dir=cap_dir,
        cap_bucket=paths.get("cap_bucket") or env.get("cap_bucket"),
        cap_date=cap_date or paths.get("cap_date"),
        gcp_project=gcp_project or paths.get("gcp_project") or env.get("gcp_project"),
    )

    valued = attach_cap_valuation(
        joined["portfolio"],
        vehicle_type=vehicle_type,
        cap_reader=cap_reader,
    )
    joined["portfolio"] = valued["portfolio"]
    joined["cap_summary"] = valued["summary"]
    joined["summary"] = {**joined.get("summary", {}), **valued["summary"]}

    if preview:
        print_cap_valuation_preview(joined, head=head)

    return joined


def print_cap_valuation_preview(result, head=10):
    vehicle_type = result.get("vehicle_type", "?")
    summary = result.get("cap_summary") or result.get("summary", {})
    print(
        f"[{vehicle_type}] cap valuation: rows={summary.get('portfolio_rows')} "
        f"forecast_populated={summary.get('forecast_populated_pct')}% "
        f"branches={summary.get('valuation_branch_counts')}"
    )
    if "portfolio" in result:
        cols = [
            c
            for c in [
                "PROPOSAL",
                "CAPID",
                "REGDATE",
                "RegYear",
                "Plate",
                "CurrentPlate",
                "MonthstoMaturity",
                "valuation_branch",
                "ForecastValue",
            ]
            if c in result["portfolio"].columns
        ]
        print(result["portfolio"][cols].head(head).to_string())
