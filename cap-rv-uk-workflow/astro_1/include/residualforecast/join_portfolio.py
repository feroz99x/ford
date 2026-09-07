"""Step 2 — join portfolio extract to TCM and derive timing / mileage fields.

Alteryx equivalent: Join tool #10 (PROPOSAL ↔ Edited Account Number (LA)),
model lookup join (#437), filter NewUsed != "T", maturity / mileage formulas (#71, #371).
"""

from __future__ import annotations

import re

import pandas as pd

from include.residualforecast.exceptions import ResidualForecastError

EXTRACT_ACCOUNT_COL = "PROPOSAL"
TCM_ACCOUNT_COL = "Edited Account Number (LA)"
LOOKUP_MODEL_IN_COL = "ModelInput"
LOOKUP_MODEL_OUT_COL = "rEPORTModel"
NEWUSED_COL = "NEWUSED"
MATURITY_COL = "MATURITYDATE"
REGDATE_COL = "REGDATE"
ANNUAL_MILES_COL = "ANNUALMILES"
INITIAL_MILES_COL = "INITIALMILES"
TERM_COL = "CTERM"

_ACCOUNT_SUFFIX_RE = re.compile(r"/\d+$")
_LEADING_ALPHA_RE = re.compile(r"^[A-Za-z]+")


def normalize_account_id(series):
    """Coerce account numbers to nullable Int64 (handles ALFA-style A…/1 prefixes)."""
    if isinstance(series, pd.Series):
        raw = series
    else:
        raw = pd.Series(series)

    def _one(value):
        if pd.isna(value):
            return pd.NA
        text = str(value).strip()
        if not text:
            return pd.NA
        text = _ACCOUNT_SUFFIX_RE.sub("", text)
        text = _LEADING_ALPHA_RE.sub("", text)
        try:
            return int(float(text))
        except ValueError:
            return pd.NA

    return raw.map(_one).astype("Int64")


def benchmark_date_from_forecast_month(forecast_month):
    """Last calendar day of the month before ``forecast_month`` (YYYY-MM)."""
    period = pd.Period(str(forecast_month).strip(), freq="M")
    return (period - 1).to_timestamp(how="end").normalize()


def _parse_dates(series):
    return pd.to_datetime(series, errors="coerce")


def _month_end(series):
    parsed = _parse_dates(series)
    return parsed + pd.offsets.MonthEnd(0)


def _months_between(later, earlier):
    """Whole months from earlier → later (Alteryx DateTimeDiff style, floored at 0)."""
    later = _parse_dates(later)
    earlier = _parse_dates(earlier)
    months = (later.dt.year - earlier.dt.year) * 12 + (later.dt.month - earlier.dt.month)
    return months.clip(lower=0)


def _apply_model_lookup(portfolio, model_lookups):
    lookups = model_lookups.copy()
    lookups.columns = [str(c).strip() for c in lookups.columns]
    if LOOKUP_MODEL_IN_COL not in lookups.columns:
        raise ResidualForecastError(
            f"Model lookups missing {LOOKUP_MODEL_IN_COL!r} column"
        )

    lookups = lookups.dropna(subset=[LOOKUP_MODEL_IN_COL]).copy()
    lookups["_lookup_key"] = (
        lookups[LOOKUP_MODEL_IN_COL].astype(str).str.strip().str.upper()
    )
    lookups = lookups.drop_duplicates(subset="_lookup_key", keep="first")

    out = portfolio.copy()
    out["_lookup_key"] = out["MODEL"].astype(str).str.strip().str.upper()
    out = out.merge(
        lookups[[ "_lookup_key", LOOKUP_MODEL_OUT_COL]],
        on="_lookup_key",
        how="left",
    )
    return out.drop(columns=["_lookup_key"])


def _derive_timing_fields(portfolio, benchmark_date):
    out = portfolio.copy()
    benchmark = pd.Timestamp(benchmark_date).normalize()
    out["Mnth"] = benchmark + pd.offsets.MonthEnd(0)

    maturity = _month_end(out[MATURITY_COL])
    out["MatMnth"] = maturity
    out["MatYear"] = maturity.dt.year

    reg = _parse_dates(out[REGDATE_COL])
    out["CurrentAgeMnths"] = _months_between(out["Mnth"], reg)
    out["MonthstoMaturity"] = _months_between(maturity, out["Mnth"])

    annual = pd.to_numeric(out[ANNUAL_MILES_COL], errors="coerce").fillna(0)
    initial = pd.to_numeric(out[INITIAL_MILES_COL], errors="coerce").fillna(0)
    term = pd.to_numeric(out[TERM_COL], errors="coerce")

    elapsed_to_maturity = out["CurrentAgeMnths"] + out["MonthstoMaturity"]
    if term.notna().any():
        elapsed_to_maturity = elapsed_to_maturity.where(
            term.isna(), elapsed_to_maturity.clip(upper=term)
        )

    out["ProjectedMileage"] = initial + (annual / 12.0) * elapsed_to_maturity
    out["testtotalallowed"] = out["ProjectedMileage"]
    return out


