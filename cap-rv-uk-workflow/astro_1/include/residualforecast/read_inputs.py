"""Read residual-forecast inputs from GCS and return standardised DataFrames.

Flow:
  read_inputs()
    → resolve_env_config() + build_paths()
    → _fetch_raw_from_gcs()  (config/ + inputs/{month}/{segment}/)
    → standardize_inputs()
"""

import fnmatch
import io
import os

from include.residualforecast import config as cfg
from include.residualforecast.config import build_paths, resolve_env_config
from include.residualforecast.exceptions import (
    InputReadError,
    MissingInputFileError,
    ResidualForecastError,
)


def lps_header_names(header_df):
    col = header_df.columns[0]
    names = header_df[col].dropna().astype(str).str.strip().tolist()
    return [n for n in names if n]


def standardize_extract(raw_df, header_names):
    count = min(len(header_names), raw_df.shape[1])
    out = raw_df.iloc[:, :count].copy()
    out.columns = header_names[:count]
    if "CAP ID" in out.columns:
        out = out.rename(columns={"CAP ID": "CAPID"})
    if raw_df.shape[1] > count:
        for idx in range(count, raw_df.shape[1]):
            col_name = str(raw_df.columns[idx]).strip()
            if col_name:
                out[col_name] = raw_df.iloc[:, idx]
    return out


def standardize_tcm(raw_df):
    out = raw_df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    return out


def parse_forecast_params(sheet1_df):
    if sheet1_df.empty:
        return {}
    row = sheet1_df.iloc[0]
    return {str(k).strip(): row[k] for k in sheet1_df.columns}


def standardize_model_lookups(lookups_df):
    out = lookups_df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    return out


# ---------------------------------------------------------------------------
# Standardise raw Excel dict → typed DataFrames
# ---------------------------------------------------------------------------

def print_dataframe_previews(result, head=10):
    """Print top rows of loaded DataFrames (visible in Airflow task logs / pytest -s)."""
    vehicle_type = result.get("vehicle_type", "?")
    paths = result.get("paths") or {}
    segment = paths.get("segment")
    label = f"[{segment}/{vehicle_type}]" if segment else f"[{vehicle_type}]"
    summary = result["summary"]

    print(f"{label} === extract ({summary['extract_rows']} rows) ===")
    print(result["extract"].head(head).to_string())
    print(f"{label} === tcm ({summary['tcm_rows']} rows) ===")
    print(result["tcm"].head(head).to_string())
    print(f"{label} === model_lookups ({summary['lookup_rows']} rows) ===")
    print(result["model_lookups"].head(head).to_string())
    print(f"{label} === forecast_params ===")
    print(result["forecast_params"])


def standardize_inputs(raw, vehicle_type):
    header_names = lps_header_names(raw["lps_header"]["Sheet1"])
    extract = standardize_extract(raw["extract"][0], header_names)

    tcm_key = "tcm_pv" if vehicle_type == cfg.PV else "tcm_cv"
    tcm = standardize_tcm(raw[tcm_key]["sheet1"])

    params = parse_forecast_params(raw["forecast_parameters"]["Sheet1"])
    lookups = standardize_model_lookups(raw["forecast_parameters"]["Lookups"])

    return {
        "vehicle_type": vehicle_type,
        "extract": extract,
        "tcm": tcm,
        "forecast_params": params,
        "model_lookups": lookups,
        "summary": {
            "extract_rows": len(extract),
            "extract_cols": len(extract.columns),
            "tcm_rows": len(tcm),
            "tcm_cols": len(tcm.columns),
            "lookup_rows": len(lookups),
        },
    }


# ---------------------------------------------------------------------------
# GCS fetch — raw Excel workbooks only, no transforms
# ---------------------------------------------------------------------------

def _read_workbook_bytes(content, sheets, label="workbook"):
    import pandas as pd

    out = {}
    for sheet_key, header_row in sheets.items():
        try:
            out[sheet_key] = pd.read_excel(
                io.BytesIO(content),
                sheet_name=sheet_key,
                header=header_row,
                engine="openpyxl",
            )
        except Exception as exc:
            raise InputReadError(
                f"Failed to read {label} sheet {sheet_key}: {exc}"
            ) from exc
    return out


def _list_blob_names(client, bucket, prefix):
    prefix = prefix.rstrip("/") + "/" if prefix else ""
    names = []
    for blob in client.list_blobs(bucket, prefix=prefix):
        rel = blob.name[len(prefix):] if prefix else blob.name
        if "/" in rel:
            continue
        names.append(blob.name)
    return names, prefix


