"""Tests for the Residual Forecast Step-1 input reading.

Covers:
  * include.residual_forecast.input_config.required_files (pure logic)
  * include.residual_forecast.gcs_reader (blob matching, read orchestration,
    manifest classification) with GCS + pandas fully mocked
  * plugins.residual_forecast.read_inputs_operator (task orchestration) with the
    reader mocked

No real GCS, no pandas/openpyxl needed — the reader's pandas call
(``_read_workbook``) and GCS calls (``_list_blobs`` / ``_download_bytes``) are
patched, matching the stubbing approach in tests/conftest.py.
"""
from unittest.mock import MagicMock, patch

import pytest

from include.residual_forecast import input_config as cfg
from include.residual_forecast import gcs_reader
from include.residual_forecast.exceptions import (
    InputFileReadException,
    MissingInputFileException,
)
from plugins.residual_forecast import read_inputs_operator as op


# ─── Fakes for pandas-free sheet metadata ─────────────────────────────────────
class _FakeColumns:
    def __init__(self, cols):
        self._cols = cols

    def tolist(self):
        return list(self._cols)


class _FakeDF:
    def __init__(self, rows, cols, columns):
        self.shape = (rows, cols)
        self.columns = _FakeColumns(columns)


# ─── input_config.required_files ──────────────────────────────────────────────
def test_required_files_pv_excludes_cv_only_files():
    files = cfg.required_files(["PV"])
    assert "tcm_pv" in files
    assert "tcm_cv" not in files
    assert "forecast_parameters" in files  # shared file still present
    assert "extract" in files  # extract is shared by PV and CV, not PV-only


def test_required_files_cv_excludes_pv_only_files():
    files = cfg.required_files(["CV"])
    assert "tcm_cv" in files
    assert "tcm_pv" not in files
    assert "extract" in files  # extract is shared by PV and CV, not CV-only


def test_required_files_both_returns_full_manifest_minus_obsolete():
    files = cfg.required_files(["PV", "CV"])
    # required_files() returns every non-OBSOLETE manifest entry when both
    # vehicle types are requested — gdms_options_maturity is intentionally
    # excluded since it was confirmed obsolete by the business.
    non_obsolete_keys = {
        k for k, spec in cfg.INPUT_FILES.items() if spec["status"] != cfg.OBSOLETE
    }
    assert set(files) == non_obsolete_keys
    assert "gdms_options_maturity" not in files


def test_required_files_unknown_type_raises():
    with pytest.raises(ValueError):
        cfg.required_files(["ZZ"])


# ─── gcs_reader._match_blob ───────────────────────────────────────────────────
def test_match_blob_exact_name():
    names = ["2026-07-01/Forecast Parameters.xlsx", "2026-07-01/LPS Header.xlsx"]
    assert (
        gcs_reader._match_blob(names, "Forecast Parameters.xlsx", "2026-07-01")
        == "2026-07-01/Forecast Parameters.xlsx"
    )


def test_match_blob_glob_with_month_suffix():
    names = ["2026-07-01/Alfa Extract FORMATTED June 26.xlsx"]
    assert gcs_reader._match_blob(names, "Alfa Extract*.xlsx", "2026-07-01") == names[0]


def test_match_blob_case_insensitive():
    names = ["2026-07-01/forecast parameters.XLSX"]
    assert gcs_reader._match_blob(names, "Forecast Parameters.xlsx", "2026-07-01") == names[0]


def test_match_blob_returns_none_when_absent():
    names = ["2026-07-01/Something Else.xlsx"]
    assert gcs_reader._match_blob(names, "GDMS Request*Maturity Rpt.xlsx", "2026-07-01") is None


def test_match_blob_ignores_nested_subfolders():
    names = ["2026-07-01/nested/Forecast Parameters.xlsx"]
    assert gcs_reader._match_blob(names, "Forecast Parameters.xlsx", "2026-07-01") is None