def join_extract_tcm(
    extract,
    tcm,
    model_lookups,
    benchmark_date=None,
    forecast_month=None,
    dedupe_extract=True,
):
    """Inner-join extract to TCM on account number and apply Step-2 transforms.

    The TCM file defines the vehicle-type slice (PV/CV). Only accounts present in
    both sources are kept. Rows with ``NEWUSED == 'T'`` are excluded after the join.
    """
    if benchmark_date is None:
        if not forecast_month:
            raise ResidualForecastError(
                "benchmark_date or forecast_month is required for timing fields"
            )
        benchmark_date = benchmark_date_from_forecast_month(forecast_month)

    extract_df = extract.copy()
    tcm_df = tcm.copy()
    extract_df["__account_id__"] = normalize_account_id(extract_df[EXTRACT_ACCOUNT_COL])
    tcm_df["__account_id__"] = normalize_account_id(tcm_df[TCM_ACCOUNT_COL])

    extract_dupes = int(extract_df["__account_id__"].duplicated().sum())
    if dedupe_extract:
        extract_df = extract_df.drop_duplicates(subset="__account_id__", keep="first")

    extract_ids = set(extract_df["__account_id__"].dropna())
    tcm_ids = set(tcm_df["__account_id__"].dropna())
    matched_ids = extract_ids & tcm_ids

    joined = tcm_df.merge(
        extract_df,
        on="__account_id__",
        how="inner",
        suffixes=("_tcm", "_extract"),
    )

    joined_rows_before_filter = len(joined)
    newused = joined[NEWUSED_COL].astype(str).str.strip().str.upper()
    joined = joined[newused != "T"].copy()
    excluded_newused = joined_rows_before_filter - len(joined)

    joined = _apply_model_lookup(joined, model_lookups)
    joined = _derive_timing_fields(joined, benchmark_date)
    joined = joined.drop(columns=["__account_id__"], errors="ignore")

    capid = pd.to_numeric(joined.get("CAPID"), errors="coerce")
    capid_pct = float(capid.notna().mean() * 100) if len(joined) else 0.0

    summary = {
        "extract_rows": len(extract),
        "tcm_rows": len(tcm),
        "extract_duplicate_accounts": extract_dupes,
        "joined_rows": len(joined),
        "joined_rows_before_newused_filter": joined_rows_before_filter,
        "excluded_newused_t": excluded_newused,
        "unmatched_tcm_accounts": len(tcm_ids - matched_ids),
        "unmatched_extract_accounts": len(extract_ids - matched_ids),
        "capid_populated_pct": round(capid_pct, 2),
        "benchmark_date": pd.Timestamp(benchmark_date).strftime("%Y-%m-%d"),
    }

    return {"portfolio": joined, "summary": summary}


def print_portfolio_preview(result, head=10):
    """Print join summary and top portfolio rows (Airflow logs / local debug)."""
    vehicle_type = result.get("vehicle_type", "?")
    paths = result.get("paths") or {}
    segment = paths.get("segment")
    label = f"[{segment}/{vehicle_type}]" if segment else f"[{vehicle_type}]"
    summary = result.get("join_summary") or result.get("summary", {})

    print(
        f"{label} join: extract={summary.get('extract_rows')} "
        f"tcm={summary.get('tcm_rows')} "
        f"portfolio={summary.get('joined_rows')} "
        f"benchmark={summary.get('benchmark_date')}"
    )
    if "portfolio" in result:
        print(f"{label} === portfolio ({len(result['portfolio'])} rows) ===")
        print(result["portfolio"].head(head).to_string())


def join_portfolio(
    vehicle_type,
    segment=None,
    forecast_month=None,
    cap_date=None,
    benchmark_date=None,
    input_bucket=None,
    output_bucket=None,
    gcp_project=None,
    static_prefix=None,
    input_prefix=None,
    output_prefix=None,
    preview=True,
    head=10,
):
    """Airflow task entry: load inputs from GCS, join extract + TCM, return portfolio."""
    from include.residualforecast import input_config as cfg
    from include.residualforecast.read_inputs import read_inputs

    inputs = read_inputs(
        vehicle_type=vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        cap_date=cap_date,
        input_bucket=input_bucket,
        output_bucket=output_bucket,
        gcp_project=gcp_project,
        static_prefix=static_prefix,
        input_prefix=input_prefix,
        output_prefix=output_prefix,
        preview=False,
    )

    joined = join_extract_tcm(
        inputs["extract"],
        inputs["tcm"],
        inputs["model_lookups"],
        benchmark_date=benchmark_date,
        forecast_month=forecast_month or inputs.get("paths", {}).get("forecast_month"),
    )

    inputs["portfolio"] = joined["portfolio"]
    inputs["join_summary"] = joined["summary"]
    inputs["summary"] = {**inputs["summary"], **joined["summary"]}

    if preview:
        print_portfolio_preview(inputs, head=head)

    return inputs
