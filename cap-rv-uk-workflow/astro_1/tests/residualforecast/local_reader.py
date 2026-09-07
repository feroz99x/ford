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
    segment=None,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    from include.residualforecast import input_config as cfg
    from include.residualforecast.join_portfolio import (
        join_extract_tcm,
        print_portfolio_preview,
    )

    inputs = read_inputs_from_local(
        input_dir, vehicle_type, segment=segment, preview=False
    )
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


def cap_valuation_from_local(
    input_dir,
    vehicle_type,
    segment=None,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    from include.residualforecast.cap_valuation import (
        attach_cap_valuation,
        print_cap_valuation_preview,
    )

    joined = join_portfolio_from_local(
        input_dir,
        vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        preview=False,
    )
    cap_dir = Path(input_dir) / "capfiles"
    valued = attach_cap_valuation(joined["portfolio"], vehicle_type, cap_dir=cap_dir)
    joined["portfolio"] = valued["portfolio"]
    joined["cap_summary"] = valued["summary"]
    if preview:
        print_cap_valuation_preview(joined, head=head)
    return joined


def forecast_pipeline_from_local(
    input_dir,
    vehicle_type,
    segment=None,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    from include.residualforecast.forecast_pl import (
        apply_forecast_pl,
        print_forecast_pl_preview,
    )
    from include.residualforecast.cap_valuation import print_cap_valuation_preview

    valued = cap_valuation_from_local(
        input_dir,
        vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        preview=False,
    )
    valued["portfolio"] = apply_forecast_pl(
        valued["portfolio"], valued["forecast_params"]
    )
    valued["pl_summary"] = {
        "status_counts": valued["portfolio"]["Status"].value_counts().to_dict(),
    }
    if preview:
        print_cap_valuation_preview(valued, head=head)
        print_forecast_pl_preview(valued, head=head)
    return valued


def write_report_from_local(
    input_dir,
    vehicle_type,
    segment=None,
    output_dir=None,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    from include.residualforecast.output_schema import format_analysed_accounts
    from include.residualforecast.write_report import print_write_preview, write_excel_local

    result = forecast_pipeline_from_local(
        input_dir,
        vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        preview=False,
    )
    from include.residualforecast import input_config as cfg

    seg = segment or cfg.ALFA
    accounts = format_analysed_accounts(
        result["portfolio"], result["forecast_params"], vehicle_type
    )
    out_dir = Path(output_dir or input_dir) / "outputs" / seg
    path = out_dir / cfg.segment_report_filename(vehicle_type)
    write_excel_local(path, result["portfolio"], result["forecast_params"], vehicle_type)
    result["accounts"] = accounts
    result["write_summary"] = {
        "filename": path.name,
        "rows": len(accounts),
        "segment": seg,
        "local_path": str(path),
    }
    if preview:
        print_write_preview(result, head=head)
    return result


def combine_reports_from_local(
    input_dir,
    vehicle_type,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    from include.residualforecast import input_config as cfg
    from include.residualforecast.combine_segments import combine_segment_reports
    from include.residualforecast.write_report import read_excel_accounts

    out_root = Path(input_dir) / "outputs"
    lps_path = out_root / cfg.LPS / cfg.segment_report_filename(vehicle_type)
    alfa_path = out_root / cfg.ALFA / cfg.segment_report_filename(vehicle_type)
    if not lps_path.is_file() or not alfa_path.is_file():
        raise MissingInputFileError(
            f"Run write_report_from_local for both LPS and ALFA first "
            f"({lps_path}, {alfa_path})"
        )

    lps_accounts = read_excel_accounts(lps_path.read_bytes())
    alfa_accounts = read_excel_accounts(alfa_path.read_bytes())
    combined_dir = out_root / "combined"
    result = combine_segment_reports(
        vehicle_type,
        forecast_month=forecast_month,
        lps_accounts=lps_accounts,
        alfa_accounts=alfa_accounts,
        local_output_dir=str(combined_dir),
        preview=preview,
        head=head,
    )
    return result


def read_inputs_from_local(input_dir, vehicle_type, segment=None, preview=True, head=10):
    from include.residualforecast import input_config as cfg
    from include.residualforecast.read_inputs import (
        print_dataframe_previews,
        standardize_inputs,
    )

    segment = segment or cfg.ALFA
    specs = cfg.files_for_run(segment, vehicle_type)
    raw = fetch_raw_from_local(input_dir, specs)
    result = standardize_inputs(raw, vehicle_type)
    result["paths"] = {"segment": segment}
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
