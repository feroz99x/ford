"""Write Excel reports to GCS and run the full DAG tasks."""

from __future__ import annotations

import gc
from functools import lru_cache
from pathlib import Path

import pandas as pd

import include.residualforecast.gcp_config as cfg
from include.residualforecast.gcp_config import (
    OutputWriteError,
    ResidualForecastError,
    VALUATION_BOOKS,
    build_paths,
)
from include.path_utils import safe_join, safe_open
from include.residualforecast.utils import (
    accounts_to_excel_bytes,
    upload_bytes_to_gcs,
)
from include.residualforecast.operators.data_prep_operators import (
    apply_forecast_pl,
    attach_cap_valuation,
    join_extract_tcm,
    make_cap_reader,
    read_inputs,
)

SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "schemas"
ACCOUNTS_SHEET = "Accounts"
AUCTION_PERFORMANCE_KEY = cfg.AUCTION_PERFORMANCE_KEY
AUCTION_COSTS_KEY = cfg.AUCTION_COSTS_KEY

SCHEMA_BY_VEHICLE = {
    cfg.PV: "PV_ANALYSED_ACCOUNTS",
    cfg.CV: "CV_ANALYSED_ACCOUNTS",
}


def _parse_yaml(text: str) -> dict:
    """Load a schema baseline YAML file."""
    import yaml

    doc = yaml.safe_load(text)
    if not isinstance(doc, dict) or "fields" not in doc:
        raise ValueError("Schema YAML must be a mapping with a 'fields' list")
    return doc


@lru_cache(maxsize=4)
def load_schema(vehicle_type: str) -> dict:
    """Load the YAML schema contract for PV or CV."""
    vehicle_type = vehicle_type.upper()
    code = SCHEMA_BY_VEHICLE.get(vehicle_type)
    if not code:
        raise ValueError(f"No output schema for vehicle type: {vehicle_type}")
    path = SCHEMAS_DIR / f"{code}.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"Output schema not found: {path}")
    return _parse_yaml(path.read_text(encoding="utf-8"))


def column_names(schema: dict) -> list[str]:
    return [field["name"] for field in schema["fields"]]


def output_columns(vehicle_type: str) -> list[str]:
    """Return ordered column names for the vehicle-type ALL report."""
    return column_names(load_schema(vehicle_type))


def core_output_columns() -> list[str]:
    """First 41 shared columns from the PV YAML schema (lazy-loaded)."""
    return column_names(load_schema(cfg.PV))[:41]


def __getattr__(name: str):
    if name == "CORE_OUTPUT_COLUMNS":
        return core_output_columns()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _auction_performance_from_schema(schema: dict, forecast_params: dict) -> float:
    default = float(schema.get("auction_performance_default", cfg.DEFAULT_AUCTION_PERFORMANCE))
    return cfg.forecast_auction_performance(forecast_params, default=default)


def _auction_costs_from_schema(schema: dict, forecast_params: dict) -> float:
    default = float(schema.get("auction_costs_default", cfg.DEFAULT_AUCTION_COSTS))
    return cfg.forecast_auction_costs(forecast_params, default=default)


def _cast_series(series: pd.Series, field_type: str) -> pd.Series:
    if field_type == "DateTime":
        return pd.to_datetime(series, errors="coerce")
    if field_type in {"Int32", "Int64"}:
        numeric = pd.to_numeric(series, errors="coerce")
        return numeric.round(0).astype("Int64")
    if field_type in {"Decimal", "Float64", "Float"}:
        return pd.to_numeric(series, errors="coerce").astype("float64")
    if field_type == "Boolean":
        return series.astype("boolean")
    return series.astype("object")


def apply_schema(df: pd.DataFrame, schema: dict) -> pd.DataFrame:
    """Select, order, and cast columns per the YAML schema contract."""
    out = pd.DataFrame(index=df.index)
    for field in schema["fields"]:
        name = field["name"]
        out[name] = df[name] if name in df.columns else pd.NA
        out[name] = _cast_series(out[name], field["type"])
    expected = len(schema["fields"])
    if schema.get("total_fields") and schema["total_fields"] != expected:
        raise ValueError(
            f"Schema {schema.get('code')}: total_fields={schema['total_fields']} "
            f"but fields list has {expected}"
        )
    return out


def format_analysed_accounts(
    portfolio: pd.DataFrame,
    forecast_params: dict,
    vehicle_type: str,
) -> pd.DataFrame:
    """Shape portfolio rows into the Analysed Accounts export layout."""
    vehicle_type = vehicle_type.upper()
    schema = load_schema(vehicle_type)

    out = apply_schema(portfolio, schema)
    out[AUCTION_PERFORMANCE_KEY] = _auction_performance_from_schema(
        schema, forecast_params
    )
    out[AUCTION_COSTS_KEY] = _auction_costs_from_schema(schema, forecast_params)
    return out


