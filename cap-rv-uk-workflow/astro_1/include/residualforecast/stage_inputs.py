"""Step 0 — copy upstream source files into the residual-forecast input bucket.

Upstream sources (dev defaults):
  gs://1360-alfa-sales/              ALFA extract CSV  → inputs/{month}/alfa/Alfa Extract*.xlsx
  gs://1213-tcm-info-pv-cv/          TCM Excel files   → inputs/{month}/alfa/ and .../lps/

LPS Extract is assumed to already live in the input bucket under inputs/{month}/lps/;
this task only verifies it is present.
"""

from __future__ import annotations

import fnmatch
import io
import os
from dataclasses import dataclass

from include.residualforecast import input_config as cfg
from include.residualforecast.exceptions import MissingInputFileError, StageInputError
from include.residualforecast.gcs_config import build_paths, resolve_env_config

ALFA_EXTRACT_SOURCE_GLOB = "Alfa_Sales*.csv"
LPS_EXTRACT_DEST_GLOB = "LPS Extract*.xlsx"


@dataclass(frozen=True)
class StageCopy:
    """One file copied or verified during staging."""

    source_uri: str | None
    dest_uri: str
    action: str  # copied | converted | verified


def month_label(forecast_month: str) -> str:
    """Human month tag used in filenames, e.g. ``2026-06`` → ``June 26``."""
    import pandas as pd

    period = pd.Period(str(forecast_month).strip(), freq="M")
    return f"{period.strftime('%B')} {str(period.year)[2:]}"


def _dest_tcm_name(segment: str, vehicle_key: str, label: str) -> str:
    if segment == cfg.ALFA and vehicle_key == "pv":
        return (
            f"TCM Information for Residual Risk Forecasting - Car_ALFA {label}.xlsx"
        )
    if segment == cfg.ALFA and vehicle_key == "cv":
        return (
            f"TCM Information for Residual Risk Forecasting - CV_ALFA {label}.xlsx"
        )
    if segment == cfg.LPS and vehicle_key == "pv":
        return f"TCM Information for Residual Risk Forecasting - Car {label}.xlsx"
    if segment == cfg.LPS and vehicle_key == "cv":
        return f"TCM Information for Residual Risk Forecasting - CV {label}.xlsx"
    raise StageInputError(f"Unknown TCM destination: {segment}/{vehicle_key}")


# Source blob basename patterns in the TCM upstream bucket.
TCM_SOURCE_RULES = (
    {
        "segment": cfg.ALFA,
        "vehicle_key": "pv",
        "source_glob": "*Car_ALFA*",
        "reject_substr": None,
    },
    {
        "segment": cfg.ALFA,
        "vehicle_key": "cv",
        "source_glob": "*CV_ALFA*",
        "reject_substr": None,
    },
    {
        "segment": cfg.LPS,
        "vehicle_key": "pv",
        "source_glob": "*Car*",
        "reject_substr": "ALFA",
    },
    {
        "segment": cfg.LPS,
        "vehicle_key": "cv",
        "source_glob": "*CV*",
        "reject_substr": "ALFA",
    },
)


def _list_blob_names(client, bucket: str, prefix: str = "") -> list[str]:
    prefix = prefix.rstrip("/")
    if prefix:
        prefix = prefix + "/"
    return [blob.name for blob in client.list_blobs(bucket, prefix=prefix)]


def _match_blob_name(
    names: list[str],
    pattern: str,
    reject_substr: str | None = None,
) -> str | None:
    pattern_lower = pattern.lower()
    reject = (reject_substr or "").lower()
    matches = []
    for name in names:
        basename = os.path.basename(name)
        if reject and reject in basename.lower():
            continue
        if fnmatch.fnmatch(basename.lower(), pattern_lower):
            matches.append(name)
    if not matches:
        return None
    return sorted(matches, key=lambda n: (len(os.path.basename(n)), n))[0]


def _blob_exists(client, bucket: str, blob_path: str) -> bool:
    return client.bucket(bucket).blob(blob_path.lstrip("/")).exists()


def _upload_bytes(
    client,
    bucket: str,
    blob_path: str,
    content: bytes,
    content_type: str,
):
    blob = client.bucket(bucket).blob(blob_path.lstrip("/"))
    blob.upload_from_string(content, content_type=content_type)


def _copy_blob(
    client,
    source_bucket: str,
    source_name: str,
    dest_bucket: str,
    dest_path: str,
) -> None:
    source_blob = client.bucket(source_bucket).blob(source_name)
    dest_blob = client.bucket(dest_bucket).blob(dest_path.lstrip("/"))
    dest_blob.rewrite(source_blob)


def csv_bytes_to_xlsx_bytes(csv_content: bytes) -> bytes:
    """Convert upstream ALFA CSV to a single-sheet Excel workbook."""
    import pandas as pd

    df = pd.read_csv(io.BytesIO(csv_content), dtype=str, low_memory=False)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Sheet1", index=False)
    return buffer.getvalue()


