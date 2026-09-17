"""Read inputs, join portfolio, CAP valuation, and P/L."""

from __future__ import annotations

import csv
import fnmatch
import io
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

import include.residualforecast.gcp_config as cfg
from include.residualforecast.gcp_config import (
    BLACK_BOOK_GRADE,
    InputReadError,
    MissingInputFileError,
    PRODUCT_CODE,
    ResidualForecastError,
    StageInputError,
    TERM_MONTHS,
    VALUATION_BOOKS,
    build_paths,
    resolve_env_config,
)
from include.residualforecast.utils import (
    list_blob_names,
    list_folder_blobs,
    match_blob_name,
    read_workbook_bytes,
)


# --- read_cap.py ---

def _schema_path_for_data(data_path: Path) -> Path:
    stem = data_path.name
    if stem.endswith(".csv"):
        return data_path.with_name(stem.replace(".csv", ".schema.csv"))
    return data_path.parent / f"{stem}.schema.csv"

def load_cap_schema(schema_path: Path) -> list[str]:
    schema_df = pd.read_csv(schema_path)
    if "FieldName" not in schema_df.columns:
        raise InputReadError(f"CAP schema missing FieldName column: {schema_path}")
    return schema_df["FieldName"].astype(str).tolist()

def read_cap_csv(data_path: Path, schema_path: Path | None = None) -> pd.DataFrame:
    """Read one CAP data CSV; column count may be shorter than the schema file."""
    data_path = Path(data_path)
    schema_path = Path(schema_path) if schema_path else _schema_path_for_data(data_path)
    if not schema_path.is_file():
        raise MissingInputFileError(f"CAP schema not found: {schema_path}")

    names = load_cap_schema(schema_path)
    with data_path.open(encoding="utf-8", errors="replace") as handle:
        first = handle.readline()
    return _read_cap_csv_content(data_path.read_bytes(), names, first_line=first)

def _read_cap_csv_content(
    data_content: bytes,
    schema_names: list[str],
    first_line: str | None = None,
) -> pd.DataFrame:
    if first_line is None:
        first_line = data_content.splitlines()[0].decode("utf-8", errors="replace")
    data_cols = len(next(csv.reader([first_line])))
    use_names = schema_names[:data_cols]
    return pd.read_csv(
        io.BytesIO(data_content),
        header=None,
        names=use_names,
        dtype=str,
        low_memory=False,
    )

def _matches_cap_data(name: str, product_id: str, code: str) -> bool:
    """Match CAP data CSVs from ingestion ({CODE}.{Mon}.csv) or legacy local names."""
    lower = name.lower()
    if not name.endswith(".csv") or "schema" in lower or "metadata" in lower:
        return False
    return (
        fnmatch.fnmatch(name, f"{code}.*.csv")
        or fnmatch.fnmatch(name, f"*_{product_id}_{code}*.csv")
    )

def _matches_cap_schema(name: str, product_id: str, code: str) -> bool:
    """Match CAP schema CSVs from ingestion or legacy local names."""
    return (
        fnmatch.fnmatch(name, f"{code}.*.schema.csv")
        or fnmatch.fnmatch(name, f"*_{product_id}_{code}*.schema.csv")
    )

def find_cap_file(cap_dir: Path, product_id: str) -> Path:
    """Locate a CAP CSV under ``cap_dir`` for ``product_id`` (e.g. 1242)."""
    cap_dir = Path(cap_dir)
    code = PRODUCT_CODE.get(product_id)
    if code is None:
        raise InputReadError(f"Unknown CAP product id: {product_id}")

    matches = [
        p
        for p in cap_dir.iterdir()
        if p.is_file() and _matches_cap_data(p.name, product_id, code)
    ]
    if not matches:
        raise MissingInputFileError(
            f"No CAP data file for product {product_id} ({code}) in {cap_dir}"
        )
    return sorted(matches, key=lambda p: p.name)[0]

def read_cap_product(cap_dir: Path, product_id: str) -> pd.DataFrame:
    """Load one CAP product (data + schema) from a local ``capfiles`` folder."""
    data_path = find_cap_file(cap_dir, product_id)
    schema_path = _schema_path_for_data(data_path)
    return read_cap_csv(data_path, schema_path)

def _list_cap_blobs(client, bucket: str, cap_date: str, product_id: str):
    prefix = f"{cap_date.strip().rstrip('/')}/{product_id}/"
    return list(client.list_blobs(bucket, prefix=prefix))

