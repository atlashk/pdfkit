from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import BinaryIO


class Storage(ABC):
    """Abstract object store.

    Keys are ``/``-separated logical paths (e.g. ``jobs/<id>/inputs/a.pdf``).
    Implementations must treat keys as opaque and reject path traversal.
    """

    @abstractmethod
    def put_stream(self, key: str, fileobj: BinaryIO) -> None:
        """Store the contents of a readable binary stream under ``key``."""

    @abstractmethod
    def put_bytes(self, key: str, data: bytes) -> None:
        """Store raw bytes under ``key``."""

    @abstractmethod
    def get_bytes(self, key: str) -> bytes:
        """Return the object stored under ``key``. Raises ``FileNotFoundError`` if missing."""

    @abstractmethod
    def download(self, key: str, dest: Path) -> Path:
        """Copy the object at ``key`` to a local file ``dest`` and return ``dest``."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Return whether an object exists at ``key``."""

    @abstractmethod
    def delete_prefix(self, prefix: str) -> None:
        """Delete every object whose key starts with ``prefix`` (best effort)."""
