"""Push small XCom payloads for the terminal notification email."""

from __future__ import annotations

RF_STAGE_ERROR = "RF1000"
RF_FORECAST_ERROR = "RF1001"


def push_success(ti, *, forecast_month=None, cap_date=None, write_summary=None):
    ti.xcom_push(key="run_status", value="SUCCESS")
    if forecast_month is not None:
        ti.xcom_push(key="forecast_month", value=forecast_month)
    if cap_date is not None:
        ti.xcom_push(key="cap_date", value=cap_date)
    if write_summary is not None:
        ti.xcom_push(key="write_summary", value=write_summary)


def push_failure(ti, *, task_id: str, error_code: str, exc: BaseException):
    ti.xcom_push(key="run_status", value="FAILED")
    ti.xcom_push(
        key="error",
        value={
            "task_id": task_id,
            "error_code": error_code,
            "error_message": str(exc),
        },
    )
