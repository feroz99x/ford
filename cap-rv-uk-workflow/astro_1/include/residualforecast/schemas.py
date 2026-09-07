"""Turn raw Excel sheets into consistently named DataFrames."""

import pandas as pd


def lps_header_names(header_df):
    """First column of LPS Header.xlsx is the ordered field list."""
    col = header_df.columns[0]
    names = header_df[col].dropna().astype(str).str.strip().tolist()
    return [n for n in names if n]


def standardize_extract(raw_df, header_names):
    """Apply LPS Header positionally (Alteryx Dynamic Rename).

    Alfa Extract has 31 columns: the first 26 use LPS Header names; columns 27–31
    (``0080_series``, product codes, etc.) are appended with their source names.
    LPS Extract has only 26 columns and is unchanged.
    """
    count = min(len(header_names), raw_df.shape[1])
    out = raw_df.iloc[:, :count].copy()
    out.columns = header_names[:count]
    if "CAP ID" in out.columns:
        out = out.rename(columns={"CAP ID": "CAPID"})

    if raw_df.shape[1] > count:
        for idx in range(count, raw_df.shape[1]):
            col_name = str(raw_df.columns[idx]).strip()
            if col_name:
                out[col_name] = raw_df.iloc[:, idx]

    return out


def standardize_tcm(raw_df):
    out = raw_df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    return out


def parse_forecast_params(sheet1_df):
    if sheet1_df.empty:
        return {}
    row = sheet1_df.iloc[0]
    return {str(k).strip(): row[k] for k in sheet1_df.columns}


def standardize_model_lookups(lookups_df):
    out = lookups_df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    return out


def ascii_column_names(ascii_df):
    col = ascii_df.columns[0]
    return ascii_df[col].dropna().astype(str).tolist()
