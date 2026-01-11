from __future__ import annotations

from typing import TYPE_CHECKING

from core import load_env_file
from web_helpers import safe_filename as safe_filename
from web_routes import create_ui_blueprint
from web_security import init_security_headers

if TYPE_CHECKING:
    from flask import Flask, Response


def create_app(max_mb: int) -> "Flask":
    """Create the Flask Web UI application."""
    try:
        from flask import Flask, Response, render_template
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            "Flask is required for the web UI. Install it with: python -m pip install flask"
        ) from e

    load_env_file()

    app = Flask(__name__)
    if max_mb > 0:
        app.config["MAX_CONTENT_LENGTH"] = max_mb * 1024 * 1024

    def error_page(message: str) -> Response:
        return Response(render_template("error.html", title="Error", message=message), 400)

    init_security_headers(app)
    app.register_blueprint(create_ui_blueprint(error_page))

    return app


def run_web(host: str, port: int, debug: bool, max_mb: int) -> None:
    """Run the Web UI server."""
    load_env_file()
    app = create_app(max_mb=max_mb)
    app.run(host=host, port=port, debug=debug)
