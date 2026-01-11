from __future__ import annotations

from config import WebSettings
from core import load_env_file
from web import run_web

def main() -> int:
    """Entrypoint for starting the local Web UI."""
    load_env_file()
    settings = WebSettings.from_env()
    run_web(host=settings.host, port=settings.port, debug=settings.debug, max_mb=settings.max_mb)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
