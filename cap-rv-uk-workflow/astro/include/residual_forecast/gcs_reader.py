"""Residual Forecast — GCS input reader.

Lists objects under a run-date prefix in the input bucket, matches each required
manifest entry to a blob by filename glob, and reads the configured worksheet(s)
into pandas DataFrames — returning both the DataFrames and a lightweight,
XCom-safe metadata manifest describing what was found / missing / unreadable.

``pandas`` is imported lazily (inside the read function) so this module and the
config manifest can be imported and unit-tested in environments without pandas.
The GCS ``storage`` client is injectable so tests never touch real GCS.
"""
import fnmatch
import io
import os

from include.logging_config import get_logger
from include.residual_forecast import input_config as cfg
from include.residual_forecast.exceptions import InputFileReadException

logger = get_logger(__name__)


def _storage_client(project_id):
    """Return a google-cloud-storage Client (imported lazily)."""
    from google.cloud import storage

    return storage.Client(project=project_id)


def _join_prefix(prefix):
    """Normalise a run-date prefix to end with exactly one '/'."""
    if not prefix:
        return ""
    return prefix.rstrip("/") + "/"


def _list_blobs(client, bucket, prefix):
    """List (name, size) for every object under ``prefix`` in ``bucket``.

    Isolated in its own function so tests can patch it without a real client.
    """
    normalized = _join_prefix(prefix)
    blobs = client.list_blobs(bucket, prefix=normalized)
    return [(b.name, getattr(b, "size", None)) for b in blobs]


def _match_blob(blob_names, filename_glob, prefix):
    """Return the blob name whose basename matches ``filename_glob`` (case-insensitive).

    If several match, the shortest basename wins (a deterministic tie-break that
    prefers the least-decorated name); returns None when nothing matches. Only
    objects directly under the prefix are considered (no nested sub-folders).
    """
    normalized = _join_prefix(prefix)
    pattern = filename_glob.lower()
    matches = []
    for name in blob_names:
        if normalized and not name.startswith(normalized):
            continue
        rel = name[len(normalized):] if normalized else name
        if "/" in rel:  # skip anything in a nested sub-folder
            continue
        basename = os.path.basename(name)
        if fnmatch.fnmatch(basename.lower(), pattern):
            matches.append(name)
    if not matches:
        return None
    return sorted(matches, key=lambda n: (len(os.path.basename(n)), n))[0]


def _download_bytes(client, bucket, blob_name):
    """Download a blob's bytes. Isolated for test patching."""
    return client.bucket(bucket).blob(blob_name).download_as_bytes()


def _read_workbook(content, sheets):
    """Read the requested sheets of an xlsx (bytes) into DataFrames.

    Args:
        content: raw xlsx bytes.
        sheets: {sheet_name_or_index: header_row_index_or_None}.

    Returns:
        {sheet_key: DataFrame} — pandas imported lazily here.
    """
    import pandas as pd

    result = {}
    for sheet_key, header_row in sheets.items():
        df = pd.read_excel(
            io.BytesIO(content),
            sheet_name=sheet_key,
            header=header_row,  # None => no header row; positional columns
            engine="openpyxl",
        )
        result[sheet_key] = df
    return result


def _sheet_metadata(df):
    """Build XCom-safe metadata for a single sheet DataFrame."""
    columns = [str(c) for c in df.columns.tolist()]
    return {
        "rows": int(df.shape[0]),
        "cols": int(df.shape[1]),
        "columns": columns[:60],  # cap to keep XCom small on very wide sheets
        "columns_truncated": len(columns) > 60,
    }


def read_inputs(vehicle_types, bucket, run_date_prefix, project_id, client=None):
    """Discover + read every required input file for the given vehicle types.

    Args:
        vehicle_types: iterable of vehicle-type codes (e.g. ["PV", "CV"]).
        bucket: GCS bucket name.
        run_date_prefix: object-name prefix / date folder (e.g. "2026-07-01").
        project_id: GCP project for the storage client.
        client: optional pre-built storage client (injected in tests).

    Returns:
        (dataframes, manifest) where:
          * dataframes: {file_key: {sheet_key: DataFrame}} for every file read OK
          * manifest:   XCom-safe dict summarising each required file:
                {
                  file_key: {
                    "description", "used_by", "status",
                    "filename_glob",
                    "found": bool,
                    "blob": <name or None>,
                    "size_bytes": <int or None>,
                    "read_ok": bool,
                    "error": <str or None>,
                    "sheets": {sheet_key: {rows, cols, columns, ...}},
                  }, ...
                }

    Does not raise on missing/unreadable files — it records them in the manifest.
    The calling operator decides how to act (so it can distinguish genuinely
    unexpected gaps from the known NEEDS_SOURCING files).
    """
    required = cfg.required_files(vehicle_types)
    client = client or _storage_client(project_id)

    blob_pairs = _list_blobs(client, bucket, run_date_prefix)
    blob_names = [name for name, _size in blob_pairs]
    size_by_name = {name: size for name, size in blob_pairs}
    logger.info(
        "Listed %d object(s) under gs://%s/%s",
        len(blob_names), bucket, _join_prefix(run_date_prefix),
    )

    dataframes = {}
    manifest = {}

    for key, spec in required.items():
        entry = {
            "description": spec["description"],
            "used_by": list(spec["used_by"]),
            "status": spec["status"],
            "filename_glob": spec["filename_glob"],
            "found": False,
            "blob": None,
            "size_bytes": None,
            "read_ok": False,
            "error": None,
            "sheets": {},
        }

        blob_name = _match_blob(blob_names, spec["filename_glob"], run_date_prefix)
        if blob_name is None:
            logger.warning(
                "Input '%s' NOT FOUND (pattern '%s', status=%s)",
                key, spec["filename_glob"], spec["status"],
            )
            manifest[key] = entry
            continue

        entry["found"] = True
        entry["blob"] = blob_name
        entry["size_bytes"] = size_by_name.get(blob_name)

        try:
            content = _download_bytes(client, bucket, blob_name)
            sheet_frames = _read_workbook(content, spec["sheets"])
        except Exception as e:  # noqa: BLE001 — recorded, not raised, per contract
            entry["error"] = f"{type(e).__name__}: {e}"
            logger.error("Input '%s' found but FAILED to read: %s", key, entry["error"])
            manifest[key] = entry
            continue

        entry["read_ok"] = True
        dataframes[key] = sheet_frames
        for sheet_key, df in sheet_frames.items():
            entry["sheets"][str(sheet_key)] = _sheet_metadata(df)
        logger.info(
            "Input '%s' read OK from %s (%d sheet(s))",
            key, blob_name, len(sheet_frames),
        )

        manifest[key] = entry

    return dataframes, manifest


def classify_manifest(manifest):
    """Split a manifest into actionable buckets for reporting / gating.

    Returns a dict with lists of file keys:
        {
          "ok":               read successfully,
          "missing_expected": AVAILABLE files that were not found (real problem),
          "missing_sourcing": NEEDS_SOURCING files not found (expected — ask for them),
          "unreadable":       found but failed to parse,
        }
    """
    buckets = {
        "ok": [],
        "missing_expected": [],
        "missing_sourcing": [],
        "unreadable": [],
    }
    for key, entry in manifest.items():
        if entry["read_ok"]:
            buckets["ok"].append(key)
        elif entry["found"] and not entry["read_ok"]:
            buckets["unreadable"].append(key)
        elif entry["status"] == cfg.NEEDS_SOURCING:
            buckets["missing_sourcing"].append(key)
        else:
            buckets["missing_expected"].append(key)
    return buckets
