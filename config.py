from __future__ import annotations

import os
from dataclasses import dataclass
from typing import ClassVar


def env_bool(name: str, default: bool) -> bool:
    """Parse a boolean from an environment variable."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    v = raw.strip().lower()
    if v in {"1", "true", "yes", "y", "on"}:
        return True
    if v in {"0", "false", "no", "n", "off"}:
        return False
    return default


def env_int(name: str, default: int) -> int:
    """Parse an int from an environment variable."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


@dataclass(frozen=True, slots=True)
class WebSettings:
    DEFAULT_HOST: ClassVar[str] = "127.0.0.1"
    DEFAULT_PORT: ClassVar[int] = 8080
    DEFAULT_DEBUG: ClassVar[bool] = False
    DEFAULT_MAX_MB: ClassVar[int] = 100

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    debug: bool = DEFAULT_DEBUG
    max_mb: int = DEFAULT_MAX_MB

    @classmethod
    def from_env(cls) -> "WebSettings":
        host = (os.environ.get("PDFKIT_HOST") or cls.DEFAULT_HOST).strip()
        port = env_int("PDFKIT_PORT", cls.DEFAULT_PORT)
        debug = env_bool("PDFKIT_DEBUG", cls.DEFAULT_DEBUG)
        max_mb = env_int("PDFKIT_MAX_MB", cls.DEFAULT_MAX_MB)
        return cls(host=host, port=port, debug=debug, max_mb=max_mb)
