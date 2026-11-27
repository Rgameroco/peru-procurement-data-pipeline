"""Puertos: contratos que la capa de aplicación necesita del mundo exterior.

Los adaptadores (HTTP, disco, S3, Parquet) implementan estas interfaces.
Así los casos de uso se prueban con dobles en memoria, sin red ni AWS.
"""
from __future__ import annotations

import datetime as dt
from typing import Dict, Iterable, Iterator, Protocol, Sequence

from ..domain import ContractingProcess


class DatasetSource(Protocol):
    """Origen del dataset OCDS anual."""

    def stream_year(self, year: int) -> Iterator[bytes]:
        """Entrega el archivo del año en bloques de bytes."""
        ...


class RawDataStore(Protocol):
    """Capa bronze: guarda el archivo original sin modificarlo."""

    def save(self, year: int, ingest_date: dt.date, chunks: Iterable[bytes]) -> str:
        """Guarda los bytes y devuelve la ubicación final (ruta o URI)."""
        ...


class ProcessReader(Protocol):
    """Lee procesos de contratación desde la capa bronze."""

    @property
    def skipped_records(self) -> int:
        """Registros descartados por estar corruptos o incompletos."""
        ...

    def read(self, location: str) -> Iterator[ContractingProcess]:
        ...


class SilverTableWriter(Protocol):
    """Capa silver: persiste procesos como tablas planas."""

    def write(self, processes: Sequence[ContractingProcess], batch_number: int) -> Dict[str, int]:
        """Escribe un lote y devuelve cuántas filas se escribieron por tabla."""
        ...