def find_cap_gcs_blobs(blobs, product_id: str):
    """Pick data + schema blob names from a GCS product folder listing."""
    code = PRODUCT_CODE.get(product_id)
    if code is None:
        raise InputReadError(f"Unknown CAP product id: {product_id}")

    data_matches = []
    schema_matches = []
    for blob in blobs:
        name = blob.name.split("/")[-1]
        if _matches_cap_schema(name, product_id, code):
            schema_matches.append(blob)
        elif _matches_cap_data(name, product_id, code):
            data_matches.append(blob)

    if not data_matches:
        raise MissingInputFileError(
            f"No CAP data file for product {product_id} ({code}) in GCS listing"
        )
    if not schema_matches:
        raise MissingInputFileError(
            f"No CAP schema file for product {product_id} ({code}) in GCS listing"
        )
    data_blob = sorted(data_matches, key=lambda b: b.name)[0]
    schema_blob = sorted(schema_matches, key=lambda b: b.name)[0]
    return data_blob, schema_blob

def read_cap_product_from_gcs(
    cap_bucket: str,
    cap_date: str,
    product_id: str,
    gcp_project: str,
    client=None,
) -> pd.DataFrame:
    """Load one CAP product from the ingestion bucket (`{cap_date}/{product_id}/`)."""
    if client is None:
        from google.cloud import storage

        client = storage.Client(project=gcp_project)
    prefix = f"{cap_date.strip().rstrip('/')}/{product_id}/"
    blobs = _list_cap_blobs(client, cap_bucket, cap_date, product_id)
    data_blob, schema_blob = find_cap_gcs_blobs(blobs, product_id)
    code = PRODUCT_CODE.get(product_id, product_id)
    print(
        f"[CAP] Reading gs://{cap_bucket}/{prefix}{data_blob.name.split('/')[-1]} "
        f"(product {product_id}, {code})",
        flush=True,
    )

    schema_names = load_cap_schema_from_bytes(schema_blob.download_as_bytes())
    data_content = data_blob.download_as_bytes()
    frame = _read_cap_csv_content(data_content, schema_names)
    print(
        f"[CAP] Parsed product {product_id} ({code}): {len(frame):,} rows, "
        f"{len(data_content):,} bytes",
        flush=True,
    )
    return frame

def load_cap_schema_from_bytes(content: bytes) -> list[str]:
    schema_df = pd.read_csv(io.BytesIO(content))
    if "FieldName" not in schema_df.columns:
        raise InputReadError("CAP schema bytes missing FieldName column")
    return schema_df["FieldName"].astype(str).tolist()

# --- cap_curves.py ---

_FR_COL = re.compile(r"^Fr(\d+)_(\d+)$")

_MILEAGE_COL = re.compile(r"^Mileage(\d+)$")

_MP_COL = re.compile(r"^MileagePoint(\d+)$")

_MP_VAL = re.compile(r"^MileagePoint(\d+)Value(\d+)$")

def _to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")

def _norm_year(series: pd.Series) -> pd.Series:
    return _to_num(series).astype("Int64")

def _norm_plate(series: pd.Series) -> pd.Series:
    return _to_num(series).astype("Int64")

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
            part = part[part["Value"].notna()]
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
        value_cols = [c for c in df.columns if c.startswith(prefix)]
        for val_col in value_cols:
            suffix = val_col[len(prefix) :]
            term = int(suffix) if suffix.isdigit() else None
            if term is None:
                continue
            value = _to_num(df[val_col])
            part = pd.DataFrame(
                {
                    "CapId": cap_ids,
                    "Term": term,
                    "ConMiles": con_miles,
                    "Value": value,
                }
            )
            part = part[part["Value"].notna()]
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
        part = part[part["Value"].notna()]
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

# --- read_inputs.py ---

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

def _fetch_specs_from_prefix(bucket, prefix, file_specs, project_id, client):
    blob_names = list_folder_blobs(client, bucket, prefix)
    loaded = {}
    missing = []

    for key, spec in file_specs.items():
        blob_name = match_blob_name(
            blob_names,
            spec["glob"],
            reject_substr=spec.get("reject_substr"),
        )
        if blob_name is None:
            missing.append(f"{key} ({spec['glob']})")
            continue
        content = client.bucket(bucket).blob(blob_name).download_as_bytes()
        loaded[key] = read_workbook_bytes(content, spec["sheets"], label=blob_name)

    return loaded, missing

