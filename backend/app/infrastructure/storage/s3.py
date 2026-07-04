from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

from app.infrastructure.storage.base import Storage


class S3Storage(Storage):
    """Stores objects in an S3-compatible bucket (AWS S3, MinIO, ...).

    ``boto3`` is imported lazily so the dependency is only required when the
    ``s3`` backend is actually selected.
    """

    def __init__(
        self,
        bucket: str,
        *,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        region: str = "us-east-1",
    ) -> None:
        try:
            import boto3
        except ImportError as e:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "boto3 is required for the S3 storage backend. "
                "Install it with: pip install boto3"
            ) from e

        self.bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        from botocore.exceptions import ClientError

        try:
            self._client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self.bucket)

    @staticmethod
    def _key(key: str) -> str:
        return key.strip().lstrip("/")

    def put_stream(self, key: str, fileobj: BinaryIO) -> None:
        self._client.upload_fileobj(fileobj, self.bucket, self._key(key))

    def put_bytes(self, key: str, data: bytes) -> None:
        self._client.put_object(Bucket=self.bucket, Key=self._key(key), Body=data)

    def get_bytes(self, key: str) -> bytes:
        from botocore.exceptions import ClientError

        try:
            resp = self._client.get_object(Bucket=self.bucket, Key=self._key(key))
        except ClientError as e:  # pragma: no cover - network dependent
            raise FileNotFoundError(key) from e
        return resp["Body"].read()

    def download(self, key: str, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        self._client.download_file(self.bucket, self._key(key), str(dest))
        return dest

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self._client.head_object(Bucket=self.bucket, Key=self._key(key))
            return True
        except ClientError:
            return False

    def delete_prefix(self, prefix: str) -> None:
        prefix = self._key(prefix)
        paginator = self._client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            objects = [{"Key": obj["Key"]} for obj in page.get("Contents", [])]
            if objects:
                self._client.delete_objects(
                    Bucket=self.bucket, Delete={"Objects": objects}
                )