# ─── gcs_reader.read_inputs + classify_manifest ───────────────────────────────
def _patched_reader(present_names, read_side_effect=None):
    """Context managers patching the GCS + pandas boundary of gcs_reader."""
    def fake_list(client, bucket, prefix):
        return [(n, 999) for n in present_names]

    def fake_download(client, bucket, blob):
        return b"fake-xlsx-bytes"

    def fake_read(content, sheets):
        if read_side_effect:
            read_side_effect()
        return {k: _FakeDF(10, 3, ["a", "b", "c"]) for k in sheets}

    return (
        patch.object(gcs_reader, "_list_blobs", fake_list),
        patch.object(gcs_reader, "_download_bytes", fake_download),
        patch.object(gcs_reader, "_read_workbook", fake_read),
    )


def test_required_files_excludes_obsolete_gdms_for_all_vehicle_types():
    # Confirmed obsolete by the business (email, 2026-09) — must never be
    # returned as required, for PV, CV, or both.
    assert "gdms_options_maturity" not in cfg.required_files(["PV"])
    assert "gdms_options_maturity" not in cfg.required_files(["CV"])
    assert "gdms_options_maturity" not in cfg.required_files(["PV", "CV"])


def test_gdms_manifest_entry_is_marked_obsolete():
    assert cfg.INPUT_FILES["gdms_options_maturity"]["status"] == cfg.OBSOLETE
    assert cfg.INPUT_FILES["gdms_options_maturity"]["used_by"] == ()


def test_read_inputs_pv_has_no_missing_sourcing_now_gdms_is_obsolete():
    prefix = "2026-07-01"
    present = [
        f"{prefix}/Forecast Parameters.xlsx",
        f"{prefix}/LPS Header.xlsx",
        f"{prefix}/CPRVAL ASCII File Names.xlsx",
        f"{prefix}/CPRRVN ASCII File Names.xlsx",
        f"{prefix}/CPRRVU ASCII File Names.xlsx",
        f"{prefix}/Alfa Extract FORMATTED June 26.xlsx",
        f"{prefix}/TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx",
    ]
    p_list, p_dl, p_read = _patched_reader(present)
    with p_list, p_dl, p_read:
        dfs, manifest = gcs_reader.read_inputs(
            ["PV"], "bkt", prefix, "proj", client=object()
        )
    buckets = gcs_reader.classify_manifest(manifest)

    # GDMS is now OBSOLETE, not NEEDS_SOURCING — required_files() never returns
    # it, so with all 7 remaining PV files present, nothing should be missing.
    assert "gdms_options_maturity" not in manifest
    assert buckets["missing_sourcing"] == []
    assert buckets["missing_expected"] == []
    assert buckets["unreadable"] == []
    assert set(buckets["ok"]) == {
        "forecast_parameters", "lps_header", "cprval_ascii_names",
        "cprrvn_ascii_names", "cprrvu_ascii_names", "extract", "tcm_pv",
    }
    # DataFrames returned only for read-OK files; sheet metadata captured.
    assert "forecast_parameters" in dfs
    assert manifest["forecast_parameters"]["sheets"]["Sheet1"]["rows"] == 10


def test_read_inputs_flags_available_file_missing_as_expected_gap():
    prefix = "2026-07-01"
    # Present everything a PV run needs EXCEPT lps_header (an AVAILABLE file).
    present = [
        f"{prefix}/Forecast Parameters.xlsx",
        f"{prefix}/CPRVAL ASCII File Names.xlsx",
        f"{prefix}/CPRRVN ASCII File Names.xlsx",
        f"{prefix}/CPRRVU ASCII File Names.xlsx",
        f"{prefix}/Alfa Extract FORMATTED June 26.xlsx",
        f"{prefix}/TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx",
    ]
    p_list, p_dl, p_read = _patched_reader(present)
    with p_list, p_dl, p_read:
        _dfs, manifest = gcs_reader.read_inputs(
            ["PV"], "bkt", prefix, "proj", client=object()
        )
    buckets = gcs_reader.classify_manifest(manifest)
    assert "lps_header" in buckets["missing_expected"]


