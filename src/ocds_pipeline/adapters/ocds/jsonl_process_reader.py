"""Adaptador de lectura: archivo JSONL comprimido con gzip → procesos de dominio."""
from __future__ import annotations

import gzip
import json
import logging
from typing import Any, Iterator, Optional

from ...domain import ContractingProcess
from .release_translator import InvalidReleaseError, extract_releases, translate_release

log = logging.getLogger(__name__)


class JsonlGzipProcessReader:
    """Implementa el puerto ``ProcessReader`` para archivos ``.jsonl.gz`` locales."""

    def __init__(self) -> None:
        self._skipped_records = 0

    @property
    def skipped_records(self) -> int:
        """Registros descartados en la lectura más reciente."""
        return self._skipped_records

    def read(self, location: str) -> Iterator[ContractingProcess]:
        self._skipped_records = 0
        for line in self._non_empty_lines(location):
            document = self._parse_json(line)
            if document is not None:
                yield from self._translate_document(document)

    @staticmethod
    def _non_empty_lines(location: str) -> Iterator[str]:
        with gzip.open(location, "rt", encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if line:
                    yield line

    def _parse_json(self, line: str) -> Optional[Any]:
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            self._skip("línea con JSON inválido")
            return None

    def _translate_document(self, document: Any) -> Iterator[ContractingProcess]:
        found_release = False
        for release in extract_releases(document):
            found_release = True
            try:
                yield translate_release(release)
            except InvalidReleaseError as error:
                self._skip(str(error))
        if not found_release:
            self._skip("la línea no contiene releases OCDS")

    def _skip(self, reason: str) -> None:
        self._skipped_records += 1
        log.debug("Registro descartado: %s", reason)
