"""Caso de uso: ingerir el dataset OCDS de un año en la capa bronze."""
from __future__ import annotations

import datetime as dt

from .ports import DatasetSource, RawDataStore

FIRST_AVAILABLE_YEAR = 2003


class InvalidYearError(ValueError):
    """El año pedido está fuera del rango que publica la fuente."""


class IngestAnnualDataset:
    def __init__(self, source: DatasetSource, store: RawDataStore) -> None:
        self._source = source
        self._store = store

    def execute(self, year: int, ingest_date: dt.date) -> str:
        """Descarga el año y lo guarda sin cambios. Devuelve dónde quedó guardado."""
        self._ensure_year_is_available(year, ingest_date)
        chunks = self._source.stream_year(year)
        return self._store.save(year, ingest_date, chunks)

    @staticmethod
    def _ensure_year_is_available(year: int, ingest_date: dt.date) -> None:
        if not FIRST_AVAILABLE_YEAR <= year <= ingest_date.year:
            raise InvalidYearError(
                f"El año {year} no está disponible: la fuente publica desde "
                f"{FIRST_AVAILABLE_YEAR} hasta {ingest_date.year}."
            )
