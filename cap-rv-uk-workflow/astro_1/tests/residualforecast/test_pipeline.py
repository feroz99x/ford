"""Tests for pipeline entry points."""

from include.residualforecast.pipeline import copy_inputs


def test_copy_inputs_skipped_on_error():
    result = copy_inputs(forecast_month="2026-06", preview=False)
    assert "summary" in result
