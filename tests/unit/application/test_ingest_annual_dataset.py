import datetime as dt
from typing import Iterable, Iterator, List

import pytest

from ocds_pipeline.application import FIRST_AVAILABLE_YEAR, IngestAnnualDataset, InvalidYearError

TODAY = dt.date(2026, 11, 27)


class FakeSource:
    def __init__(self, chunks: List[bytes]) -> None:
        self.chunks = chunks
        self.requested_years: List[int] = []

    def stream_year(self, year: int) -> Iterator[bytes]:
        self.requested_years.append(year)
        return iter(self.chunks)


class InMemoryStore:
    def __init__(self) -> None:
        self.saved: dict = {}

    def save(self, year: int, ingest_date: dt.date, chunks: Iterable[bytes]) -> str:
        location = f"memory://{year}/{ingest_date.isoformat()}"
        self.saved[location] = b"".join(chunks)
        return location


def test_stores_the_downloaded_bytes_unchanged():
    source, store = FakeSource([b"linea1\n", b"linea2\n"]), InMemoryStore()

    location = IngestAnnualDataset(source, store).execute(2025, TODAY)

    assert location == "memory://2025/2026-11-27"
    assert store.saved[location] == b"linea1\nlinea2\n"
    assert source.requested_years == [2025]


@pytest.mark.parametrize("year", [FIRST_AVAILABLE_YEAR, TODAY.year])
def test_accepts_years_within_the_published_range(year):
    IngestAnnualDataset(FakeSource([]), InMemoryStore()).execute(year, TODAY)


@pytest.mark.parametrize("year", [FIRST_AVAILABLE_YEAR - 1, TODAY.year + 1])
def test_rejects_years_outside_the_published_range_without_downloading(year):
    source = FakeSource([b"x"])

    with pytest.raises(InvalidYearError):
        IngestAnnualDataset(source, InMemoryStore()).execute(year, TODAY)

    assert source.requested_years == []
