"""Step 5 — write segment Analysed Accounts Excel to GCS."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from include.residualforecast import input_config as cfg
from include.residualforecast.exceptions import OutputWriteError
from include.residualforecast.output_schema import ACCOUNTS_SHEET, format_analysed_accounts


def portfolio_to_excel_bytes(
    portfolio: pd.DataFrame,
    forecast_params: dict,
    vehicle_type: str,
) -> bytes:
    """Serialize the Accounts sheet to an in-memory Excel workbook."""
    accounts = format_analysed_accounts(portfolio, forecast_params, vehicle_type)
    return accounts_to_excel_bytes(accounts)


def accounts_to_excel_bytes(accounts: pd.DataFrame) -> bytes:
    """Serialize a pre-formatted Accounts DataFrame to Excel bytes."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        accounts.to_excel(writer, sheet_name=ACCOUNTS_SHEET, index=False)
    return buffer.getvalue()


def write_excel_local(path: Path, portfolio: pd.DataFrame, forecast_params: dict, vehicle_type: str):
    """Write Analysed Accounts to a local filesystem path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = portfolio_to_excel_bytes(portfolio, forecast_params, vehicle_type)
    path.write_bytes(content)


def upload_excel_to_gcs(
    bucket: str,
    blob_path: str,
    content: bytes,
    project_id: str,
    client=None,
):
    """Upload Excel bytes to GCS."""
    from google.cloud import storage

    try:
        client = client or storage.Client(project=project_id)
        blob = client.bucket(bucket).blob(blob_path.lstrip("/"))
        blob.upload_from_string(
            content,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except Exception as exc:
        raise OutputWriteError(
            f"Failed to upload gs://{bucket}/{blob_path}: {exc}"
        ) from exc


def read_excel_accounts(content: bytes) -> pd.DataFrame:
    """Read the Accounts sheet from Excel bytes."""
    return pd.read_excel(
        io.BytesIO(content),
        sheet_name=ACCOUNTS_SHEET,
        engine="openpyxl",
    )


def download_excel_accounts(bucket: str, blob_path: str, project_id: str, client=None) -> pd.DataFrame:
    """Download and parse an Analysed Accounts workbook from GCS."""
    from google.cloud import storage

    client = client or storage.Client(project=project_id)
    blob = client.bucket(bucket).blob(blob_path.lstrip("/"))
    if not blob.exists():
        raise OutputWriteError(f"Report not found: gs://{bucket}/{blob_path}")
    return read_excel_accounts(blob.download_as_bytes())


def write_segment_report(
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
    local_output_dir=None,
    preview=True,
    head=10,
):
    """Airflow task: Steps 2–5 (join → CAP → P/L → write segment Excel)."""
    from include.residualforecast.forecast_pl import forecast_profit_loss

    result = forecast_profit_loss(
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

    paths = result.get("paths") or {}
    segment_name = (segment or paths.get("segment") or cfg.ALFA).lower()
    filename = cfg.segment_report_filename(vehicle_type)
    accounts = format_analysed_accounts(
        result["portfolio"],
        result["forecast_params"],
        vehicle_type,
    )

    write_info = {"filename": filename, "rows": len(accounts), "segment": segment_name}

    if local_output_dir and str(local_output_dir).strip():
        local_path = Path(str(local_output_dir).strip()) / filename
        write_excel_local(local_path, result["portfolio"], result["forecast_params"], vehicle_type)
        write_info["local_path"] = str(local_path)
        write_info["gcs_uri"] = None
    else:
        bucket = output_bucket or paths.get("output_bucket")
        prefix = (output_prefix or paths.get("output_prefix") or "").rstrip("/")
        project = gcp_project or paths.get("gcp_project")
        if not bucket or not prefix or not project:
            raise OutputWriteError(
                "output_bucket, output_prefix, and gcp_project are required for GCS upload"
            )
        blob_path = f"{prefix}/{filename}"
        content = portfolio_to_excel_bytes(
            result["portfolio"], result["forecast_params"], vehicle_type
        )
        upload_excel_to_gcs(bucket, blob_path, content, project)
        write_info["gcs_uri"] = f"gs://{bucket}/{blob_path}"
        write_info["local_path"] = None

    result["accounts"] = accounts
    result["write_summary"] = write_info
    result["summary"] = {**result.get("summary", {}), **write_info}

    if preview:
        print_write_preview(result, head=head)

    return result


def print_write_preview(result, head=10):
    vehicle_type = result.get("vehicle_type", "?")
    write_summary = result.get("write_summary") or {}
    segment = write_summary.get("segment", "?")
    uri = write_summary.get("gcs_uri") or write_summary.get("local_path")
    print(
        f"[{segment}/{vehicle_type}] wrote {write_summary.get('rows')} rows "
        f"to {write_summary.get('filename')} ({uri})"
    )
    if "accounts" in result:
        print(result["accounts"].head(head).to_string())
