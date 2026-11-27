import pyarrow.dataset as ds

from ocds_pipeline.adapters.silver.parquet_silver_writer import ParquetSilverWriter


def _read_table(path):
    return ds.dataset(path, format="parquet", partitioning="hive").to_table()


def test_writes_each_table_partitioned_by_year(tmp_path, make_process):
    writer = ParquetSilverWriter(tmp_path)

    counts = writer.write([make_process(ocid="a", year=2024), make_process(ocid="b", year=2025)], batch_number=0)

    assert counts["tenders"] == 2
    assert (tmp_path / "tenders" / "year=2024").is_dir()
    assert (tmp_path / "tenders" / "year=2025").is_dir()
    assert sorted(_read_table(tmp_path / "tenders").column("ocid").to_pylist()) == ["a", "b"]


def test_successive_batches_do_not_overwrite_each_other(tmp_path, make_process):
    writer = ParquetSilverWriter(tmp_path)

    writer.write([make_process(ocid="a")], batch_number=0)
    writer.write([make_process(ocid="b")], batch_number=1)

    assert _read_table(tmp_path / "awards").num_rows == 2


def test_new_run_replaces_output_of_the_previous_run(tmp_path, make_process):
    first_run = ParquetSilverWriter(tmp_path)
    first_run.write([make_process(ocid="viejo-1")], batch_number=0)
    first_run.write([make_process(ocid="viejo-2")], batch_number=1)

    ParquetSilverWriter(tmp_path).write([make_process(ocid="nuevo")], batch_number=0)

    assert _read_table(tmp_path / "tenders").column("ocid").to_pylist() == ["nuevo"]


def test_skips_tables_without_rows(tmp_path, make_process):
    counts = ParquetSilverWriter(tmp_path).write([make_process(contracts=())], batch_number=0)

    assert counts["contracts"] == 0
    assert not (tmp_path / "contracts").exists()
