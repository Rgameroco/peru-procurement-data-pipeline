"""Adaptador de almacenamiento bronze en el disco local."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Iterable

from .bronze_layout import bronze_object_key


class LocalRawStore:
    """Implementa el puerto ``RawDataStore`` escribiendo bajo una carpeta raíz."""

    def __init__(self, root_dir: Path) -> None:
        self._root_dir = Path(root_dir)

    def save(self, year: int, ingest_date: dt.date, chunks: Iterable[bytes]) -> str:
        destination = self._root_dir / bronze_object_key(year, ingest_date)
        destination.parent.mkdir(parents=True, exist_ok=True)
        self._write_atomically(destination, chunks)
        return str(destination)

    @staticmethod
    def _write_atomically(destination: Path, chunks: Iterable[bytes]) -> None:
        """Escribe en un archivo temporal y lo renombra al final.

        Si la descarga se corta, nunca queda un archivo bronze a medias.
        """
        partial = destination.with_name(destination.name + ".part")
        try:
            with open(partial, "wb") as file:
                for chunk in chunks:
                    file.write(chunk)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise
        partial.replace(destination)