def _working_bucket(env: dict, *, override: str | None = None) -> str:
    """Bucket used for config + monthly inputs (output bucket in prod)."""
    if override:
        return override
    return env.get("output_bucket") or env["input_bucket"]


def _fetch_raw_from_gcs(paths, file_specs, client=None):
    from google.cloud import storage

    client = client or storage.Client(project=paths["gcp_project"])
    bucket = paths.get("working_bucket") or paths["output_bucket"]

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
        resolved_output = output_bucket or input_bucket
        paths = {
            "input_bucket": input_bucket,
            "output_bucket": resolved_output,
            "working_bucket": resolved_output,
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

    specs = cfg.files_for_run(segment, vehicle_type, forecast_month=forecast_month)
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
            f"gs://{paths.get('working_bucket') or paths['output_bucket']}/{paths['input_prefix']}/ "
            f"extract={summary['extract_rows']}x{summary['extract_cols']} "
            f"tcm={summary['tcm_rows']}x{summary['tcm_cols']}"
        )
        print_dataframe_previews(result, head=head)
    return result

# --- join_portfolio.py ---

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

def _coalesce_overlapping_columns(joined: pd.DataFrame) -> pd.DataFrame:
    """Prefer TCM values when extract and TCM share a column name (e.g. CAPID)."""
    out = joined.copy()
    bases = {
        col[: -len(suffix)]
        for col in out.columns
        for suffix in ("_tcm", "_extract")
        if col.endswith(suffix)
    }
    for base in sorted(bases):
        tcm_col = f"{base}_tcm"
        extract_col = f"{base}_extract"
        if tcm_col in out.columns and extract_col in out.columns:
            out[base] = out[tcm_col].where(out[tcm_col].notna(), out[extract_col])
            out = out.drop(columns=[tcm_col, extract_col])
        elif tcm_col in out.columns:
            out = out.rename(columns={tcm_col: base})
        elif extract_col in out.columns:
            out = out.rename(columns={extract_col: base})
    return out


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
    mapped = out[LOOKUP_MODEL_OUT_COL]
    if mapped.notna().any():
        out["MODEL"] = mapped.fillna(out["MODEL"])
    return out.drop(columns=["_lookup_key", LOOKUP_MODEL_OUT_COL], errors="ignore")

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
    return out

def join_extract_tcm(
    extract,
    tcm,
    model_lookups,
    benchmark_date=None,
    forecast_month=None,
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

    blank_extract = int(extract_df["__account_id__"].isna().sum())
    blank_tcm = int(tcm_df["__account_id__"].isna().sum())
    if blank_extract:
        logging.warning("Dropping %s extract row(s) with blank account id", blank_extract)
        extract_df = extract_df[extract_df["__account_id__"].notna()].copy()
    if blank_tcm:
        logging.warning("Dropping %s TCM row(s) with blank account id", blank_tcm)
        tcm_df = tcm_df[tcm_df["__account_id__"].notna()].copy()

    extract_dupes = int(extract_df["__account_id__"].duplicated().sum())
    if extract_dupes > 0:
        logging.warning(
            "Extract has %s duplicate account id(s); keeping first per id",
            extract_dupes,
        )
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

    joined = _coalesce_overlapping_columns(joined)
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
        "dropped_blank_extract_accounts": blank_extract,
        "dropped_blank_tcm_accounts": blank_tcm,
    }

    if summary["unmatched_tcm_accounts"]:
        logging.warning(
            "Join left %s TCM account(s) unmatched in extract",
            summary["unmatched_tcm_accounts"],
        )
    if summary["unmatched_extract_accounts"]:
        logging.warning(
            "Join left %s extract account(s) unmatched in TCM",
            summary["unmatched_extract_accounts"],
        )

    return {"portfolio": joined, "summary": summary}

# --- cap_valuation.py ---

CAPID_COL = "CAPID"

MONTHS_TO_MATURITY_COL = "MonthstoMaturity"

NEWUSED_COL = "NEWUSED"

