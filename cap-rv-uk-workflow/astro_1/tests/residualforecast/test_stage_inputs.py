"""Step-0 staging tests — input bucket root / upstream → output bucket."""

from unittest.mock import MagicMock

import pytest

import include.residualforecast.gcp_config as cfg
from datetime import datetime, timezone

from include.residualforecast.operators.data_prep_operators import (
    StageCopy,
    _dest_tcm_name,
    _list_root_blob_names,
    _match_blob_name,
    _match_latest_root_blob,
    csv_bytes_to_xlsx_bytes,
    month_label,
    stage_monthly_inputs,
    stage_segment_extract_from_input_root,
    verify_lps_extract_present,
    verify_monthly_inputs_present,
)

pytest.importorskip("pandas")


def test_month_label():
    assert month_label("2026-06") == "June 26"
    assert month_label("2026-09") == "September 26"


def test_dest_tcm_names():
    label = "June 26"
    assert "Car_ALFA" in _dest_tcm_name(cfg.ALFA, "pv", label)
    assert "CV_ALFA" in _dest_tcm_name(cfg.ALFA, "cv", label)
    assert "Car " in _dest_tcm_name(cfg.LPS, "pv", label)
    assert "CV " in _dest_tcm_name(cfg.LPS, "cv", label)
    assert "ALFA" not in _dest_tcm_name(cfg.LPS, "pv", label)


def test_match_blob_rejects_alfa_for_lps_car():
    names = [
        "1213_TCM_Information_for_Residual_Risk_Forecasting_Car_ALFA.xlsx",
        "1213_TCM_Information_for_Residual_Risk_Forecasting_Car.xlsx",
    ]
    match = _match_blob_name(names, "*Car*", reject_substr="ALFA")
    assert match.endswith("_Car.xlsx")


def test_csv_bytes_to_xlsx_bytes():
    content = b"PROPOSAL,CAPID\n123,456\n"
    xlsx = csv_bytes_to_xlsx_bytes(content)
    assert xlsx[:2] == b"PK"


def test_verify_lps_extract_present():
    client = MagicMock()
    blob = MagicMock()
    blob.name = (
        "residual-forecast/inputs/2026-09/lps/LPS Extract September 26.xlsx"
    )
    client.list_blobs.return_value = [blob]
    env = {"input_bucket": "input-bkt", "output_bucket": "output-bkt"}
    result = verify_lps_extract_present(client, env, "2026-09")
    assert result.action == "verified"
    assert "LPS Extract" in result.dest_uri


def test_verify_monthly_inputs_present(monkeypatch):
    client = MagicMock()
    verified = [
        StageCopy(None, "gs://output-bkt/residual-forecast/config/Forecast Parameters.xlsx", "verified"),
    ]
    monkeypatch.setattr(
        "include.residualforecast.operators.data_prep_operators._verify_specs_in_prefix",
        lambda *args, **kwargs: verified,
    )
    env = {"input_bucket": "input-bkt", "output_bucket": "output-bkt"}
    result = verify_monthly_inputs_present(client, env, "2026-09")
    assert len(result) == len(cfg.SEGMENTS) + 1


def test_list_root_blob_names_excludes_nested_paths():
    client = MagicMock()

    def _blob(path):
        blob = MagicMock()
        blob.name = path
        return blob

    client.list_blobs.return_value = [
        _blob("LPS Extract June 26.xlsx"),
        _blob("residual-forecast/config/LPS Header.xlsx"),
        _blob("nested/file.xlsx"),
    ]
    assert _list_root_blob_names(client, "input-bkt") == ["LPS Extract June 26.xlsx"]


def test_match_latest_root_blob_picks_newest():
    client = MagicMock()

    def _list_blob(path):
        blob = MagicMock()
        blob.name = path
        return blob

    client.list_blobs.return_value = [
        _list_blob("LPS Extract June 26.xlsx"),
        _list_blob("LPS Extract July 26.xlsx"),
    ]

    def _blob(name):
        blob = MagicMock()
        if "June" in name:
            blob.updated = datetime(2026, 6, 1, tzinfo=timezone.utc)
        else:
            blob.updated = datetime(2026, 7, 1, tzinfo=timezone.utc)
        blob.reload = MagicMock()
        return blob

    client.bucket.return_value.blob.side_effect = _blob
    match = _match_latest_root_blob(client, "input-bkt", ["LPS Extract*.xlsx"])
    assert match == "LPS Extract July 26.xlsx"


def test_stage_segment_extract_from_input_root_copies_lps(monkeypatch):
    client = MagicMock()
    source_blob = MagicMock()
    source_blob.download_as_bytes.return_value = b"unused"
    dest_blob = MagicMock()

    def _blob(name):
        if name.startswith("residual-forecast/"):
            return dest_blob
        return source_blob

    client.bucket.return_value.blob.side_effect = _blob
    monkeypatch.setattr(
        "include.residualforecast.operators.data_prep_operators._match_latest_root_blob",
        lambda *args, **kwargs: "LPS Extract September 26.xlsx",
    )
    copy_calls = []
    monkeypatch.setattr(
        "include.residualforecast.operators.data_prep_operators._copy_blob",
        lambda *args: copy_calls.append(args),
    )

    env = {"input_bucket": "input-bkt", "output_bucket": "output-bkt"}
    result = stage_segment_extract_from_input_root(
        client, env, "2026-09", "September 26", cfg.LPS
    )
    assert result.action == "copied"
    assert result.source_uri == "gs://input-bkt/LPS Extract September 26.xlsx"
    assert result.dest_uri == (
        "gs://output-bkt/residual-forecast/inputs/2026-09/lps/"
        "LPS Extract September 26.xlsx"
    )
    assert copy_calls[0][1] == "input-bkt"
    assert copy_calls[0][2] == "LPS Extract September 26.xlsx"
    assert copy_calls[0][3] == "output-bkt"


def test_stage_monthly_inputs_skip_verifies_only(monkeypatch):
    verified = [
        StageCopy(None, "gs://output-bkt/residual-forecast/inputs/2026-09/lps/LPS Extract September 26.xlsx", "verified"),
    ]
    monkeypatch.setattr(
        "include.residualforecast.operators.data_prep_operators._storage_client",
        lambda project: MagicMock(),
    )
    monkeypatch.setattr(
        "include.residualforecast.operators.data_prep_operators.verify_monthly_inputs_present",
        lambda client, env, month: verified,
    )
    result = stage_monthly_inputs(
        forecast_month="2026-09",
        skip_staging=True,
        preview=False,
    )
    assert result["summary"]["skipped_copy"] is True
    assert result["summary"]["verified_only"] is True
    assert result["summary"]["files"][0]["action"] == "verified"
