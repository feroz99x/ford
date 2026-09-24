"""Build small deterministic input/output files for fast unit tests (≤50 rows)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

import include.residualforecast.gcp_config as cfg

FORECAST_MONTH = "2026-06"
BENCHMARK = pd.Timestamp("2026-05-31")

LPS_HEADER_NAMES = [
    "PROPOSAL",
    "MANUFACTURER",
    "MODEL",
    "DERIVATIVE",
    "ENGINESIZE",
    "DOORS",
    "TRANSMISSION",
    "ENGINETYPE",
    "BODYSTYLE",
    "REGNO",
    "REGDATE",
    "MATURITYDATE",
    "PUCHASEDATE",
    "OFPBALLOON",
    "NEWUSED",
    "ANNUALMILES",
    "CTERM",
    "INITIALMILES",
    "MODELYEAR",
    "CAPID",
    "DLRCODE",
    "DLRNAME",
    "PROGNUM",
    "FINCOMP",
    "FIELD25",
    "CRPROGNAME",
]

# Account ranges (max 50 rows in any combined ALL file).
ALFA_PV_IDS = list(range(10001, 10026))  # 25
ALFA_CV_IDS = list(range(10001, 10016))  # 15
LPS_PV_IDS = list(range(20001, 20026))  # 25
LPS_CV_IDS = list(range(20001, 20011))  # 10

CAP_ID = 103009


def resources_root() -> Path:
    return Path(__file__).resolve().parent


def inputs_dir() -> Path:
    return resources_root() / "inputs"


def capfiles_dir() -> Path:
    return inputs_dir() / "capfiles"


def expected_dir() -> Path:
    return resources_root() / "expected"


def manifest_path() -> Path:
    return resources_root() / "manifest.json"


def _extract_row(proposal: int, model: str = "Puma", balloon: float = 12000.0) -> dict:
    return {
        "PROPOSAL": proposal,
        "MANUFACTURER": "Ford",
        "MODEL": model,
        "DERIVATIVE": "ST-Line",
        "ENGINESIZE": "1.0",
        "DOORS": "5",
        "TRANSMISSION": "Manual",
        "ENGINETYPE": "Petrol",
        "BODYSTYLE": "Hatchback",
        "REGNO": f"AB{proposal % 100:02d} CDE",
        "REGDATE": pd.Timestamp("2024-03-07"),
        "MATURITYDATE": pd.Timestamp("2027-06-01"),
        "PUCHASEDATE": pd.Timestamp("2024-03-01"),
        "OFPBALLOON": balloon,
        "NEWUSED": "N",
        "ANNUALMILES": 10000,
        "CTERM": 36,
        "INITIALMILES": 0,
        "MODELYEAR": 2024,
        "CAPID": CAP_ID,
        "DLRCODE": 100,
        "DLRNAME": "Test Dealer",
        "PROGNUM": 1,
        "FINCOMP": "Ford Credit",
        "FIELD25": "",
        "CRPROGNAME": "TestProg",
    }


def _tcm_row(proposal: int, model: str = "Puma", balloon: float = 12000.0) -> dict:
    return {
        "Edited Account Number (LA)": proposal,
        "Residual Value - Original": balloon,
        "Fuel Type": "Petrol",
        "Vehicle Identification Number (VIN)": f"VIN{proposal}",
        "Model": model,
        "ASSET_TYPE_CD": "PV",
        "Market": "UK",
        "Vehicle Model (LA)": model,
        "Asset Type": "Car",
    }


def _build_extract(ids: list[int]) -> pd.DataFrame:
    return pd.DataFrame([_extract_row(pid, model="Puma" if pid % 2 else "Fiesta") for pid in ids])


def _build_tcm(ids: list[int]) -> pd.DataFrame:
    return pd.DataFrame(
        [_tcm_row(pid, model="Puma" if pid % 2 else "Fiesta") for pid in ids]
    )


def _write_cap_product(cap_dir: Path, product_id: str, code: str, schema: list[str], row: list):
    cap_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"{FORECAST_MONTH}-01_{product_id}_{code}"
    schema_path = cap_dir / f"{prefix}.schema.csv"
    data_path = cap_dir / f"{prefix}.csv"
    pd.DataFrame({"FieldName": schema}).to_csv(schema_path, index=False)
    pd.DataFrame([row], columns=schema).to_csv(data_path, index=False, header=False)


def _build_capfiles(cap_dir: Path):
    """Minimal CAP books for PV + CV valuation (one CapId, enough terms/mileage)."""
    used_schema = ["CapId", "Year", "Letter", "Mileage1", "Fr12_1", "Fr18_1", "Fr24_1", "Fr36_1"]
    used_row = [CAP_ID, 2024, 24, 30, 10000, 9500, 9000, 8500]
    _write_cap_product(cap_dir, "1242", "CPRRVU", used_schema, used_row)
    _write_cap_product(cap_dir, "1359", "LPRRVU", used_schema, used_row)

    new_schema = [
        "CapId",
        "MileagePoint01",
        "MileagePoint01Value06",
        "MileagePoint01Value12",
        "MileagePoint01Value18",
        "MileagePoint01Value24",
        "MileagePoint01Value36",
    ]
    new_row = [CAP_ID, 30, 11000, 10500, 10000, 9500, 9000]
    _write_cap_product(cap_dir, "1204", "CPRRVN", new_schema, new_row)
    _write_cap_product(cap_dir, "1206", "LPRRVN", new_schema, new_row)

    black_schema = ["CapId", "Year", "Letter", "Mileage1", "Clean1", "Average1"]
    black_row = [CAP_ID, 2024, 24, 20, 11000, 10500]
    _write_cap_product(cap_dir, "1324", "CPRVAL", black_schema, black_row)
    _write_cap_product(cap_dir, "1202", "LPRVAL", black_schema, black_row)


def build_inputs(inputs: Path):
    inputs.mkdir(parents=True, exist_ok=True)

    # Row 0 is the pandas header row; all 26 names live in column A below it.
    pd.DataFrame({"Column": LPS_HEADER_NAMES}).to_excel(
        inputs / "LPS Header.xlsx", sheet_name="Sheet1", index=False
    )

    params = pd.DataFrame(
        [{"Auction Performance": 0.993, "Auction Costs": 221.0}]
    )
    lookups = pd.DataFrame(
        {
            "ModelInput": ["PUMA", "FIESTA", "ECOSPORT"],
            "rEPORTModel": ["Puma", "Fiesta", "Ecosport"],
        }
    )
    with pd.ExcelWriter(inputs / "Forecast Parameters.xlsx", engine="openpyxl") as writer:
        params.to_excel(writer, sheet_name="Sheet1", index=False)
        lookups.to_excel(writer, sheet_name="Lookups", index=False)

    all_alfa_ids = sorted(set(ALFA_PV_IDS + ALFA_CV_IDS))
    all_lps_ids = sorted(set(LPS_PV_IDS + LPS_CV_IDS))
    _build_extract(all_alfa_ids).to_excel(inputs / "Alfa Extract June 26.xlsx", index=False)
    _build_extract(all_lps_ids).to_excel(inputs / "LPS Extract June 26.xlsx", index=False)

    def _write_tcm(df: pd.DataFrame, path: Path):
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="sheet1", index=False, startrow=1)

    _write_tcm(
        _build_tcm(ALFA_PV_IDS),
        inputs / "TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx",
    )
    _write_tcm(
        _build_tcm(ALFA_CV_IDS),
        inputs / "TCM Information for Residual Risk Forecasting - CV_ALFA June 26.xlsx",
    )
    _write_tcm(
        _build_tcm(LPS_PV_IDS),
        inputs / "TCM Information for Residual Risk Forecasting - Car LPS June 26.xlsx",
    )
    _write_tcm(
        _build_tcm(LPS_CV_IDS),
        inputs / "TCM Information for Residual Risk Forecasting - CV LPS June 26.xlsx",
    )

    _build_capfiles(inputs / "capfiles")


def build_expected(expected: Path, inputs: Path):
    """Run the local pipeline and save reference ALL outputs."""
    from tests.residualforecast.local_reader import run_vehicle_forecast_local

    expected.mkdir(parents=True, exist_ok=True)
    out_root = expected / "_build_tmp"
    manifest = {"forecast_month": FORECAST_MONTH, "outputs": []}

    for vehicle_type in cfg.VEHICLE_TYPES:
        result = run_vehicle_forecast_local(
            inputs,
            vehicle_type,
            output_root=out_root,
            forecast_month=FORECAST_MONTH,
            preview=False,
        )
        summary = result["write_summary"]
        src = Path(summary["local_path"])
        dest = expected / src.name
        dest.write_bytes(src.read_bytes())
        manifest["outputs"].append(
            {
                "vehicle_type": vehicle_type,
                "filename": src.name,
                "combined_rows": summary["combined_rows"],
                "lps_rows": summary["lps_rows"],
                "alfa_rows": summary["alfa_rows"],
            }
        )

    manifest_path().write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    import shutil

    shutil.rmtree(out_root, ignore_errors=True)


def _resources_up_to_date() -> bool:
    return (
        manifest_path().is_file()
        and inputs_dir().is_dir()
        and bool(list(expected_dir().glob("*.xlsx")))
    )


def build_all(force: bool = False) -> Path:
    root = resources_root()
    if force or not _resources_up_to_date():
        build_inputs(inputs_dir())
        build_expected(expected_dir(), inputs_dir())
    return root


if __name__ == "__main__":
    build_all(force=True)
    print(f"Built test resources under {resources_root()}")