def cap_plate_from_dates(dates: pd.Series) -> pd.DataFrame:
    dt = pd.to_datetime(dates, errors="coerce")
    reg_year = dt.dt.year
    reg_month = dt.dt.month
    offset = np.select([reg_month < 3, reg_month < 9], [49, 0], default=50)
    plate = (offset + (reg_year - 2000)).astype("Int64")
    return pd.DataFrame(
        {"RegYear": reg_year.astype("Int64"), "Plate": plate},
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
    plate = pd.to_numeric(portfolio["Plate"], errors="coerce").astype("Int64")
    current = pd.to_numeric(portfolio["CurrentPlate"], errors="coerce").astype("Int64")
    return (portfolio["RegYear"] == portfolio["CurrentRegYear"]) & (plate == current)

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
    if "ProjectedMileage" in portfolio.columns:
        projected = pd.to_numeric(portfolio["ProjectedMileage"], errors="coerce")
        if projected.notna().any():
            return (np.ceil(projected / 1000.0) * 1000).astype("Int64")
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

def _filter_cap_table_for_portfolio(
    table: pd.DataFrame,
    cap_ids: pd.Index | pd.Series | np.ndarray,
    book: str,
) -> pd.DataFrame:
    """Keep only CAP rows referenced by the portfolio (reduces melt memory)."""
    unique_ids = pd.Index(cap_ids).dropna().unique()
    if len(unique_ids) == 0:
        return table
    cap_col = _to_num(table["CapId"]).astype("Int64")
    filtered = table.loc[cap_col.isin(unique_ids)].copy()
    print(
        f"[CAP] {book}: filtered {len(table):,} → {len(filtered):,} rows "
        f"({len(unique_ids)} CapIds in portfolio)",
        flush=True,
    )
    return filtered

def _interp_cap_mileage(target: float, miles: np.ndarray, vals: np.ndarray) -> float:
    if miles.size == 0:
        return np.nan
    if target <= miles[0]:
        return float(vals[0])
    if target >= miles[-1]:
        return float(vals[-1])
    hi = int(np.searchsorted(miles, target, side="right"))
    lo = hi - 1
    span = miles[hi] - miles[lo]
    weight = (target - miles[lo]) / span if span else 0.0
    return float(vals[lo] + weight * (vals[hi] - vals[lo]))


def _lookup_curve_value(
    portfolio: pd.DataFrame,
    curves: pd.DataFrame,
    term_series: pd.Series,
    *,
    reg_year_col: str | None = None,
    plate_col: str | None = None,
) -> pd.Series:
    """Merge CAP curve values; interpolate across mileage bands when exact match missing."""
    orig_index = portfolio.index
    work = portfolio.copy().reset_index(drop=True)
    work["_term"] = (
        pd.to_numeric(term_series, errors="coerce")
        .reset_index(drop=True)
        .astype("Int64")
    )
    work["_miles"] = work["testtotalallowed"].astype("Int64")

    curve_subset = curves.drop_duplicates(
        subset=[c for c in curves.columns if c in {"CapId", "RegYear", "Plate", "Term", "ConMiles"}]
    )

    left_on = ["_cap_id", "_term", "_miles"]
    right_on = ["CapId", "Term", "ConMiles"]
    if reg_year_col and plate_col:
        left_on = ["_cap_id", reg_year_col, plate_col, "_term", "_miles"]
        right_on = ["CapId", "RegYear", "Plate", "Term", "ConMiles"]

    work["_cap_row"] = np.arange(len(work))
    merged = work.merge(
        curve_subset,
        left_on=left_on,
        right_on=right_on,
        how="left",
    )
    merged = merged.drop_duplicates(subset="_cap_row", keep="first")
    values = pd.to_numeric(
        merged.set_index("_cap_row")["Value"], errors="coerce"
    ).reindex(work["_cap_row"].to_numpy())

    curve_group_cols = (
        ["CapId", "RegYear", "Plate", "Term"]
        if reg_year_col and plate_col
        else ["CapId", "Term"]
    )
    key_cols = ["_cap_id", "_term"]
    if reg_year_col and plate_col:
        key_cols = ["_cap_id", reg_year_col, plate_col, "_term"]

    curve_groups = {
        key: grp.sort_values("ConMiles")
        for key, grp in curve_subset.groupby(curve_group_cols, dropna=False)
    }

    missing = work.loc[values.isna()]
    if missing.empty:
        values.index = orig_index
        return values

    for keys, grp in missing.groupby(key_cols, dropna=False):
        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        if any(pd.isna(part) for part in key_tuple):
            continue
        subset = curve_groups.get(key_tuple)
        if subset is None or subset.empty:
            continue
        miles = subset["ConMiles"].to_numpy(dtype=float)
        vals = subset["Value"].to_numpy(dtype=float)
        targets = grp["_miles"].astype(float).to_numpy()
        filled = np.interp(targets, miles, vals, left=vals[0], right=vals[-1])
        values.iloc[grp["_cap_row"].to_numpy(dtype=int)] = filled

    values.index = orig_index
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
    weight = (m - lo) / span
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

def _resolve_cap_product_tables(
    vehicle_type: str,
    cap_reader=None,
    cap_dir=None,
    cap_products: dict | None = None,
) -> dict[str, pd.DataFrame]:
    """Return raw CAP product DataFrames keyed by book type (used_gold, new_gold, black)."""
    if cap_products is not None:
        return cap_products
    if cap_reader is None:
        cap_reader = make_cap_reader(cap_dir=cap_dir)
    books = VALUATION_BOOKS[vehicle_type]
    return {key: cap_reader(product_id) for key, product_id in books.items()}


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

    tables = _resolve_cap_product_tables(
        vehicle_type,
        cap_reader=cap_reader,
        cap_dir=cap_dir,
        cap_products=cap_products,
    )

    work = _prepare_portfolio(portfolio)
    cap_ids = work["_cap_id"].dropna().unique()
    print(
        f"[CAP] Attaching valuation to {len(work):,} portfolio rows "
        f"({len(cap_ids)} unique CapIds)...",
        flush=True,
    )
    tables = {
        book: _filter_cap_table_for_portfolio(frame, cap_ids, book)
        for book, frame in tables.items()
    }

    forecast = pd.Series(np.nan, index=work.index, dtype="float64")

    print("[CAP] Building used_gold curves...", flush=True)
    used_curves = used_gold_to_long(tables["used_gold"])
    print(f"[CAP] used_gold curves: {len(used_curves):,} rows", flush=True)
    print("[CAP] Building new_gold curves...", flush=True)
    new_curves = new_gold_to_long(tables["new_gold"])
    print(f"[CAP] new_gold curves: {len(new_curves):,} rows", flush=True)
    print("[CAP] Building black_book curves...", flush=True)
    black_curves = black_book_to_long(tables["black"], vehicle_type)
    print(f"[CAP] black_book curves: {len(black_curves):,} rows", flush=True)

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
        "cap_products": list(tables.keys()),
    }
    del used_curves, new_curves, black_curves, tables, forecast
    return {"portfolio": work, "summary": summary}

