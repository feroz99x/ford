"""Local folder fetch — for tests only."""

import fnmatch
import os
from pathlib import Path

from include.residualforecast.exceptions import InputReadError, MissingInputFileError


def _match_file(directory, pattern):
    pattern_lower = pattern.lower()
    matches = []
    for name in os.listdir(directory):
        if fnmatch.fnmatch(name.lower(), pattern_lower):
            matches.append(name)
    if not matches:
        return None
    return sorted(matches, key=lambda n: (len(n), n))[0]


def _read_workbook(path, sheets):
    import pandas as pd

    path = Path(path)
    out = {}
    for sheet_key, header_row in sheets.items():
        try:
            out[sheet_key] = pd.read_excel(
                path,
                sheet_name=sheet_key,
                header=header_row,
                engine="openpyxl",
            )
        except Exception as exc:
            raise InputReadError(
                f"Failed to read {path.name} sheet {sheet_key}: {exc}"
            ) from exc
    return out


def fetch_raw_from_local(input_dir, file_specs):
    input_dir = Path(input_dir)
    if not input_dir.is_dir():
        raise MissingInputFileError(f"Input directory not found: {input_dir}")

    loaded = {}
    missing = []

    for key, spec in file_specs.items():
        filename = _match_file(input_dir, spec["glob"])
        if filename is None:
            missing.append(f"{key} ({spec['glob']})")
            continue
        loaded[key] = _read_workbook(input_dir / filename, spec["sheets"])

    if missing:
        raise MissingInputFileError(
            f"Missing input file(s) in {input_dir}: {', '.join(missing)}"
        )

    return loaded


def read_inputs_from_local(input_dir, vehicle_type):
    from include.residualforecast import input_config as cfg
    from include.residualforecast.read_inputs import standardize_inputs

    specs = cfg.files_for_vehicle_type(vehicle_type)
    raw = fetch_raw_from_local(input_dir, specs)
    return standardize_inputs(raw, vehicle_type)
