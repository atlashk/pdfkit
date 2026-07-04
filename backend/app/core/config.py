from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables (prefix ``PDFKIT_``)."""

    model_config = SettingsConfigDict(
        env_prefix="PDFKIT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- API ---
    api_title: str = "PDF Kit API"
    max_upload_mb: int = 100
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # --- Jobs (in-process runner) ---
    job_workers: int = 2
    jobs_eager: bool = False  # run jobs inline in the API process (used by tests)
    result_ttl_seconds: int = 3600

    # --- Storage abstraction ---
    # "filesystem" (default) or "s3"
    storage_backend: str = "filesystem"
    storage_root: str = "/data/storage"

    # S3 / MinIO (only used when storage_backend == "s3")
    s3_endpoint_url: str | None = None
    s3_bucket: str = "pdfkit"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"

    # --- External tools (passed through to core.py) ---
    libreoffice_path: str | None = None
    ghostscript_path: str | None = None

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
