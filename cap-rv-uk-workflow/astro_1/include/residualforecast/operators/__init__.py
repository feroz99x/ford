"""Airflow task callables."""

from include.residualforecast.operators.data_load_operators import run_vehicle_forecast

__all__ = ["run_vehicle_forecast"]
