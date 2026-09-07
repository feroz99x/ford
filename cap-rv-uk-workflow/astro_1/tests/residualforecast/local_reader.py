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


def join_portfolio_from_local(
    input_dir,
    vehicle_type,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    from include.residualforecast.join_portfolio import (
        join_extract_tcm,
        print_portfolio_preview,
    )

    inputs = read_inputs_from_local(input_dir, vehicle_type, preview=False)
    joined = join_extract_tcm(
        inputs["extract"],
        inputs["tcm"],
        inputs["model_lookups"],
        forecast_month=forecast_month,
    )
    inputs["portfolio"] = joined["portfolio"]
    inputs["join_summary"] = joined["summary"]
    if preview:
        print_portfolio_preview(inputs, head=head)
    return inputs


def read_inputs_from_local(input_dir, vehicle_type, preview=True, head=10):
    from include.residualforecast import input_config as cfg
    from include.residualforecast.read_inputs import (
        print_dataframe_previews,
        standardize_inputs,
    )

    specs = cfg.files_for_vehicle_type(vehicle_type)
    raw = fetch_raw_from_local(input_dir, specs)
    result = standardize_inputs(raw, vehicle_type)
    if preview:
        print_dataframe_previews(result, head=head)
    return result


if __name__ == "__main__":
    import sys

    from include.residualforecast import input_config as cfg

    sample_dir = Path(__file__).resolve().parents[3].parent / "sample_files"
    vehicle_type = (sys.argv[1] if len(sys.argv) > 1 else cfg.PV).upper()
    if vehicle_type not in cfg.VEHICLE_TYPES:
        raise SystemExit(f"vehicle_type must be PV or CV, got: {vehicle_type}")

    if len(sys.argv) > 2 and sys.argv[2].lower() == "join":
        join_portfolio_from_local(sample_dir, vehicle_type, preview=True)
    else:
        read_inputs_from_local(sample_dir, vehicle_type, preview=True)
