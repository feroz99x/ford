"""Step 4 — forecast P/L, after-charges, and G/A/R status (Alteryx Tool 360)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from include.residualforecast.exceptions import ResidualForecastError

FORECAST_VALUE_COL = "ForecastValue"
AUCTION_PERFORMANCE_KEY = "Auction Performance"
AUCTION_COSTS_KEY = "Auction Costs"
BALLOON_TCM_COL = "Residual Value - Original"
BALLOON_EXTRACT_COL = "OFPBALLOON"
AMBER_THRESHOLD = -1000
STATUS2_CAP = 1000
STATUS2_STEP = 250


def _balloon_column(portfolio: pd.DataFrame) -> pd.Series:
    if BALLOON_TCM_COL in portfolio.columns:
        balloon = pd.to_numeric(portfolio[BALLOON_TCM_COL], errors="coerce")
        if balloon.notna().any():
            return balloon
    if BALLOON_EXTRACT_COL in portfolio.columns:
        return pd.to_numeric(portfolio[BALLOON_EXTRACT_COL], errors="coerce")
    raise ResidualForecastError(
        f"Portfolio missing balloon column ({BALLOON_TCM_COL} or {BALLOON_EXTRACT_COL})"
    )


def _status2_values(pl: pd.Series) -> pd.Series:
    """Alteryx: floor(P/L / 250) * 250, capped at +/- 1000."""
    stepped = (np.floor(pl / STATUS2_STEP) * STATUS2_STEP).astype("float64")
    return stepped.clip(lower=-STATUS2_CAP, upper=STATUS2_CAP)


def apply_forecast_pl(
    portfolio: pd.DataFrame,
    forecast_params: dict,
) -> pd.DataFrame:
    """Compute ``Forecast96``, ``P/L``, ``AfterCharges``, ``Status``, ``Status2``."""
    if FORECAST_VALUE_COL not in portfolio.columns:
        raise ResidualForecastError(
            f"Portfolio missing {FORECAST_VALUE_COL!r} — run Step 3 first"
        )

    out = portfolio.copy()
    auction_perf = float(forecast_params.get(AUCTION_PERFORMANCE_KEY, 1.0))
    auction_costs = float(forecast_params.get(AUCTION_COSTS_KEY, 0.0))

    forecast_value = pd.to_numeric(out[FORECAST_VALUE_COL], errors="coerce")
    balloon = _balloon_column(out)

    out["Forecast96"] = (forecast_value * auction_perf).round(6)
    out["P/L"] = (out["Forecast96"] - balloon).round(6)
    out["AfterCharges"] = (out["P/L"] - auction_costs).round(6)

    pl = out["P/L"]
    out["Status"] = pd.Series(
        np.where(
            pl >= 0,
            "G",
            np.where(pl >= AMBER_THRESHOLD, "A", "R"),
        ),
        index=out.index,
        dtype="object",
    )

    out["Status2"] = _status2_values(pl)
    return out


def forecast_profit_loss(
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
    """Airflow task: Steps 2–4 (join → CAP → P/L)."""
    from include.residualforecast.cap_valuation import cap_valuation, print_cap_valuation_preview

    valued = cap_valuation(
        vehicle_type=vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        cap_date=cap_date,
        benchmark_date=benchmark_date,
        cap_dir=cap_dir,
        input_bucket=input_bucket,
        output_bucket=output_bucket,
        gcp_project=gcp_project,
        static_prefix=static_prefix,
        input_prefix=input_prefix,
        output_prefix=output_prefix,
        preview=False,
    )

    valued["portfolio"] = apply_forecast_pl(
        valued["portfolio"],
        valued["forecast_params"],
    )
    pl_summary = _pl_summary(valued["portfolio"])
    valued["pl_summary"] = pl_summary
    valued["summary"] = {**valued.get("summary", {}), **pl_summary}

    if preview:
        print_forecast_pl_preview(valued, head=head)
        print_cap_valuation_preview(valued, head=head)

    return valued


def _pl_summary(portfolio: pd.DataFrame) -> dict:
    status_counts = (
        portfolio["Status"].value_counts().to_dict()
        if "Status" in portfolio.columns
        else {}
    )
    pl = pd.to_numeric(portfolio.get("P/L"), errors="coerce")
    fv = pd.to_numeric(portfolio.get("ForecastValue"), errors="coerce")
    pl_valid = pl[fv.notna()]
    return {
        "pl_rows": len(portfolio),
        "pl_populated_pct": round(float(pl_valid.notna().mean() * 100), 2) if len(pl_valid) else 0.0,
        "status_counts": status_counts,
        "mean_pl": round(float(pl_valid.mean()), 2) if pl_valid.notna().any() else None,
    }


def print_forecast_pl_preview(result, head=10):
    vehicle_type = result.get("vehicle_type", "?")
    summary = result.get("pl_summary") or {}
    print(
        f"[{vehicle_type}] P/L: status={summary.get('status_counts')} "
        f"mean_pl={summary.get('mean_pl')}"
    )
    if "portfolio" in result:
        cols = [
            c
            for c in [
                "PROPOSAL",
                "CAPID",
                "ForecastValue",
                "Forecast96",
                "P/L",
                "AfterCharges",
                "Status",
                "Status2",
            ]
            if c in result["portfolio"].columns
        ]
        sample = result["portfolio"][result["portfolio"]["ForecastValue"].notna()]
        print(sample[cols].head(head).to_string())
