"""Step 6 — combine LPS + ALFA segment reports into PV/CV ALL deliverables."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from include.residualforecast import input_config as cfg
from include.residualforecast.exceptions import OutputWriteError
from include.residualforecast.gcs_config import build_paths
from include.residualforecast.write_report import (
    accounts_to_excel_bytes,
    download_excel_accounts,
    upload_excel_to_gcs,
)


def combine_accounts(lps_accounts: pd.DataFrame, alfa_accounts: pd.DataFrame) -> pd.DataFrame:
    """Append ALFA rows after LPS (Alteryx union order)."""
    return pd.concat([lps_accounts, alfa_accounts], ignore_index=True, sort=False)


def combine_segment_reports(
    vehicle_type,
    forecast_month=None,
    output_bucket=None,
    gcp_project=None,
    combined_output_prefix=None,
    lps_accounts=None,
    alfa_accounts=None,
    local_output_dir=None,
    preview=True,
    head=10,
):
    """Airflow task: read LPS + ALFA segment reports and write the ALL file."""
    if not forecast_month:
        raise OutputWriteError("forecast_month is required")

    paths = build_paths(forecast_month, cfg.ALFA)
    bucket = output_bucket or paths["output_bucket"]
    project = gcp_project or paths["gcp_project"]
    combined_prefix = (
        combined_output_prefix or paths["combined_output_prefix"]
    ).rstrip("/")
    filename = cfg.combined_report_filename(vehicle_type)
    segment_filename = cfg.segment_report_filename(vehicle_type)

    if lps_accounts is None or alfa_accounts is None:
        lps_prefix = cfg.outputs_prefix(forecast_month, cfg.LPS)
        alfa_prefix = cfg.outputs_prefix(forecast_month, cfg.ALFA)
        lps_accounts = download_excel_accounts(
            bucket, f"{lps_prefix}/{segment_filename}", project
        )
        alfa_accounts = download_excel_accounts(
            bucket, f"{alfa_prefix}/{segment_filename}", project
        )

    combined = combine_accounts(lps_accounts, alfa_accounts)
    write_info = {
        "filename": filename,
        "lps_rows": len(lps_accounts),
        "alfa_rows": len(alfa_accounts),
        "combined_rows": len(combined),
        "vehicle_type": vehicle_type,
    }

    if local_output_dir and str(local_output_dir).strip():
        local_path = Path(str(local_output_dir).strip()) / filename
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(accounts_to_excel_bytes(combined))
        write_info["local_path"] = str(local_path)
        write_info["gcs_uri"] = None
    else:
        blob_path = f"{combined_prefix}/{filename}"
        upload_excel_to_gcs(
            bucket, blob_path, accounts_to_excel_bytes(combined), project
        )
        write_info["gcs_uri"] = f"gs://{bucket}/{blob_path}"
        write_info["local_path"] = None

    result = {
        "vehicle_type": vehicle_type,
        "forecast_month": forecast_month,
        "accounts_all": combined,
        "write_summary": write_info,
        "summary": write_info,
        "paths": {
            **paths,
            "combined_output_prefix": combined_prefix,
        },
    }

    if preview:
        print_combine_preview(result, head=head)

    return result


def print_combine_preview(result, head=10):
    vehicle_type = result.get("vehicle_type", "?")
    summary = result.get("write_summary") or {}
    uri = summary.get("gcs_uri") or summary.get("local_path")
    print(
        f"[{vehicle_type} ALL] combined lps={summary.get('lps_rows')} "
        f"alfa={summary.get('alfa_rows')} total={summary.get('combined_rows')} "
        f"→ {summary.get('filename')} ({uri})"
    )
    if "accounts_all" in result:
        print(result["accounts_all"].head(head).to_string())
