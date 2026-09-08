"""Airflow entry points — copy inputs and run one segment pipeline."""

from include.residualforecast import config as cfg
from include.residualforecast.cap_valuation import attach_cap_valuation, make_cap_reader
from include.residualforecast.combine_segments import combine_segment_reports
from include.residualforecast.exceptions import ResidualForecastError
from include.residualforecast.forecast_pl import apply_forecast_pl
from include.residualforecast.join_portfolio import join_extract_tcm
from include.residualforecast.output_schema import format_analysed_accounts
from include.residualforecast.read_inputs import read_inputs
from include.residualforecast.stage_inputs import stage_monthly_inputs
from include.residualforecast.write_report import portfolio_to_excel_bytes, upload_excel_to_gcs


def copy_inputs(forecast_month=None, preview=True, **kwargs):
    """Copy upstream ALFA/TCM into the input bucket."""
    try:
        return stage_monthly_inputs(
            forecast_month=forecast_month,
            skip_staging=False,
            preview=preview,
            **kwargs,
        )
    except Exception as exc:
        if preview:
            print(f"[copy_inputs] skipped: {exc}")
        return {"summary": {"skipped": True, "reason": str(exc)}, "forecast_month": forecast_month}


def run_segment_forecast(segment, vehicle_type, forecast_month=None, cap_date=None, preview=True, **kwargs):
    """Read → join → CAP → P/L → write for one segment × vehicle type."""
    segment = (segment or cfg.ALFA).lower()
    vehicle_type = vehicle_type.upper()
    if not forecast_month:
        raise ResidualForecastError("forecast_month is required")
    if not cap_date:
        cap_date = cfg.cap_date_from_month(forecast_month)

    inputs = read_inputs(
        vehicle_type=vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        cap_date=cap_date,
        preview=False,
    )
    joined = join_extract_tcm(
        inputs["extract"],
        inputs["tcm"],
        inputs["model_lookups"],
        forecast_month=forecast_month,
    )
    paths = inputs["paths"]
    cap_reader = make_cap_reader(
        cap_bucket=paths["cap_bucket"],
        cap_date=cap_date,
        gcp_project=paths["gcp_project"],
    )
    valued = attach_cap_valuation(joined["portfolio"], vehicle_type, cap_reader=cap_reader)
    portfolio = apply_forecast_pl(valued["portfolio"], inputs["forecast_params"])

    filename = cfg.segment_report_filename(vehicle_type)
    bucket = paths["output_bucket"]
    prefix = paths["output_prefix"].rstrip("/")
    blob_path = f"{prefix}/{filename}"
    upload_excel_to_gcs(
        bucket,
        blob_path,
        portfolio_to_excel_bytes(portfolio, inputs["forecast_params"], vehicle_type),
        paths["gcp_project"],
    )

    combine_info = None
    if segment == cfg.LPS:
        combined = combine_segment_reports(
            vehicle_type=vehicle_type,
            forecast_month=forecast_month,
            output_bucket=bucket,
            gcp_project=paths["gcp_project"],
            preview=False,
        )
        combine_info = combined.get("write_summary")

    summary = {
        **joined["summary"],
        **valued["summary"],
        "filename": filename,
        "rows": len(portfolio),
        "gcs_uri": f"gs://{bucket}/{blob_path}",
        "combine": combine_info,
    }
    if preview:
        print(f"[{segment}/{vehicle_type}] wrote {summary['rows']} rows → {summary['gcs_uri']}")
    return {"segment": segment, "vehicle_type": vehicle_type, "summary": summary}