# --- forecast_pl.py ---

FORECAST_VALUE_COL = "ForecastValue"

AUCTION_PERFORMANCE_KEY = "Auction Performance"

AUCTION_COSTS_KEY = "Auction Costs"

BALLOON_TCM_COL = "Residual Value - Original"

BALLOON_EXTRACT_COL = "OFPBALLOON"

AMBER_THRESHOLD = -1000

STATUS2_CAP = 1000

STATUS2_STEP = 250

def _balloon_column(portfolio: pd.DataFrame) -> pd.Series:
    """Balloon for P/L: TCM residual preferred, extract OFPBALLOON as row-level fallback."""
    tcm = (
        pd.to_numeric(portfolio[BALLOON_TCM_COL], errors="coerce")
        if BALLOON_TCM_COL in portfolio.columns
        else pd.Series(np.nan, index=portfolio.index, dtype="float64")
    )
    extract = (
        pd.to_numeric(portfolio[BALLOON_EXTRACT_COL], errors="coerce")
        if BALLOON_EXTRACT_COL in portfolio.columns
        else pd.Series(np.nan, index=portfolio.index, dtype="float64")
    )
    balloon = tcm.where(tcm.notna(), extract) if tcm.notna().any() else extract
    if not balloon.notna().any():
        raise ResidualForecastError(
            f"Portfolio missing balloon column ({BALLOON_TCM_COL} or {BALLOON_EXTRACT_COL})"
        )
    return balloon