def portfolio_to_excel_bytes(
    portfolio: pd.DataFrame,
    forecast_params: dict,
    vehicle_type: str,
) -> bytes:
    """Serialize the Accounts sheet to an in-memory Excel workbook."""
    accounts = format_analysed_accounts(portfolio, forecast_params, vehicle_type)
    return accounts_to_excel_bytes(accounts)


def write_excel_local(
    base_dir: str | Path,
    filename: str,
    portfolio: pd.DataFrame,
    forecast_params: dict,
    vehicle_type: str,
):
    """Write Analysed Accounts under ``base_dir`` using a containment-checked path."""
    output_root = str(base_dir).strip()
    if not output_root:
        raise OutputWriteError("base_dir is required for local Excel output")

    content = portfolio_to_excel_bytes(portfolio, forecast_params, vehicle_type)
    with safe_open(output_root, filename, mode="wb") as handle:
        handle.write(content)
    return safe_join(output_root, filename)


def combine_accounts(
    lps_accounts: pd.DataFrame,
    alfa_accounts: pd.DataFrame,
    vehicle_type: str,
) -> pd.DataFrame:
    """Append ALFA rows after LPS (Alteryx union order) on the shared schema."""
    schema = load_schema(vehicle_type)
    lps = apply_schema(lps_accounts, schema)
    alfa = apply_schema(alfa_accounts, schema)
    return pd.concat([lps, alfa], ignore_index=True, sort=False)


def _load_cap_products(cap_reader, vehicle_type: str) -> dict:
    books = VALUATION_BOOKS[vehicle_type]
    products = {}
    for key, product_id in books.items():
        code = cfg.PRODUCT_CODE.get(product_id, product_id)
        print(
            f"[{vehicle_type}] Loading CAP {key} (product {product_id}, {code})...",
            flush=True,
        )
        frame = cap_reader(product_id)
        products[key] = frame
        print(
            f"[{vehicle_type}] Loaded CAP {key}: {len(frame):,} rows, "
            f"{len(frame.columns)} columns",
            flush=True,
        )
    return products


def _min_forecast_pct() -> float:
    return cfg.min_forecast_populated_pct()


def _require_forecast_coverage(results: list[dict], vehicle_type: str) -> None:
    minimum = _min_forecast_pct()
    for result in results:
        pct = float(result["summary"].get("forecast_populated_pct", 0.0))
        if pct < minimum:
            segment = result["summary"].get("segment", "?")
            raise OutputWriteError(
                f"{vehicle_type}/{segment}: only {pct:.1f}% of rows have ForecastValue "
                f"(minimum {minimum}%)"
            )


def _run_segment_pipeline(
    segment: str,
    vehicle_type: str,
    forecast_month: str,
    cap_date: str,
    cap_reader=None,
    cap_products=None,
) -> dict:
    """Run read → join → CAP → P/L for one segment (in memory)."""
    print(f"[{vehicle_type}/{segment}] Starting segment pipeline...", flush=True)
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
    print(
        f"[{vehicle_type}/{segment}] Joined portfolio: {joined['summary']['joined_rows']} rows",
        flush=True,
    )
    if cap_products is None and cap_reader is None:
        paths = inputs["paths"]
        cap_reader = make_cap_reader(
            cap_bucket=paths["cap_bucket"],
            cap_date=cap_date,
            gcp_project=paths["gcp_project"],
        )
    print(f"[{vehicle_type}/{segment}] Attaching CAP valuation...", flush=True)
    valued = attach_cap_valuation(
        joined["portfolio"],
        vehicle_type,
        cap_reader=cap_reader,
        cap_products=cap_products,
    )
    print(
        f"[{vehicle_type}/{segment}] CAP valuation complete: "
        f"{valued['summary'].get('forecast_populated_pct', 0)}% ForecastValue populated",
        flush=True,
    )
    print(f"[{vehicle_type}/{segment}] Applying forecast P/L...", flush=True)
    forecast_params = inputs["forecast_params"]
    portfolio = apply_forecast_pl(valued["portfolio"], forecast_params)
    summary = {
        **joined["summary"],
        **valued["summary"],
        "rows": len(portfolio),
        "segment": segment,
    }
    del inputs, joined, valued
    print(
        f"[{vehicle_type}/{segment}] Forecast complete: {len(portfolio)} rows",
        flush=True,
    )
    return {
        "portfolio": portfolio,
        "forecast_params": forecast_params,
        "summary": summary,
    }


