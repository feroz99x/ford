"""Local folder fetch and full-pipeline runs — for tests and manual validation.

Write combined ALL reports to a fixed local folder (mirrors GCS):

    tests/output/{forecast_month}/
        combined/PV Analysed Accounts ALL.xlsx
        combined/CV Analysed Accounts ALL.xlsx

Run via pytest (opt-in, not part of the default suite):

    pytest tests/residualforecast/test_e2e_local_outputs.py -m e2e -s

Or directly:

    python tests/residualforecast/local_reader.py run-all
    python tests/residualforecast/local_reader.py run-all CV --month 2026-06
"""

import fnmatch
import json
import os
from pathlib import Path

from include.residualforecast.gcp_config import InputReadError, MissingInputFileError


def default_output_root() -> Path:
    return Path(__file__).resolve().parents[1] / "output"


def default_sample_dir() -> Path:
    return Path(__file__).resolve().parents[3].parent / "sample_files"


def segment_output_path(output_root, forecast_month, segment, vehicle_type):
    import include.residualforecast.gcp_config as cfg

    return (
        Path(output_root)
        / forecast_month
        / segment
        / cfg.segment_report_filename(vehicle_type)
    )


def month_output_root(output_root, forecast_month):
    return Path(output_root) / forecast_month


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
    import include.residualforecast.gcp_config as cfg
    from include.residualforecast.operators.data_prep_operators import join_extract_tcm

    inputs = read_inputs_from_local(
        input_dir,
        vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        preview=False,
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
        print(f"[join] portfolio rows={len(inputs['portfolio'])}")
    return inputs


def cap_valuation_from_local(
    input_dir,
    vehicle_type,
    segment=None,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    from include.residualforecast.operators.data_prep_operators import attach_cap_valuation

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
        s = joined.get("cap_summary", {})
        print(f"[cap] forecast_populated={s.get('forecast_populated_pct')}%")
    return joined


def forecast_pipeline_from_local(
    input_dir,
    vehicle_type,
    segment=None,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    import include.residualforecast.gcp_config as cfg
    from include.residualforecast.operators.data_prep_operators import apply_forecast_pl

    valued = cap_valuation_from_local(
        input_dir,
        vehicle_type,
        segment=segment,
        forecast_month=forecast_month,
        preview=False,
    )
    valued["portfolio"] = apply_forecast_pl(
        valued["portfolio"],
        valued["forecast_params"],
    )
    valued["pl_summary"] = {
        "status_counts": valued["portfolio"]["Status"].value_counts().to_dict(),
    }
    if preview:
        print(f"[pl] status={valued['pl_summary']['status_counts']}")
    return valued


def run_vehicle_forecast_local(
    input_dir,
    vehicle_type,
    output_root=None,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    """Run LPS + ALFA pipelines in memory and write one combined ALL file locally."""
    import include.residualforecast.gcp_config as cfg
    from include.residualforecast.operators.data_load_operators import (
        format_analysed_accounts,
        write_combined_report,
    )

    lps = forecast_pipeline_from_local(
        input_dir,
        vehicle_type,
        segment=cfg.LPS,
        forecast_month=forecast_month,
        preview=False,
    )
    alfa = forecast_pipeline_from_local(
        input_dir,
        vehicle_type,
        segment=cfg.ALFA,
        forecast_month=forecast_month,
        preview=False,
    )
    lps_accounts = format_analysed_accounts(
        lps["portfolio"], lps["forecast_params"], vehicle_type
    )
    alfa_accounts = format_analysed_accounts(
        alfa["portfolio"], alfa["forecast_params"], vehicle_type
    )

    output_root = Path(output_root or default_output_root())
    combined_dir = month_output_root(output_root, forecast_month) / "combined"
    result = write_combined_report(
        vehicle_type,
        forecast_month=forecast_month,
        lps_accounts=lps_accounts,
        alfa_accounts=alfa_accounts,
        local_output_dir=str(combined_dir),
        preview=preview,
    )
    result["write_summary"]["local_path"] = str(
        combined_dir / cfg.combined_report_filename(vehicle_type)
    )
    return result


def run_full_pipeline_local(
    input_dir,
    output_root=None,
    forecast_month="2026-06",
    vehicle_types=None,
    preview=True,
):
    """Run PV and CV combined ALL reports into ``output_root``."""
    import include.residualforecast.gcp_config as cfg

    output_root = Path(output_root or default_output_root())
    vehicle_types = tuple(vehicle_types or cfg.VEHICLE_TYPES)

    combined_reports = []
    skipped = []

    for vehicle_type in vehicle_types:
        try:
            result = run_vehicle_forecast_local(
                input_dir,
                vehicle_type,
                output_root=output_root,
                forecast_month=forecast_month,
                preview=preview,
            )
            combined_reports.append(result["write_summary"])
        except MissingInputFileError as exc:
            skipped.append({"vehicle_type": vehicle_type, "reason": str(exc)})
            if preview:
                print(f"[skip] {vehicle_type}: {exc}")

    month_dir = month_output_root(output_root, forecast_month)
    manifest = {
        "forecast_month": forecast_month,
        "input_dir": str(Path(input_dir).resolve()),
        "output_root": str(month_dir.resolve()),
        "combined_reports": combined_reports,
        "skipped": skipped,
    }
    month_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = month_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)

    if preview:
        print(
            f"\n[run_full_pipeline_local] wrote {len(combined_reports)} combined reports "
            f"→ {month_dir}"
        )
        print(f"  manifest: {manifest_path}")

    return manifest


def read_inputs_from_local(
    input_dir,
    vehicle_type,
    segment=None,
    forecast_month="2026-06",
    preview=True,
    head=10,
):
    import include.residualforecast.gcp_config as cfg
    from include.residualforecast.operators.data_prep_operators import standardize_inputs

    segment = segment or cfg.ALFA
    specs = cfg.files_for_run(segment, vehicle_type, forecast_month=forecast_month)
    raw = fetch_raw_from_local(input_dir, specs)
    result = standardize_inputs(raw, vehicle_type)
    result["paths"] = {"segment": segment}
    if preview:
        s = result["summary"]
        print(f"[read] extract={s['extract_rows']} tcm={s['tcm_rows']}")
    return result


if __name__ == "__main__":
    import argparse

    import include.residualforecast.gcp_config as cfg

    parser = argparse.ArgumentParser(description="Run residual forecast locally.")
    parser.add_argument(
        "command",
        nargs="?",
        default="read",
        choices=["read", "join", "run-all"],
        help="read inputs, join portfolio, or write all reports to tests/output/",
    )
    parser.add_argument(
        "vehicle_type",
        nargs="?",
        default=cfg.PV,
        help="PV or CV (ignored for run-all)",
    )
    parser.add_argument(
        "--input-dir",
        default=str(default_sample_dir()),
        help="Folder with sample Excel + capfiles/",
    )
    parser.add_argument(
        "--output-dir",
        default=str(default_output_root()),
        help="Root folder for written reports (default: tests/output/)",
    )
    parser.add_argument("--month", default="2026-06", help="Forecast month YYYY-MM")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    if not input_dir.is_dir():
        raise SystemExit(f"Input directory not found: {input_dir}")

    if args.command == "run-all":
        run_full_pipeline_local(
            input_dir,
            output_root=args.output_dir,
            forecast_month=args.month,
            preview=True,
        )
    else:
        vehicle_type = args.vehicle_type.upper()
        if vehicle_type not in cfg.VEHICLE_TYPES:
            raise SystemExit(f"vehicle_type must be PV or CV, got: {vehicle_type}")
        if args.command == "join":
            join_portfolio_from_local(input_dir, vehicle_type, preview=True)
        else:
            read_inputs_from_local(input_dir, vehicle_type, preview=True)
