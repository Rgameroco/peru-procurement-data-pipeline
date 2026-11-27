import datetime as dt

import pytest

from ocds_pipeline.adapters.storage.local_raw_store import LocalRawStore

INGEST_DATE = dt.date(2026, 11, 27)


def test_saves_bytes_under_the_bronze_layout(tmp_path):
    location = LocalRawStore(tmp_path).save(2025, INGEST_DATE, [b"abc", b"def"])

    expected = tmp_path / "bronze/ocds/year=2025/ingest_date=2026-11-27/2025.jsonl.gz"
    assert location == str(expected)
    assert expected.read_bytes() == b"abcdef"


def test_interrupted_download_leaves_no_final_file(tmp_path):
    def broken_download():
        yield b"parcial"
        raise ConnectionError("se cortó la red")

    with pytest.raises(ConnectionError):
        LocalRawStore(tmp_path).save(2025, INGEST_DATE, broken_download())

    assert not [path for path in tmp_path.rglob("*") if path.is_file()]