def _status2_values(pl: pd.Series) -> pd.Series:
    """Alteryx: step P/L by 250 toward zero on negatives, capped at +/- 1000."""
    ratio = pl / STATUS2_STEP
    stepped = np.where(pl >= 0, np.floor(ratio), np.ceil(ratio)) * STATUS2_STEP
    return pd.Series(stepped, index=pl.index, dtype="float64").clip(
        lower=-STATUS2_CAP, upper=STATUS2_CAP
    )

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
    auction_perf = cfg.forecast_auction_performance(forecast_params)
    costs = cfg.forecast_auction_costs(forecast_params)

    forecast_value = pd.to_numeric(out[FORECAST_VALUE_COL], errors="coerce")
    pl_balloon = _balloon_column(out)

    out["Forecast96"] = (forecast_value * auction_perf).round(6)
    out["P/L"] = (out["Forecast96"] - pl_balloon).round(6)
    out["AfterCharges"] = (out["P/L"] - costs).round(6)

    has_forecast = forecast_value.notna()
    pl = out["P/L"]
    status = np.full(len(out), None, dtype=object)
    pl_vals = pl.to_numpy()
    has = has_forecast.to_numpy()
    status[has & (pl_vals >= 0)] = "G"
    status[has & (pl_vals < 0) & (pl_vals >= AMBER_THRESHOLD)] = "A"
    status[has & (pl_vals < AMBER_THRESHOLD)] = "R"
    out["Status"] = status

    out["Status2"] = _status2_values(pl)
    out.loc[~has_forecast, ["Status2", "Forecast96", "P/L", "AfterCharges"]] = np.nan
    return out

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

# --- stage_inputs.py ---

ALFA_EXTRACT_SOURCE_GLOB = "Alfa_Sales*.csv"

LPS_EXTRACT_DEST_GLOB = "LPS Extract*.xlsx"

# Client drops monthly extracts at the input bucket root; staging copies the latest
# match into inputs/{month}/{alfa|lps}/ with the standard destination filename.
ALFA_EXTRACT_ROOT_GLOBS = (
    "Alfa Extract*.xlsx",
    "Alfa Extract*.xls",
    "Alfa_Sales*.csv",
    "*Alfa*Extract*.xlsx",
    "*Alfa*Extract*.csv",
)
LPS_EXTRACT_ROOT_GLOBS = (
    "LPS Extract*.xlsx",
    "LPS Extract*.xls",
    "*LPS*Extract*.xlsx",
)

@dataclass
class StageCopy:
    """One file copied or verified during staging."""

    source_uri: str | None
    dest_uri: str
    action: str  # copied | converted | verified

def month_label(forecast_month: str) -> str:
    """Human month tag used in filenames, e.g. ``2026-06`` → ``June 26``."""
    return cfg.month_label(forecast_month)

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

