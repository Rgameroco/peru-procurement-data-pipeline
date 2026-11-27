"""Adaptador de escritura: procesos de dominio → Parquet particionado por año."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Dict, List, Sequence

import pyarrow as pa
import pyarrow.parquet as pq

from ...domain import ContractingProcess
from .silver_tables import PARTITION_COLUMN, SILVER_SCHEMAS, SILVER_TABLES, Row, to_silver_rows

_ARROW_TYPES = {"string": pa.string(), "double": pa.float64(), "int": pa.int64()}
FIRST_BATCH = 0


class ParquetSilverWriter:
    """Implementa el puerto ``SilverTableWriter`` sobre el sistema de archivos local.

    Cada ejecución reemplaza la salida anterior: al recibir el primer lote se
    borran las tablas existentes, así una re-ejecución nunca mezcla datos viejos.
    """

    def __init__(self, output_dir: Path) -> None:
        self._output_dir = Path(output_dir)

    def write(self, processes: Sequence[ContractingProcess], batch_number: int) -> Dict[str, int]:
        if batch_number == FIRST_BATCH:
            self._remove_previous_output()
        rows_by_table = self._group_rows_by_table(processes)
        for table, rows in rows_by_table.items():
            if rows:
                self._write_table(table, rows, batch_number)
        return {table: len(rows) for table, rows in rows_by_table.items()}

    def _remove_previous_output(self) -> None:
        for table in SILVER_TABLES:
            shutil.rmtree(self._output_dir / table, ignore_errors=True)

    @staticmethod
    def _group_rows_by_table(processes: Sequence[ContractingProcess]) -> Dict[str, List[Row]]:
        grouped: Dict[str, List[Row]] = {table: [] for table in SILVER_TABLES}
        for process in processes:
            for table, rows in to_silver_rows(process).items():
                grouped[table].extend(rows)
        return grouped

    def _write_table(self, table: str, rows: List[Row], batch_number: int) -> None:
        pq.write_to_dataset(
            pa.Table.from_pylist(rows, schema=self._arrow_schema(table)),
            root_path=str(self._output_dir / table),
            partition_cols=[PARTITION_COLUMN],
            basename_template=f"batch-{batch_number:05d}-{{i}}.parquet",
        )

    @staticmethod
    def _arrow_schema(table: str) -> pa.Schema:
        return pa.schema([(column, _ARROW_TYPES[kind]) for column, kind in SILVER_SCHEMAS[table]])
