"""Add portfolio CapIds to sample CAP CSVs so local Step 3/4 testing returns values.

Run from ``astro_1``::

    python scripts/augment_sample_cap.py --sample-dir ../../sample_files --top-n 30
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from include.residualforecast import input_config as cfg
from include.residualforecast.cap_config import VALUATION_BOOKS
from include.residualforecast.join_portfolio import join_extract_tcm
from include.residualforecast.read_cap import (
    find_cap_file,
    read_cap_csv,
    write_cap_csv,
    _schema_path_for_data,
)
from tests.residualforecast.local_reader import read_inputs_from_local

TEMPLATE_CAP_ID = 103009


def _portfolio_cap_ids(sample_dir: Path, vehicle_type: str, top_n: int) -> list[int]:
    inputs = read_inputs_from_local(sample_dir, vehicle_type, preview=False)
    joined = join_extract_tcm(
        inputs["extract"],
        inputs["tcm"],
        inputs["model_lookups"],
        forecast_month="2026-06",
    )
    counts = (
        pd.to_numeric(joined["portfolio"]["CAPID"], errors="coerce")
        .dropna()
        .astype(int)
        .value_counts()
    )
    return counts.head(top_n).index.tolist()


def _clone_cap_rows(df: pd.DataFrame, template_cap_id: int, new_cap_ids: list[int]) -> pd.DataFrame:
    cap_num = pd.to_numeric(df["CapId"], errors="coerce")
    template = df[cap_num == template_cap_id].copy()
    if template.empty:
        template = df.head(12).copy()

    blocks = []
    existing = set(cap_num.dropna().astype(int))
    for cap_id in new_cap_ids:
        if cap_id in existing:
            continue
        block = template.copy()
        block["CapId"] = str(cap_id)
        blocks.append(block)
    if not blocks:
        return pd.DataFrame()
    return pd.concat(blocks, ignore_index=True)


def augment_product(cap_dir: Path, product_id: str, new_cap_ids: list[int]) -> int:
    data_path = find_cap_file(cap_dir, product_id)
    schema_path = _schema_path_for_data(data_path)
    df = read_cap_csv(data_path, schema_path)
    extra = _clone_cap_rows(df, TEMPLATE_CAP_ID, new_cap_ids)
    if extra.empty:
        return 0
    out = pd.concat([df, extra], ignore_index=True)
    write_cap_csv(out, data_path, schema_path)
    return len(extra)


def augment_cap_dir(cap_dir: Path, vehicle_type: str, top_n: int) -> dict:
    cap_ids = _portfolio_cap_ids(cap_dir.parent, vehicle_type, top_n)
    books = VALUATION_BOOKS[vehicle_type]
    added = {}
    for book, product_id in books.items():
        added[book] = augment_product(cap_dir, product_id, cap_ids)
    return {"cap_ids": cap_ids, "rows_added": added}


def main():
    parser = argparse.ArgumentParser(description="Augment sample CAP files for local testing")
    parser.add_argument(
        "--sample-dir",
        type=Path,
        default=ROOT.parent.parent / "sample_files",
        help="Path to sample_files (contains capfiles/)",
    )
    parser.add_argument("--top-n", type=int, default=30, help="Top N portfolio CapIds to add")
    args = parser.parse_args()

    cap_dir = args.sample_dir / "capfiles"
    if not cap_dir.is_dir():
        raise SystemExit(f"capfiles not found: {cap_dir}")

    print(f"Augmenting CAP files in {cap_dir} (top {args.top_n} CapIds)...")
    pv = augment_cap_dir(cap_dir, cfg.PV, args.top_n)
    print("PV:", pv)
    cv = augment_cap_dir(cap_dir, cfg.CV, min(args.top_n, 15))
    print("CV:", cv)


if __name__ == "__main__":
    main()
