"""Load headerless CAP CSV files using companion .schema.csv column names."""

from __future__ import annotations

import fnmatch
import io
from pathlib import Path

import pandas as pd

from include.residualforecast.cap_config import PRODUCT_CODE
from include.residualforecast.exceptions import InputReadError, MissingInputFileError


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
    data_cols = len(first_line.split(","))
    use_names = schema_names[:data_cols]
    return pd.read_csv(
        io.BytesIO(data_content),
        header=None,
        names=use_names,
        dtype=str,
        low_memory=False,
    )


def find_cap_file(cap_dir: Path, product_id: str) -> Path:
    """Locate a CAP CSV under ``cap_dir`` for ``product_id`` (e.g. 1242)."""
    cap_dir = Path(cap_dir)
    code = PRODUCT_CODE.get(product_id)
    if code is None:
        raise InputReadError(f"Unknown CAP product id: {product_id}")

    pattern = f"*_{product_id}_{code}*.csv"
    matches = [
        p
        for p in cap_dir.iterdir()
        if p.is_file()
        and "schema" not in p.name.lower()
        and fnmatch.fnmatch(p.name, pattern)
    ]
    if not matches:
        raise MissingInputFileError(
            f"No CAP file matching {pattern!r} in {cap_dir}"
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
        if "schema" in name.lower():
            if fnmatch.fnmatch(name, f"*_{product_id}_{code}*.schema.csv"):
                schema_matches.append(blob)
        elif fnmatch.fnmatch(name, f"*_{product_id}_{code}*.csv"):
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
    blobs = _list_cap_blobs(client, cap_bucket, cap_date, product_id)
    data_blob, schema_blob = find_cap_gcs_blobs(blobs, product_id)

    schema_names = load_cap_schema_from_bytes(schema_blob.download_as_bytes())
    data_content = data_blob.download_as_bytes()
    return _read_cap_csv_content(data_content, schema_names)


def load_cap_schema_from_bytes(content: bytes) -> list[str]:
    schema_df = pd.read_csv(io.BytesIO(content))
    if "FieldName" not in schema_df.columns:
        raise InputReadError("CAP schema bytes missing FieldName column")
    return schema_df["FieldName"].astype(str).tolist()


def write_cap_csv(df: pd.DataFrame, data_path: Path, schema_path: Path | None = None) -> None:
    """Write CAP data CSV (no header) using schema column order."""
    data_path = Path(data_path)
    schema_path = Path(schema_path) if schema_path else _schema_path_for_data(data_path)
    names = load_cap_schema(schema_path)
    if data_path.is_file():
        with data_path.open(encoding="utf-8", errors="replace") as handle:
            data_cols = len(handle.readline().split(","))
    else:
        data_cols = len(names)
    use_names = names[:data_cols]

    out = df.copy()
    for col in use_names:
        if col not in out.columns:
            out[col] = ""
    out[use_names].to_csv(data_path, header=False, index=False)
