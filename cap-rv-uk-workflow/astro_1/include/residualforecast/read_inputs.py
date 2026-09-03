"""Read residual-forecast inputs from GCS and return standardised DataFrames.

Flow:
  read_inputs()  →  _fetch_raw_from_gcs()  →  standardize_inputs()
"""

import fnmatch
import io
import os

from include.residualforecast import input_config as cfg
from include.residualforecast import schemas
from include.residualforecast.exceptions import (
    InputReadError,
    MissingInputFileError,
    ResidualForecastError,
)


# ---------------------------------------------------------------------------
# Standardise raw Excel dict → typed DataFrames
# ---------------------------------------------------------------------------

def standardize_inputs(raw, vehicle_type):
    header_names = schemas.lps_header_names(raw["lps_header"]["Sheet1"])
    extract = schemas.standardize_extract(raw["extract"][0], header_names)

    tcm_key = "tcm_pv" if vehicle_type == cfg.PV else "tcm_cv"
    tcm = schemas.standardize_tcm(raw[tcm_key]["sheet1"])

    params = schemas.parse_forecast_params(raw["forecast_parameters"]["Sheet1"])
    lookups = schemas.standardize_model_lookups(raw["forecast_parameters"]["Lookups"])

    cap_schemas = {
        "cprval": schemas.ascii_column_names(raw["cprval_ascii_names"]["Sheet1"]),
        "cprrvn": schemas.ascii_column_names(raw["cprrvn_ascii_names"]["Sheet1"]),
        "cprrvu": schemas.ascii_column_names(raw["cprrvu_ascii_names"]["Sheet1"]),
    }

    return {
        "vehicle_type": vehicle_type,
        "extract": extract,
        "tcm": tcm,
        "forecast_params": params,
        "model_lookups": lookups,
        "cap_schemas": cap_schemas,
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


def _match_blob(blob_names, pattern):
    pattern_lower = pattern.lower()
    matches = []
    for name in blob_names:
        basename = os.path.basename(name)
        if fnmatch.fnmatch(basename.lower(), pattern_lower):
            matches.append(name)
    if not matches:
        return None
    return sorted(matches, key=lambda n: (len(os.path.basename(n)), n))[0]


def _fetch_raw_from_gcs(bucket, prefix, file_specs, project_id, client=None):
    from google.cloud import storage

    client = client or storage.Client(project=project_id)
    blob_names, _ = _list_blob_names(client, bucket, prefix)

    loaded = {}
    missing = []

    for key, spec in file_specs.items():
        blob_name = _match_blob(blob_names, spec["glob"])
        if blob_name is None:
            missing.append(f"{key} ({spec['glob']})")
            continue
        content = client.bucket(bucket).blob(blob_name).download_as_bytes()
        loaded[key] = _read_workbook_bytes(content, spec["sheets"], label=blob_name)

    if missing:
        raise MissingInputFileError(
            f"Missing input file(s) in gs://{bucket}/{prefix}: {', '.join(missing)}"
        )

    return loaded


# ---------------------------------------------------------------------------
# Airflow task entry point
# ---------------------------------------------------------------------------

def read_inputs(
    vehicle_type,
    input_bucket=None,
    input_prefix=None,
    gcp_project=None,
    cap_date=None,
    output_bucket=None,
    output_prefix=None,
):
    missing = [
        name
        for name, value in [
            ("input_bucket", input_bucket),
            ("input_prefix", input_prefix),
            ("gcp_project", gcp_project),
        ]
        if not value
    ]
    if missing:
        raise ResidualForecastError(
            f"Missing required path(s) from DAG: {', '.join(missing)}"
        )

    specs = cfg.files_for_vehicle_type(vehicle_type)
    raw = _fetch_raw_from_gcs(
        input_bucket, input_prefix, specs, gcp_project
    )
    result = standardize_inputs(raw, vehicle_type)
    result["paths"] = {
        "input_bucket": input_bucket,
        "input_prefix": input_prefix,
        "cap_date": cap_date,
        "cap_gcs_prefix": f"{cap_date}/" if cap_date else None,
        "output_bucket": output_bucket,
        "output_prefix": output_prefix,
    }

    summary = result["summary"]
    print(
        f"[{vehicle_type}] extract={summary['extract_rows']}x{summary['extract_cols']} "
        f"tcm={summary['tcm_rows']}x{summary['tcm_cols']}"
    )
    return result
