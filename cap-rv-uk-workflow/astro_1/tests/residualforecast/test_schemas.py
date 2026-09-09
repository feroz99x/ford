import pandas as pd

from include.residualforecast.operators.data_prep_operators import (
    parse_forecast_params,
    standardize_extract,
)


def test_standardize_extract_renames_cap_id():
    raw = pd.DataFrame([[1, "Ford", 99]], columns=["PROPOSAL", "MANUFACTURER", "CAP ID"])
    header = ["PROPOSAL", "MANUFACTURER", "CAP ID"]
    out = standardize_extract(raw, header)
    assert "CAPID" in out.columns
    assert "CAP ID" not in out.columns


def test_standardize_extract_preserves_alfa_tail_columns():
    raw = pd.DataFrame(
        [[1] * 31],
        columns=[f"col{i}" for i in range(26)]
        + [
            "0080_series",
            "0020_modelcode",
            "0001_productcode",
            "0001_product",
            "0080_entitywers",
        ],
    )
    header = [f"h{i}" for i in range(26)]
    out = standardize_extract(raw, header)
    assert len(out.columns) == 31
    assert out["0080_series"].iloc[0] == 1
    assert "0080_entitywers" in out.columns


def test_parse_forecast_params_reads_first_row():
    df = pd.DataFrame([{"Auction Performance": 0.993, "Auction Costs": 221}])
    params = parse_forecast_params(df)
    assert params["Auction Performance"] == 0.993
    assert params["Auction Costs"] == 221
