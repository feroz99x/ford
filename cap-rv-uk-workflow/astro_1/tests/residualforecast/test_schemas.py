import pandas as pd

from include.residualforecast import schemas


def test_standardize_extract_renames_cap_id():
    raw = pd.DataFrame([[1, "Ford", 99]], columns=["PROPOSAL", "MANUFACTURER", "CAP ID"])
    header = ["PROPOSAL", "MANUFACTURER", "CAP ID"]
    out = schemas.standardize_extract(raw, header)
    assert "CAPID" in out.columns
    assert "CAP ID" not in out.columns


def test_parse_forecast_params_reads_first_row():
    df = pd.DataFrame([{"Auction Performance": 0.993, "Auction Costs": 221}])
    params = schemas.parse_forecast_params(df)
    assert params["Auction Performance"] == 0.993
    assert params["Auction Costs"] == 221