def test_read_inputs_records_unreadable_file():
    prefix = "2026-07-01"
    present = [f"{prefix}/Forecast Parameters.xlsx"]

    def boom():
        raise ValueError("corrupt workbook")

    p_list, p_dl, p_read = _patched_reader(present, read_side_effect=boom)
    with p_list, p_dl, p_read:
        _dfs, manifest = gcs_reader.read_inputs(
            ["PV"], "bkt", prefix, "proj", client=object()
        )
    assert manifest["forecast_parameters"]["found"] is True
    assert manifest["forecast_parameters"]["read_ok"] is False
    assert "corrupt workbook" in manifest["forecast_parameters"]["error"]
    buckets = gcs_reader.classify_manifest(manifest)
    assert "forecast_parameters" in buckets["unreadable"]


# ─── read_inputs_operator.read_residual_forecast_inputs ───────────────────────
def _ctx():
    ti = MagicMock()
    return {"ti": ti}, ti


def test_operator_success_warns_on_sourcing_gap():
    ctx, ti = _ctx()
    manifest = {
        "forecast_parameters": {
            "filename_glob": "Forecast Parameters.xlsx",
            "sheets": {"Sheet1": {"rows": 1, "cols": 7}},
        },
    }
    buckets = {
        "ok": ["forecast_parameters"],
        "missing_expected": [],
        "missing_sourcing": ["gdms_options_maturity"],
        "unreadable": [],
    }
    with patch.object(op, "get_current_context", return_value=ctx), \
         patch.object(op, "_resolve_gcs_config", return_value=("bkt", "proj")), \
         patch.object(op.gcs_reader, "read_inputs", return_value=({}, manifest)), \
         patch.object(op.gcs_reader, "classify_manifest", return_value=buckets):
        result = op.read_residual_forecast_inputs(
            vehicle_types=["PV"], run_date_prefix="2026-07-01"
        )
    ti.xcom_push.assert_any_call(key="input_manifest", value=manifest)
    ti.xcom_push.assert_any_call(key="input_summary", value=buckets)
    assert result["summary"] == buckets


def test_operator_raises_on_missing_expected():
    ctx, ti = _ctx()
    manifest = {"lps_header": {"filename_glob": "LPS Header.xlsx", "sheets": {}}}
    buckets = {
        "ok": [],
        "missing_expected": ["lps_header"],
        "missing_sourcing": [],
        "unreadable": [],
    }
    with patch.object(op, "get_current_context", return_value=ctx), \
         patch.object(op, "_resolve_gcs_config", return_value=("bkt", "proj")), \
         patch.object(op.gcs_reader, "read_inputs", return_value=({}, manifest)), \
         patch.object(op.gcs_reader, "classify_manifest", return_value=buckets):
        with pytest.raises(MissingInputFileException):
            op.read_residual_forecast_inputs(vehicle_types=["PV"])


def test_operator_raises_on_unreadable():
    ctx, ti = _ctx()
    manifest = {"tcm_pv": {"filename_glob": "x", "error": "boom", "sheets": {}}}
    buckets = {
        "ok": [],
        "missing_expected": [],
        "missing_sourcing": [],
        "unreadable": ["tcm_pv"],
    }
    with patch.object(op, "get_current_context", return_value=ctx), \
         patch.object(op, "_resolve_gcs_config", return_value=("bkt", "proj")), \
         patch.object(op.gcs_reader, "read_inputs", return_value=({}, manifest)), \
         patch.object(op.gcs_reader, "classify_manifest", return_value=buckets):
        with pytest.raises(InputFileReadException):
            op.read_residual_forecast_inputs(vehicle_types=["PV"])
