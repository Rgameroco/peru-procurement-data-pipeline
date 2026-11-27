"""Caso de uso: transformar la capa bronze en tablas silver, por lotes."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from itertools import islice
from typing import Dict, Iterable, Iterator, List, Optional

from ..domain import ContractingProcess
from .ports import ProcessReader, SilverTableWriter

DEFAULT_BATCH_SIZE = 20_000


@dataclass(frozen=True)
class TransformReport:
    """Resumen de una ejecución, útil para logs y monitoreo."""

    processes: int
    skipped_records: int
    rows_per_table: Dict[str, int] = field(default_factory=dict)


class BuildSilverTables:
    def __init__(
        self,
        reader: ProcessReader,
        writer: SilverTableWriter,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        if batch_size <= 0:
            raise ValueError("batch_size debe ser mayor que cero.")
        self._reader = reader
        self._writer = writer
        self._batch_size = batch_size

    def execute(self, location: str, limit: Optional[int] = None) -> TransformReport:
        """Lee procesos desde ``location`` y los escribe en silver por lotes.

        Procesar por lotes mantiene acotado el uso de memoria aunque el archivo
        tenga cientos de miles de procesos.
        """
        processes = islice(self._reader.read(location), limit)
        rows_per_table: Counter = Counter()
        total_processes = 0

        for batch_number, batch in enumerate(self._in_batches(processes)):
            rows_per_table.update(self._writer.write(batch, batch_number))
            total_processes += len(batch)

        return TransformReport(
            processes=total_processes,
            skipped_records=self._reader.skipped_records,
            rows_per_table=dict(rows_per_table),
        )

    def _in_batches(self, processes: Iterable[ContractingProcess]) -> Iterator[List[ContractingProcess]]:
        iterator = iter(processes)
        while True:
            batch = list(islice(iterator, self._batch_size))
            if not batch:
                return
            yield batch