def stage_alfa_extract(
    client,
    env: dict,
    forecast_month: str,
    label: str,
    *,
    alfa_extract_bucket: str | None = None,
    input_bucket: str | None = None,
) -> StageCopy:
    """Copy ALFA CSV from upstream bucket and save as ``Alfa Extract*.xlsx``."""
    source_bucket = alfa_extract_bucket or env["alfa_extract_bucket"]
    dest_bucket = input_bucket or env["input_bucket"]
    dest_prefix = cfg.inputs_prefix(forecast_month, cfg.ALFA)
    dest_name = f"Alfa Extract {label}.xlsx"
    dest_path = f"{dest_prefix}/{dest_name}"

    names = _list_blob_names(client, source_bucket)
    source_name = _match_blob_name(names, ALFA_EXTRACT_SOURCE_GLOB)
    if source_name is None:
        raise MissingInputFileError(
            f"No ALFA extract matching {ALFA_EXTRACT_SOURCE_GLOB!r} "
            f"in gs://{source_bucket}/"
        )

    source_blob = client.bucket(source_bucket).blob(source_name)
    raw = source_blob.download_as_bytes()
    if source_name.lower().endswith(".csv"):
        payload = csv_bytes_to_xlsx_bytes(raw)
        content_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        action = "converted"
    else:
        payload = raw
        content_type = "application/octet-stream"
        action = "copied"

    _upload_bytes(client, dest_bucket, dest_path, payload, content_type)
    return StageCopy(
        source_uri=f"gs://{source_bucket}/{source_name}",
        dest_uri=f"gs://{dest_bucket}/{dest_path}",
        action=action,
    )


def stage_tcm_files(
    client,
    env: dict,
    forecast_month: str,
    label: str,
    *,
    tcm_bucket: str | None = None,
    input_bucket: str | None = None,
) -> list[StageCopy]:
    """Copy TCM workbooks from upstream bucket into alfa/ and lps/ input folders."""
    source_bucket = tcm_bucket or env["tcm_bucket"]
    dest_bucket = input_bucket or env["input_bucket"]
    names = _list_blob_names(client, source_bucket)
    copies: list[StageCopy] = []

    for rule in TCM_SOURCE_RULES:
        source_name = _match_blob_name(
            names,
            rule["source_glob"],
            reject_substr=rule["reject_substr"],
        )
        if source_name is None:
            raise MissingInputFileError(
                f"No TCM file matching {rule['source_glob']!r} "
                f"in gs://{source_bucket}/ for {rule['segment']}/{rule['vehicle_key']}"
            )

        dest_name = _dest_tcm_name(rule["segment"], rule["vehicle_key"], label)
        dest_prefix = cfg.inputs_prefix(forecast_month, rule["segment"])
        dest_path = f"{dest_prefix}/{dest_name}"
        _copy_blob(client, source_bucket, source_name, dest_bucket, dest_path)
        copies.append(
            StageCopy(
                source_uri=f"gs://{source_bucket}/{source_name}",
                dest_uri=f"gs://{dest_bucket}/{dest_path}",
                action="copied",
            )
        )
    return copies


def verify_lps_extract_present(
    client,
    env: dict,
    forecast_month: str,
    *,
    input_bucket: str | None = None,
) -> StageCopy:
    """Confirm LPS Extract already exists in the input bucket (not copied here)."""
    bucket = input_bucket or env["input_bucket"]
    prefix = cfg.inputs_prefix(forecast_month, cfg.LPS)
    names = _list_blob_names(client, bucket, prefix)
    basenames = [os.path.basename(n) for n in names if not n.endswith("/")]
    match = _match_blob_name(basenames, LPS_EXTRACT_DEST_GLOB)
    if match is None:
        raise MissingInputFileError(
            f"LPS Extract not found in gs://{bucket}/{prefix}/ "
            f"(expected {LPS_EXTRACT_DEST_GLOB!r} — upload manually or pre-stage)"
        )
    dest_path = f"{prefix}/{match}"
    return StageCopy(
        source_uri=None,
        dest_uri=f"gs://{bucket}/{dest_path}",
        action="verified",
    )


def stage_monthly_inputs(
    forecast_month=None,
    input_bucket=None,
    alfa_extract_bucket=None,
    tcm_bucket=None,
    gcp_project=None,
    skip_staging=False,
    preview=True,
):
    """Airflow task: stage upstream ALFA + TCM files into the input bucket."""
    if not forecast_month:
        raise StageInputError("forecast_month is required (e.g. 2026-09)")

    if skip_staging:
        summary = {"skipped": True, "forecast_month": forecast_month}
        if preview:
            print(f"[stage_inputs] skipped for {forecast_month}")
        return {"summary": summary, "forecast_month": forecast_month}

    env = resolve_env_config()
    if input_bucket:
        env = {**env, "input_bucket": input_bucket}
    if alfa_extract_bucket:
        env = {**env, "alfa_extract_bucket": alfa_extract_bucket}
    if tcm_bucket:
        env = {**env, "tcm_bucket": tcm_bucket}
    project = gcp_project or env["gcp_project"]
    label = month_label(forecast_month)

    try:
        from google.cloud import storage

        client = storage.Client(project=project)
    except Exception as exc:
        raise StageInputError(f"Failed to create GCS client: {exc}") from exc

    actions: list[StageCopy] = []
    actions.append(stage_alfa_extract(client, env, forecast_month, label))
    actions.extend(stage_tcm_files(client, env, forecast_month, label))
    actions.append(verify_lps_extract_present(client, env, forecast_month))

    summary = {
        "forecast_month": forecast_month,
        "month_label": label,
        "input_bucket": env["input_bucket"],
        "files": [
            {
                "action": item.action,
                "source": item.source_uri,
                "dest": item.dest_uri,
            }
            for item in actions
        ],
    }

    if preview:
        print_stage_preview(summary)

    return {
        "forecast_month": forecast_month,
        "paths": build_paths(forecast_month, cfg.ALFA, env=env),
        "summary": summary,
    }


def print_stage_preview(summary: dict):
    print(
        f"[stage_inputs] {summary.get('forecast_month')} "
        f"→ gs://{summary.get('input_bucket')}/"
        f"{cfg.inputs_prefix(summary.get('forecast_month', ''), cfg.ALFA)}/"
    )
    for item in summary.get("files", []):
        print(f"  {item['action']:10} {item.get('source') or '(existing)'} → {item['dest']}")
