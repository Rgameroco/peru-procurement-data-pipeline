import datetime as dt

from ocds_pipeline.adapters.storage.s3_raw_store import S3RawStore


class FakeS3Client:
    def __init__(self) -> None:
        self.uploads = {}

    def upload_fileobj(self, fileobj, bucket, key):
        self.uploads[(bucket, key)] = fileobj.read()


def test_uploads_bytes_to_the_bronze_key_and_returns_uri():
    client = FakeS3Client()

    uri = S3RawStore("mi-lake", s3_client=client).save(2025, dt.date(2026, 11, 27), [b"ab", b"cd"])

    key = "bronze/ocds/year=2025/ingest_date=2026-11-27/2025.jsonl.gz"
    assert uri == f"s3://mi-lake/{key}"
    assert client.uploads[("mi-lake", key)] == b"abcd"
