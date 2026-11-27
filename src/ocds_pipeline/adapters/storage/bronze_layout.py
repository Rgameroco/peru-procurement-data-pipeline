"""Convención de nombres de la capa bronze, compartida por todos los almacenamientos."""
from __future__ import annotations

import datetime as dt


def bronze_object_key(year: int, ingest_date: dt.date) -> str:
    """Ruta particionada estilo Hive: permite reprocesar cualquier día de ingesta."""
    return f"bronze/ocds/year={year}/ingest_date={ingest_date.isoformat()}/{year}.jsonl.gz"