def _match_blob(blob_names, pattern, reject_substr=None):
    pattern_lower = pattern.lower()
    reject = (reject_substr or "").lower()
    matches = []
    for name in blob_names:
        basename = os.path.basename(name)
        if reject and reject in basename.lower():
            continue
        if fnmatch.fnmatch(basename.lower(), pattern_lower):
            matches.append(name)
    if not matches:
        return None
    return sorted(matches, key=lambda n: (len(os.path.basename(n)), n))[0]


def _fetch_specs_from_prefix(bucket, prefix, file_specs, project_id, client):
    blob_names, _ = _list_blob_names(client, bucket, prefix)
    loaded = {}
    missing = []

    for key, spec in file_specs.items():
        blob_name = _match_blob(
            blob_names,
            spec["glob"],
            reject_substr=spec.get("reject_substr"),
        )
        if blob_name is None:
            missing.append(f"{key} ({spec['glob']})")
            continue
        content = client.bucket(bucket).blob(blob_name).download_as_bytes()
        loaded[key] = _read_workbook_bytes(content, spec["sheets"], label=blob_name)

    return loaded, missing


def _fetch_raw_from_gcs(paths, file_specs, client=None):
    from google.cloud import storage

    client = client or storage.Client(project=paths["gcp_project"])
    bucket = paths["input_bucket"]

    static_specs = {k: v for k, v in file_specs.items() if k in cfg.STATIC_FILES}
    monthly_specs = {k: v for k, v in file_specs.items() if k not in cfg.STATIC_FILES}

    loaded = {}
    missing = []

    for prefix, specs in (
        (paths["static_prefix"], static_specs),
        (paths["input_prefix"], monthly_specs),
    ):
        if not specs:
            continue
        part, part_missing = _fetch_specs_from_prefix(
            bucket, prefix, specs, paths["gcp_project"], client
        )
        loaded.update(part)
        for item in part_missing:
            missing.append(f"{item} @ gs://{bucket}/{prefix.rstrip('/')}/")

    if missing:
        raise MissingInputFileError(
            "Missing input file(s): " + ", ".join(missing)
        )

    return loaded


# ---------------------------------------------------------------------------
# Airflow task entry point
# ---------------------------------------------------------------------------

def read_inputs(
    vehicle_type,
    segment=None,
    forecast_month=None,
    cap_date=None,
    input_bucket=None,
    output_bucket=None,
    gcp_project=None,
    static_prefix=None,
    input_prefix=None,
    output_prefix=None,
    preview=True,
    head=10,
):
    """Read and standardise Excel inputs for one vehicle type and segment.

    Bucket names resolve from ``residual_forecast_config`` (dev/prod) unless
    explicit path overrides are passed (tests / Trigger DAG w/ config).
    """
    segment = (segment or cfg.ALFA).lower()
    if not forecast_month:
        raise ResidualForecastError("forecast_month is required (e.g. 2026-07)")

    if input_bucket and gcp_project and static_prefix and input_prefix:
        paths = {
            "input_bucket": input_bucket,
            "output_bucket": output_bucket or input_bucket,
            "cap_bucket": resolve_env_config().get("cap_bucket"),
            "gcp_project": gcp_project,
            "static_prefix": static_prefix.rstrip("/"),
            "input_prefix": input_prefix.rstrip("/"),
            "output_prefix": (output_prefix or "").rstrip("/"),
            "combined_output_prefix": cfg.combined_outputs_prefix(forecast_month),
            "forecast_month": forecast_month,
            "segment": segment,
        }
    else:
        paths = build_paths(forecast_month, segment)
        paths["cap_bucket"] = paths.get("cap_bucket") or resolve_env_config().get("cap_bucket")

    specs = cfg.files_for_run(segment, vehicle_type)
    raw = _fetch_raw_from_gcs(paths, specs)
    result = standardize_inputs(raw, vehicle_type)
    result["paths"] = {
        **paths,
        "cap_date": cap_date,
        "cap_gcs_prefix": f"{cap_date}/" if cap_date else None,
    }

    if preview:
        summary = result["summary"]
        print(
            f"[{segment}/{vehicle_type}] "
            f"gs://{paths['input_bucket']}/{paths['input_prefix']}/ "
            f"extract={summary['extract_rows']}x{summary['extract_cols']} "
            f"tcm={summary['tcm_rows']}x{summary['tcm_cols']}"
        )
        print_dataframe_previews(result, head=head)
    return result
