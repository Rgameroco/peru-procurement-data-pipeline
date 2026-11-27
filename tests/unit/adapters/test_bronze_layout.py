import datetime as dt

from ocds_pipeline.adapters.storage.bronze_layout import bronze_object_key


def test_key_is_partitioned_by_year_and_ingest_date():
    key = bronze_object_key(2025, dt.date(2026, 11, 27))

    assert key == "bronze/ocds/year=2025/ingest_date=2026-11-27/2025.jsonl.gz"
