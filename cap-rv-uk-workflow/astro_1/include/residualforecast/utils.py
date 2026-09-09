"""Small shared helpers for GCS blob matching and Excel I/O."""

import fnmatch
import io
import os

import pandas as pd

from include.residualforecast.gcp_config import InputReadError, OutputWriteError

ACCOUNTS_SHEET = "Accounts"


def match_blob_name(names, pattern, reject_substr=None):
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
    # Prefer the longest basename — usually the fully-qualified monthly workbook name.
    return sorted(matches, key=lambda n: (len(os.path.basename(n)), n), reverse=True)[0]


def list_blob_names(client, bucket, prefix=""):
    prefix = prefix.rstrip("/")
    if prefix:
        prefix = prefix + "/"
    return [blob.name for blob in client.list_blobs(bucket, prefix=prefix)]


def list_folder_blobs(client, bucket, prefix):
    prefix = prefix.rstrip("/") + "/" if prefix else ""
    names = []
    for blob in client.list_blobs(bucket, prefix=prefix):
        rel = blob.name[len(prefix):] if prefix else blob.name
        if "/" in rel:
            continue
        names.append(blob.name)
    return names


def read_workbook_bytes(content, sheets, label="workbook"):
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


def accounts_to_excel_bytes(accounts):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        accounts.to_excel(writer, sheet_name=ACCOUNTS_SHEET, index=False)
    return buffer.getvalue()


def read_excel_accounts(content):
    return pd.read_excel(
        io.BytesIO(content),
        sheet_name=ACCOUNTS_SHEET,
        engine="openpyxl",
    )


def upload_bytes_to_gcs(bucket, blob_path, content, project_id, content_type, client=None):
    from google.cloud import storage

    try:
        client = client or storage.Client(project=project_id)
        blob = client.bucket(bucket).blob(blob_path.lstrip("/"))
        blob.upload_from_string(content, content_type=content_type)
    except Exception as exc:
        raise OutputWriteError(
            f"Failed to upload gs://{bucket}/{blob_path}: {exc}"
        ) from exc


def download_blob_bytes(bucket, blob_path, project_id, client=None):
    from google.cloud import storage

    client = client or storage.Client(project=project_id)
    blob = client.bucket(bucket).blob(blob_path.lstrip("/"))
    if not blob.exists():
        raise OutputWriteError(f"Blob not found: gs://{bucket}/{blob_path}")
    return blob.download_as_bytes()
