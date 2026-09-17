"""Tests for GCS path layout and env config defaults."""

from datetime import datetime

import include.residualforecast.gcp_config as cfg
from include.residualforecast.gcp_config import (
    build_paths,
    cap_date_for_run,
    forecast_month_for_run,
    email_recipients,
    min_forecast_populated_pct,
    resolve_env_config,
)


def test_static_prefix():
    assert cfg.static_prefix() == "residual-forecast/config"


def test_inputs_prefix():
    assert cfg.inputs_prefix("2026-07", "alfa") == (
        "residual-forecast/inputs/2026-07/alfa"
    )


def test_outputs_prefix():
    assert cfg.outputs_prefix("2026-07", "lps") == (
        "residual-forecast/outputs/2026-07/lps"
    )


def test_combined_outputs_prefix():
    assert cfg.combined_outputs_prefix("2026-07") == (
        "residual-forecast/outputs/2026-07/combined"
    )


def test_output_filenames():
    assert cfg.segment_report_filename(cfg.PV) == "Analysed Accounts.xlsx"
    assert cfg.segment_report_filename(cfg.CV) == "CV Analysed Accounts.xlsx"
    assert cfg.combined_report_filename(cfg.PV) == "PV Analysed Accounts ALL.xlsx"
    assert cfg.combined_report_filename(cfg.CV) == "CV Analysed Accounts ALL.xlsx"


def test_build_paths_uses_dev_defaults():
    paths = build_paths("2026-07", "alfa", env=resolve_env_config())
    assert paths["input_bucket"] == "prj-ml-cap-rv-uk-d-tg-rv-fr-inv-input"
    assert paths["output_bucket"] == "prj-ml-cap-rv-uk-d-tg-rv-fr-inv-output"
    assert paths["working_bucket"] == paths["output_bucket"]
    assert paths["cap_bucket"] == "prj-ml-cap-rv-uk-dev-artifacts"
    assert paths["alfa_extract_bucket"] == "1360-alfa-sales"
    assert paths["tcm_bucket"] == "1213-tcm-info-pv-cv"
    assert paths["gcp_project"] == "ml-cap-rv-uk-i-d-400"
    assert paths["static_prefix"] == "residual-forecast/config"
    assert paths["input_prefix"] == "residual-forecast/inputs/2026-07/alfa"
    assert paths["output_prefix"] == "residual-forecast/outputs/2026-07/alfa"
    assert paths["combined_output_prefix"] == (
        "residual-forecast/outputs/2026-07/combined"
    )


def test_alfa_monthly_specs_exclude_lps_extract():
    specs = cfg.files_for_run(cfg.ALFA, cfg.PV)
    assert "extract" in specs
    assert specs["extract"]["glob"].startswith("Alfa")
    assert "lps_header" in specs
    assert "forecast_parameters" in specs


def test_lps_monthly_specs():
    specs = cfg.files_for_run(cfg.LPS, cfg.CV)
    assert specs["extract"]["glob"] == "LPS Extract*.xlsx"
    assert specs["tcm_cv"].get("reject_substr") == "ALFA"


def test_tcm_globs_include_month_label():
    specs = cfg.files_for_run(cfg.LPS, cfg.PV, forecast_month="2026-06")
    assert "June 26" in specs["tcm_pv"]["glob"]
    assert "ALFA" in specs["tcm_pv"]["reject_substr"]


def test_forecast_month_for_run_uses_closed_month_by_default():
    end = datetime(2026, 9, 1)
    assert forecast_month_for_run(end) == "2026-08"


def test_forecast_month_for_run_conf_override():
    end = datetime(2026, 9, 1)
    assert forecast_month_for_run(end, {"forecast_month": "2026-06"}) == "2026-06"
    assert forecast_month_for_run(end, {"month": "2026-05"}) == "2026-05"


def test_cap_date_for_run_conf_override():
    assert cap_date_for_run("2026-06") == "2026-06-01"
    assert cap_date_for_run("2026-06", {"cap_date": "2026-06-15"}) == "2026-06-15"


def test_min_forecast_populated_pct_default():
    assert min_forecast_populated_pct() == 100.0


def test_email_recipients_from_env(monkeypatch):
    monkeypatch.setattr(
        cfg,
        "resolve_env_config",
        lambda: {"email_to": ["dev.user@ford.com"]},
    )
    assert email_recipients() == ["dev.user@ford.com"]


def test_min_forecast_populated_pct_from_env(monkeypatch):
    monkeypatch.setattr(
        cfg,
        "resolve_env_config",
        lambda: {"min_forecast_populated_pct": 99.0},
    )
    assert min_forecast_populated_pct() == 99.0