TCM_SOURCE_RULES = (
    {
        "segment": cfg.ALFA,
        "vehicle_key": "pv",
        "source_glob": "*Car_ALFA*{label}*",
        "reject_substr": None,
    },
    {
        "segment": cfg.ALFA,
        "vehicle_key": "cv",
        "source_glob": "*CV_ALFA*{label}*",
        "reject_substr": None,
    },
    {
        "segment": cfg.LPS,
        "vehicle_key": "pv",
        "source_glob": "*Car*{label}*",
        "reject_substr": "ALFA",
    },
    {
        "segment": cfg.LPS,
        "vehicle_key": "cv",
        "source_glob": "TCM Information for Residual Risk Forecasting - CV*{label}*",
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
    return sorted(matches, key=lambda n: (len(os.path.basename(n)), n), reverse=True)[0]

def _list_root_blob_names(client, bucket: str) -> list[str]:
    """Object names at the bucket root only (no ``/`` in the path)."""
    return [
        blob.name
        for blob in client.list_blobs(bucket)
        if blob.name and "/" not in blob.name.rstrip("/")
    ]

def _match_latest_root_blob(
    client,
    bucket: str,
    patterns: tuple[str, ...] | list[str],
    reject_substr: str | None = None,
) -> str | None:
    """Pick the most recently updated root object matching any of ``patterns``."""
    names = _list_root_blob_names(client, bucket)
    reject = (reject_substr or "").lower()
    patterns_lower = [p.lower() for p in patterns]
    candidates: list[str] = []
    for name in names:
        basename = os.path.basename(name)
        if reject and reject in basename.lower():
            continue
        if any(fnmatch.fnmatch(basename.lower(), pat) for pat in patterns_lower):
            candidates.append(name)
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]

    def _blob_updated(name: str):
        blob = client.bucket(bucket).blob(name)
        blob.reload()
        return blob.updated

    return max(candidates, key=_blob_updated)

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

def stage_segment_extract_from_input_root(
    client,
    env: dict,
    forecast_month: str,
    label: str,
    segment: str,
    *,
    input_bucket: str | None = None,
    output_bucket: str | None = None,
) -> StageCopy:
    """Copy the latest segment extract from the input bucket root into the output bucket."""
    source_bucket = input_bucket or env["input_bucket"]
    dest_bucket = _working_bucket(env, override=output_bucket)
    segment = segment.strip().lower()
    if segment == cfg.ALFA:
        patterns = ALFA_EXTRACT_ROOT_GLOBS
        dest_name = f"Alfa Extract {label}.xlsx"
    elif segment == cfg.LPS:
        patterns = LPS_EXTRACT_ROOT_GLOBS
        dest_name = f"LPS Extract {label}.xlsx"
    else:
        raise StageInputError(f"Unknown segment for extract staging: {segment}")

    source_name = _match_latest_root_blob(client, source_bucket, patterns)
    if source_name is None:
        raise MissingInputFileError(
            f"No {segment.upper()} extract at gs://{source_bucket}/ root "
            f"(expected one of: {', '.join(patterns)})"
        )

    dest_path = f"{cfg.inputs_prefix(forecast_month, segment)}/{dest_name}"
    source_blob = client.bucket(source_bucket).blob(source_name)
    if source_name.lower().endswith(".csv"):
        payload = csv_bytes_to_xlsx_bytes(source_blob.download_as_bytes())
        content_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        action = "converted"
        _upload_bytes(client, dest_bucket, dest_path, payload, content_type)
    else:
        _copy_blob(client, source_bucket, source_name, dest_bucket, dest_path)
        action = "copied"

    return StageCopy(
        source_uri=f"gs://{source_bucket}/{source_name}",
        dest_uri=f"gs://{dest_bucket}/{dest_path}",
        action=action,
    )

def stage_alfa_extract(
    client,
    env: dict,
    forecast_month: str,
    label: str,
    *,
    alfa_extract_bucket: str | None = None,
    input_bucket: str | None = None,
) -> StageCopy:
    """Copy ALFA CSV from upstream bucket and save as ``Alfa Extract*.xlsx``.

    Legacy path when ALFA still lands in ``alfa_extract_bucket`` rather than the
    input bucket root. Prefer ``stage_segment_extract_from_input_root``.
    """
    source_bucket = alfa_extract_bucket or env["alfa_extract_bucket"]
    dest_bucket = _working_bucket(env, override=input_bucket)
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
    output_bucket: str | None = None,
) -> list[StageCopy]:
    """Copy TCM workbooks from upstream bucket into alfa/ and lps/ on the output bucket."""
    source_bucket = tcm_bucket or env["tcm_bucket"]
    dest_bucket = _working_bucket(env, override=output_bucket)
    names = _list_blob_names(client, source_bucket)
    copies: list[StageCopy] = []

    for rule in TCM_SOURCE_RULES:
        source_name = _match_blob_name(
            names,
            rule["source_glob"].format(label=label),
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
    output_bucket: str | None = None,
) -> StageCopy:
    """Confirm LPS Extract already exists in the output bucket (not copied here)."""
    bucket = _working_bucket(env, override=output_bucket)
    prefix = cfg.inputs_prefix(forecast_month, cfg.LPS)
    names = list_folder_blobs(client, bucket, prefix)
    match = match_blob_name(names, LPS_EXTRACT_DEST_GLOB)
    if match is None:
        raise MissingInputFileError(
            f"LPS Extract not found in gs://{bucket}/{prefix}/ "
            f"(expected {LPS_EXTRACT_DEST_GLOB!r} — upload manually or pre-stage)"
        )
    dest_path = match
    return StageCopy(
        source_uri=None,
        dest_uri=f"gs://{bucket}/{dest_path}",
        action="verified",
    )


def _monthly_file_specs(segment: str, forecast_month: str) -> dict:
    """Union of monthly input globs for both vehicle types in one segment."""
    specs: dict = {}
    for vehicle_type in cfg.VEHICLE_TYPES:
        for key, spec in cfg.files_for_run(
            segment, vehicle_type, forecast_month=forecast_month
        ).items():
            if key not in cfg.STATIC_FILES:
                specs[key] = spec
    return specs


