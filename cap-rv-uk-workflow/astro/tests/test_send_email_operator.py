"""Unit tests for plugins.send_email_operator.

These target the pure "builder" helpers that assemble the notification emails.
They perform no I/O and need no Airflow context, so they run anywhere the
conftest stubs are in place. The orchestration entrypoint (send_completion_email)
is intentionally not tested here — it only wires these builders to XComs.
"""
from plugins import send_email_operator as se


# ─── _format_product ──────────────────────────────────────────────────────────

def test_format_product_known_id_shows_name_and_code():
    # 1324 is Black Book / CPRVAL in the product maps.
    assert se._format_product("1324") == "Black Book (1324 / CPRVAL)"


def test_format_product_unknown_id_falls_back_to_raw_id():
    assert se._format_product("9999") == "9999"


def test_format_product_empty_returns_em_dash():
    assert se._format_product(None) == "\u2014"


# ─── _stage_label ─────────────────────────────────────────────────────────────

def test_stage_label_maps_known_task():
    assert se._stage_label("cap_to_gcs") == "Data retrieval / GCS upload"


def test_stage_label_unknown_task_returns_task_id():
    assert se._stage_label("mystery_task") == "mystery_task"


# ─── _build_size_table (colour thresholds) ────────────────────────────────────

# limit = 25,600 KB * 1024 = 26,214,400 bytes. 80% ~= 20.97 MB, 90% ~= 23.59 MB.
_RED = "#f8d7da"
_YELLOW = "#fff3cd"


def test_build_size_table_flags_red_when_at_or_above_90pct():
    html = se._build_size_table([{"product_id": "1324", "bytes": 25_000_000}])  # ~95%
    assert _RED in html


def test_build_size_table_flags_yellow_between_80_and_90pct():
    html = se._build_size_table([{"product_id": "1324", "bytes": 22_000_000}])  # ~84%
    assert _YELLOW in html
    assert _RED not in html


def test_build_size_table_no_highlight_when_well_under_limit():
    html = se._build_size_table([{"product_id": "1198", "bytes": 1_000_000}])  # ~4%
    assert _RED not in html
    assert _YELLOW not in html


def test_build_size_table_sorts_largest_first():
    html = se._build_size_table([
        {"product_id": "1198", "bytes": 1_000_000},
        {"product_id": "1324", "bytes": 25_000_000},
    ])
    # The bigger product should appear earlier in the rendered table.
    assert html.index("Black Book") < html.index("Car Codes")


# ─── email builders ───────────────────────────────────────────────────────────

def test_build_success_email_lists_all_products():
    subject, body = se._build_success_email("dag", "run-1", "2026-06-01", [], "1m 0s")
    assert "SUCCESS" in subject
    assert "2026-06-01" in subject
    # Every product's staging table should be listed.
    assert "car_black_book_CPRVAL" in body
    assert "lcv_used_monitor_LPRRVU" in body


def test_build_failure_email_with_structured_failures_renders_rows():
    failures = [
        {"task_id": "cap_to_gcs", "product_id": "1324", "error_code": "7000", "error_message": "upload failed"},
    ]
    subject, body = se._build_failure_email("dag", "run-1", "2026-06-01", ["cap_to_gcs"], failures, "2m 3s")
    assert "FAILED" in subject
    assert "Data retrieval / GCS upload" in body  # friendly stage label
    assert "Black Book (1324 / CPRVAL)" in body
    assert "7000" in body
    assert "upload failed" in body


def test_build_failure_email_without_failures_shows_fallback_text():
    subject, body = se._build_failure_email("dag", "run-1", None, ["cleanup_gcs_on_failure"], [], "0m 5s")
    assert "FAILED" in subject
    assert "No structured error details" in body
    assert "cleanup_gcs_on_failure" in body


def test_build_no_new_data_email_uses_warning_message():
    subject, body = se._build_no_new_data_email("dag", "run-1", "2026-06-01", [], "0m 2s")
    assert "NO NEW DATA" in subject
    assert "No New Data" in body
    assert "Manual intervention required" in body
