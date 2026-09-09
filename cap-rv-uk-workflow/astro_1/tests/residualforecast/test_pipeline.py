"""Tests for DAG entry point."""

from include.residualforecast.operators import run_vehicle_forecast
from include.residualforecast.operators.data_load_operators import run_vehicle_forecast as run_fn


def test_run_vehicle_forecast_is_callable():
    assert callable(run_vehicle_forecast)


def test_run_vehicle_forecast_forwards_cap_date(monkeypatch):
    captured = {}

    def fake_write(**kwargs):
        captured.update(kwargs)
        return {"write_summary": {"combined_rows": 0}}

    monkeypatch.setattr(
        "include.residualforecast.operators.data_load_operators.write_combined_report",
        fake_write,
    )
    run_fn("PV", forecast_month="2026-06", cap_date="2026-09-01", preview=False)
    assert captured["cap_date"] == "2026-09-01"
