"""Adaptador de almacenamiento bronze en Amazon S3."""
from __future__ import annotations

import datetime as dt
import tempfile
from typing import Any, Iterable, Optional

from .bronze_layout import bronze_object_key


class S3RawStore:
    """Implementa el puerto ``RawDataStore`` subiendo el archivo a un bucket S3."""

    def __init__(self, bucket: str, s3_client: Optional[Any] = None) -> None:
        self._bucket = bucket
        self._s3_client = s3_client or self._default_client()

    def save(self, year: int, ingest_date: dt.date, chunks: Iterable[bytes]) -> str:
        key = bronze_object_key(year, ingest_date)
        with tempfile.TemporaryFile() as buffer:
            for chunk in chunks:
                buffer.write(chunk)
            buffer.seek(0)
            # upload_fileobj usa multipart automáticamente para archivos grandes.
            self._s3_client.upload_fileobj(buffer, self._bucket, key)
        return f"s3://{self._bucket}/{key}"

    @staticmethod
    def _default_client() -> Any:
        import boto3  # import diferido: el modo local no necesita AWS

        return boto3.client("s3")