def write_combined_report(
    vehicle_type: str,
    forecast_month: str | None = None,
    cap_date: str | None = None,
    output_bucket: str | None = None,
    gcp_project: str | None = None,
    combined_output_prefix: str | None = None,
    lps_accounts: pd.DataFrame | None = None,
    alfa_accounts: pd.DataFrame | None = None,
    local_output_dir: str | Path | None = None,
    preview: bool = True,
) -> dict:
    """Write the LPS+ALFA combined ALL workbook to GCS or a local folder."""
    if not forecast_month:
        raise OutputWriteError("forecast_month is required")

    vehicle_type = vehicle_type.upper()
    paths = build_paths(forecast_month, cfg.ALFA)
    bucket = output_bucket or paths["output_bucket"]
    project = gcp_project or paths["gcp_project"]
    combined_prefix = (
        combined_output_prefix or paths["combined_output_prefix"]
    ).rstrip("/")
    filename = cfg.combined_report_filename(vehicle_type)

    if lps_accounts is None or alfa_accounts is None:
        cap_date = cap_date or cfg.cap_date_from_month(forecast_month)
        paths = build_paths(forecast_month, cfg.ALFA)
        print(
            f"[{vehicle_type}] Loading CAP books from "
            f"gs://{paths['cap_bucket']}/{cap_date}/",
            flush=True,
        )
        from google.cloud import storage

        gcs_client = storage.Client(project=paths["gcp_project"])
        cap_reader = make_cap_reader(
            cap_bucket=paths["cap_bucket"],
            cap_date=cap_date,
            gcp_project=paths["gcp_project"],
            client=gcs_client,
        )
        cap_products = _load_cap_products(cap_reader, vehicle_type)
        lps_result = _run_segment_pipeline(
            cfg.LPS,
            vehicle_type,
            forecast_month,
            cap_date,
            cap_products=cap_products,
        )
        lps_rows = lps_result["summary"]["rows"]
        lps_accounts = format_analysed_accounts(
            lps_result["portfolio"],
            lps_result["forecast_params"],
            vehicle_type,
        )
        lps_coverage = {"summary": lps_result["summary"]}
        del lps_result
        gc.collect()

        alfa_result = _run_segment_pipeline(
            cfg.ALFA,
            vehicle_type,
            forecast_month,
            cap_date,
            cap_products=cap_products,
        )
        _require_forecast_coverage([lps_coverage, alfa_result], vehicle_type)
        alfa_accounts = format_analysed_accounts(
            alfa_result["portfolio"],
            alfa_result["forecast_params"],
            vehicle_type,
        )
        alfa_rows = alfa_result["summary"]["rows"]
        del alfa_result, cap_products, cap_reader, gcs_client
        gc.collect()
    else:
        lps_rows = len(lps_accounts)
        alfa_rows = len(alfa_accounts)

    combined = combine_accounts(lps_accounts, alfa_accounts, vehicle_type)
    combined_fv_pct = float(combined["ForecastValue"].notna().mean() * 100) if len(combined) else 0.0
    minimum = _min_forecast_pct()
    if combined_fv_pct < minimum:
        raise OutputWriteError(
            f"{vehicle_type} combined ALL: only {combined_fv_pct:.1f}% of rows have "
            f"ForecastValue (minimum {minimum}%)"
        )

    write_info = {
        "filename": filename,
        "lps_rows": lps_rows,
        "alfa_rows": alfa_rows,
        "combined_rows": len(combined),
        "vehicle_type": vehicle_type,
    }

    if local_output_dir and str(local_output_dir).strip():
        output_root = str(local_output_dir).strip()
        excel_bytes = accounts_to_excel_bytes(combined)
        with safe_open(output_root, filename, mode="wb") as handle:
            handle.write(excel_bytes)
        local_path = safe_join(output_root, filename)
        write_info["local_path"] = local_path
        write_info["gcs_uri"] = None
    else:
        blob_path = f"{combined_prefix}/{filename}"
        upload_bytes_to_gcs(
            bucket,
            blob_path,
            accounts_to_excel_bytes(combined),
            project,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        write_info["gcs_uri"] = f"gs://{bucket}/{blob_path}"
        write_info["local_path"] = None

    # Do not include the combined DataFrame in the return value — Airflow tasks
    # would serialize it into XCom (large memory / DB pressure). Output is GCS/local file.
    result = {
        "vehicle_type": vehicle_type,
        "forecast_month": forecast_month,
        "write_summary": write_info,
        "summary": write_info,
        "paths": {
            **paths,
            "combined_output_prefix": combined_prefix,
        },
    }

    if preview:
        target = write_info.get("gcs_uri") or write_info.get("local_path")
        print(
            f"[{vehicle_type}] wrote {write_info['combined_rows']} rows "
            f"(lps={write_info['lps_rows']} alfa={write_info['alfa_rows']}) → {target}"
        )

    return result


def run_vehicle_forecast(
    vehicle_type,
    forecast_month=None,
    cap_date=None,
    preview=True,
    **kwargs,
):
    """Airflow task: run LPS + ALFA pipelines and write one combined ALL file to GCS."""
    vehicle_type = vehicle_type.upper()
    if vehicle_type not in cfg.VEHICLE_TYPES:
        raise ResidualForecastError(f"Unknown vehicle type: {vehicle_type}")
    if not forecast_month:
        raise ResidualForecastError("forecast_month is required")

    if not cap_date:
        cap_date = cfg.cap_date_from_month(forecast_month)

    result = write_combined_report(
        vehicle_type=vehicle_type,
        forecast_month=forecast_month,
        cap_date=cap_date,
        preview=preview,
    )
    return result["write_summary"]


# Back-compat alias for older imports/tests.
combine_segment_reports = write_combined_report
run_segment_forecast = run_vehicle_forecast
