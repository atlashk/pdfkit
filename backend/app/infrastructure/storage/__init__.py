from __future__ import annotations

from functools import lru_cache

from app.core.config import settings
from app.infrastructure.storage.base import Storage


@lru_cache
def get_storage() -> Storage:
    """Return the configured storage backend (cached per process)."""
    backend = settings.storage_backend.strip().lower()

    if backend == "filesystem":
        from app.infrastructure.storage.filesystem import FilesystemStorage

        return FilesystemStorage(settings.storage_root)

    if backend == "s3":
        from app.infrastructure.storage.s3 import S3Storage

        return S3Storage(
            bucket=settings.s3_bucket,
            endpoint_url=settings.s3_endpoint_url,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            region=settings.s3_region,
        )

    raise ValueError(f"Unknown storage backend: {settings.storage_backend!r}")


__all__ = ["Storage", "get_storage"]
