"""Raíz de composición: el único lugar que conecta adaptadores con casos de uso."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from .adapters.ocds.jsonl_process_reader import JsonlGzipProcessReader
from .adapters.silver.parquet_silver_writer import ParquetSilverWriter
from .adapters.source.ocds_registry_source import OcdsRegistrySource
from .adapters.storage.local_raw_store import LocalRawStore
from .adapters.storage.s3_raw_store import S3RawStore
from .application import BuildSilverTables, IngestAnnualDataset
from .application.build_silver_tables import DEFAULT_BATCH_SIZE
from .application.ports import RawDataStore


def build_ingest_annual_dataset(data_dir: Path, bucket: Optional[str] = None) -> IngestAnnualDataset:
    """Ingesta hacia S3 si se indica un bucket; si no, hacia el disco local."""
    store: RawDataStore = S3RawStore(bucket) if bucket else LocalRawStore(data_dir)
    return IngestAnnualDataset(source=OcdsRegistrySource(), store=store)


def build_silver_tables(output_dir: Path, batch_size: int = DEFAULT_BATCH_SIZE) -> BuildSilverTables:
    return BuildSilverTables(
        reader=JsonlGzipProcessReader(),
        writer=ParquetSilverWriter(output_dir),
        batch_size=batch_size,
    )
