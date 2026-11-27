"""Adaptador de origen: descarga el dataset anual desde el OCP Data Registry.

Publicación 135: OECE (antes OSCE), Perú. Licencia CC BY 4.0.
"""
from __future__ import annotations

from typing import Iterator, Optional

import requests

DOWNLOAD_URL = "https://data.open-contracting.org/en/publication/135/download?name={year}.jsonl.gz"
CHUNK_SIZE_BYTES = 1024 * 1024
TIMEOUT_SECONDS = 60
USER_AGENT = "ocds-pipeline/0.2"


class OcdsRegistrySource:
    """Implementa el puerto ``DatasetSource`` descargando por HTTP en streaming."""

    def __init__(self, session: Optional[requests.Session] = None) -> None:
        self._session = session or requests.Session()

    def stream_year(self, year: int) -> Iterator[bytes]:
        url = DOWNLOAD_URL.format(year=year)
        with self._session.get(
            url, stream=True, timeout=TIMEOUT_SECONDS, headers={"User-Agent": USER_AGENT}
        ) as response:
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=CHUNK_SIZE_BYTES):
                if chunk:
                    yield chunk