def _verify_specs_in_prefix(
    client,
    bucket: str,
    prefix: str,
    file_specs: dict,
    *,
    label: str,
) -> list[StageCopy]:
    """Fail fast if any required glob is missing under a GCS prefix."""
    blob_names = list_folder_blobs(client, bucket, prefix)
    verified: list[StageCopy] = []
    for key, spec in file_specs.items():
        blob_name = match_blob_name(
            blob_names,
            spec["glob"],
            reject_substr=spec.get("reject_substr"),
        )
        if blob_name is None:
            raise MissingInputFileError(
                f"Missing {label}/{key} ({spec['glob']!r}) "
                f"in gs://{bucket}/{prefix.rstrip('/')}/"
            )
        verified.append(
            StageCopy(
                source_uri=None,
                dest_uri=f"gs://{bucket}/{blob_name}",
                action="verified",
            )
        )
    return verified


def verify_monthly_inputs_present(
    client,
    env: dict,
    forecast_month: str,
    *,
    output_bucket: str | None = None,
) -> list[StageCopy]:
    """Verify static config + all ALFA/LPS monthly inputs exist on the output bucket."""
    bucket = _working_bucket(env, override=output_bucket)
    verified: list[StageCopy] = []
    verified.extend(
        _verify_specs_in_prefix(
            client,
            bucket,
            cfg.static_prefix(),
            cfg.STATIC_FILES,
            label="config",
        )
    )
    for segment in cfg.SEGMENTS:
        prefix = cfg.inputs_prefix(forecast_month, segment)
        verified.extend(
            _verify_specs_in_prefix(
                client,
                bucket,
                prefix,
                _monthly_file_specs(segment, forecast_month),
                label=segment,
            )
        )
    return verified


def _storage_client(project: str):
    try:
        from google.cloud import storage

        return storage.Client(project=project)
    except Exception as exc:
        raise StageInputError(f"Failed to create GCS client: {exc}") from exc

def print_stage_preview(summary: dict):
    month = summary.get("forecast_month", "")
    print(
        f"[stage_inputs] {month} "
        f"→ gs://{summary.get('output_bucket')}/"
        f"{cfg.inputs_prefix(month, cfg.ALFA)}/"
    )
    for item in summary.get("files", []):
        print(
            f"  {item['action']:10} {item.get('source') or '(existing)'} → {item['dest']}"
        )


def stage_monthly_inputs(
    forecast_month=None,
    input_bucket=None,
    output_bucket=None,
    alfa_extract_bucket=None,
    tcm_bucket=None,
    gcp_project=None,
    skip_staging=False,
    preview=True,
):
    """Airflow task: stage monthly inputs into the output bucket.

    When staging is enabled (``copy_inputs: true``):
      * Copy the **latest** ALFA + LPS extracts from the **input bucket root**
        into ``output/residual-forecast/inputs/{month}/{alfa|lps}/``.
      * Copy TCM workbooks from the upstream TCM bucket into the same tree.

    When ``skip_staging`` is true, verify all required files already exist
    on the output bucket (no copy).
    """
    if not forecast_month:
        raise StageInputError("forecast_month is required (e.g. 2026-09)")

    env = resolve_env_config()
    if input_bucket:
        env = {**env, "input_bucket": input_bucket}
    if output_bucket:
        env = {**env, "output_bucket": output_bucket}
    if alfa_extract_bucket:
        env = {**env, "alfa_extract_bucket": alfa_extract_bucket}
    if tcm_bucket:
        env = {**env, "tcm_bucket": tcm_bucket}
    project = gcp_project or env["gcp_project"]
    label = month_label(forecast_month)
    client = _storage_client(project)

    actions: list[StageCopy] = []
    if skip_staging:
        actions = verify_monthly_inputs_present(client, env, forecast_month)
    else:
        actions.append(
            stage_segment_extract_from_input_root(
                client, env, forecast_month, label, cfg.ALFA
            )
        )
        actions.append(
            stage_segment_extract_from_input_root(
                client, env, forecast_month, label, cfg.LPS
            )
        )
        actions.extend(stage_tcm_files(client, env, forecast_month, label))

    summary = {
        "forecast_month": forecast_month,
        "month_label": label,
        "input_bucket": env["input_bucket"],
        "output_bucket": env["output_bucket"],
        "skipped_copy": skip_staging,
        "verified_only": skip_staging,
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
