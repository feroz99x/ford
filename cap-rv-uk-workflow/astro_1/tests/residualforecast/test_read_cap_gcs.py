"""GCS CAP read tests."""

from unittest.mock import MagicMock

import pandas as pd
import pytest

from include.residualforecast.operators.data_prep_operators import (
    find_cap_gcs_blobs,
    read_cap_product_from_gcs,
)

pytest.importorskip("pandas")


def _fake_blob(name: str, content: bytes):
    blob = MagicMock()
    blob.name = name
    blob.download_as_bytes.return_value = content
    return blob


def test_find_cap_gcs_blobs_picks_data_and_schema():
    blobs = [
        _fake_blob("2026-09-01/1242/2026-09-01_1242_CPRRVU.Sep.csv", b"a"),
        _fake_blob("2026-09-01/1242/2026-09-01_1242_CPRRVU.Sep.schema.csv", b"b"),
    ]
    data, schema = find_cap_gcs_blobs(blobs, "1242")
    assert data.name.endswith("CPRRVU.Sep.csv")
    assert schema.name.endswith(".schema.csv")


def test_find_cap_gcs_blobs_accepts_ingestion_filename():
    blobs = [
        _fake_blob("2026-08-01/1202/LPRVAL.Aug.csv", b"a"),
        _fake_blob("2026-08-01/1202/LPRVAL.Aug.schema.csv", b"b"),
        _fake_blob("2026-08-01/1202/LPRVAL.Aug.metadata.csv", b"c"),
    ]
    data, schema = find_cap_gcs_blobs(blobs, "1202")
    assert data.name.endswith("LPRVAL.Aug.csv")
    assert schema.name.endswith("LPRVAL.Aug.schema.csv")


def test_read_cap_product_from_gcs_parses_csv():
    schema_csv = b"FieldName\nCapId\nClean\n"
    data_csv = b"103009,15000\n"
    client = MagicMock()
    client.list_blobs.return_value = [
        _fake_blob("2026-09-01/1324/2026-09-01_1324_CPRVAL.Sep.csv", data_csv),
        _fake_blob("2026-09-01/1324/2026-09-01_1324_CPRVAL.Sep.schema.csv", schema_csv),
    ]

    df = read_cap_product_from_gcs(
        "test-bucket",
        "2026-09-01",
        "1324",
        "test-project",
        client=client,
    )
    assert list(df.columns) == ["CapId", "Clean"]
    assert df.iloc[0]["CapId"] == "103009"
