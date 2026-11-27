from typing import Dict, Iterator, List, Sequence

import pytest

from ocds_pipeline.application import BuildSilverTables
from ocds_pipeline.domain import ContractingProcess


class FakeReader:
    def __init__(self, processes: List[ContractingProcess], skipped: int = 0) -> None:
        self._processes = processes
        self._skipped = skipped

    @property
    def skipped_records(self) -> int:
        return self._skipped

    def read(self, location: str) -> Iterator[ContractingProcess]:
        return iter(self._processes)


class RecordingWriter:
    def __init__(self) -> None:
        self.batches: List[List[str]] = []

    def write(self, processes: Sequence[ContractingProcess], batch_number: int) -> Dict[str, int]:
        assert batch_number == len(self.batches), "los lotes deben numerarse en orden"
        self.batches.append([p.ocid for p in processes])
        return {"tenders": len(processes)}


@pytest.fixture
def five_processes(make_process) -> List[ContractingProcess]:
    return [make_process(ocid=f"ocid-{i}") for i in range(5)]


def test_writes_processes_in_batches_of_the_configured_size(five_processes):
    writer = RecordingWriter()

    BuildSilverTables(FakeReader(five_processes), writer, batch_size=2).execute("bronze.jsonl.gz")

    assert writer.batches == [["ocid-0", "ocid-1"], ["ocid-2", "ocid-3"], ["ocid-4"]]


def test_report_sums_rows_and_includes_skipped_records(five_processes):
    use_case = BuildSilverTables(FakeReader(five_processes, skipped=3), RecordingWriter(), batch_size=2)

    report = use_case.execute("bronze.jsonl.gz")

    assert report.processes == 5
    assert report.rows_per_table == {"tenders": 5}
    assert report.skipped_records == 3


def test_limit_stops_reading_early(five_processes):
    writer = RecordingWriter()

    report = BuildSilverTables(FakeReader(five_processes), writer, batch_size=10).execute("x", limit=3)

    assert report.processes == 3
    assert writer.batches == [["ocid-0", "ocid-1", "ocid-2"]]


def test_empty_input_writes_nothing():
    writer = RecordingWriter()

    report = BuildSilverTables(FakeReader([]), writer).execute("x")

    assert writer.batches == []
    assert report.processes == 0


@pytest.mark.parametrize("batch_size", [0, -1])
def test_rejects_non_positive_batch_size(batch_size):
    with pytest.raises(ValueError):
        BuildSilverTables(FakeReader([]), RecordingWriter(), batch_size=batch_size)
