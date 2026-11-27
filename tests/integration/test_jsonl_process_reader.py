from conftest import as_json
from ocds_pipeline.adapters.ocds.jsonl_process_reader import JsonlGzipProcessReader


def test_reads_valid_lines_and_counts_skipped_ones(ocds_release, write_jsonl_gz):
    second = dict(ocds_release, ocid="ocds-dgv273-seacev3-1000002")
    path = write_jsonl_gz([
        as_json(ocds_release),
        "esto no es json",
        "",
        as_json({"ocid": ""}),
        as_json(second),
    ])
    reader = JsonlGzipProcessReader()

    ocids = [process.ocid for process in reader.read(str(path))]

    assert ocids == ["ocds-dgv273-seacev3-1000001", "ocds-dgv273-seacev3-1000002"]
    assert reader.skipped_records == 2


def test_reads_compiled_releases_inside_record_packages(ocds_release, write_jsonl_gz):
    path = write_jsonl_gz([as_json({"records": [{"compiledRelease": ocds_release}]})])

    assert len(list(JsonlGzipProcessReader().read(str(path)))) == 1


def test_json_without_releases_is_counted_as_skipped(write_jsonl_gz):
    path = write_jsonl_gz(["123", '"texto"', as_json({"foo": 1}), as_json({"ocid": "x", "compiledRelease": None})])
    reader = JsonlGzipProcessReader()

    assert list(reader.read(str(path))) == []
    assert reader.skipped_records == 4


def test_skipped_count_restarts_on_each_read(ocds_release, write_jsonl_gz):
    path = write_jsonl_gz([as_json(ocds_release), "roto"])
    reader = JsonlGzipProcessReader()

    list(reader.read(str(path)))
    list(reader.read(str(path)))

    assert reader.skipped_records == 1
