from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from web import create_app


@pytest.fixture()
def client():
    app = create_app(max_mb=100)
    app.config.update(TESTING=True)
    return app.test_client()


def _pdf_bytes() -> bytes:
    import pikepdf

    pdf = pikepdf.Pdf.new()
    buf = BytesIO()
    pdf.save(buf)
    return buf.getvalue()


@pytest.mark.parametrize(
    "path,needle",
    [
        ("/", "Welcome"),
        ("/merge", "Merge PDFs"),
        ("/split", "Split PDF"),
        ("/render-pages-to-images", "PDF to Images"),
        ("/convert-images-to-pdf", "Images"),
        ("/convert-office-to-pdf", "Office to PDF"),
        ("/set-password", "Set Password"),
        ("/optimize", "Optimize PDF"),
    ],
)
def test_get_pages_ok(client, path: str, needle: str):
    resp = client.get(path)
    assert resp.status_code == 200
    assert needle.encode("utf-8") in resp.data


def test_merge_missing_files_shows_error(client):
    resp = client.post("/merge", data={}, content_type="multipart/form-data")
    assert resp.status_code == 400
    assert b"No files uploaded." in resp.data


def test_split_missing_file_shows_error(client):
    resp = client.post("/split", data={}, content_type="multipart/form-data")
    assert resp.status_code == 400
    assert b"No file uploaded." in resp.data


def test_merge_happy_path_returns_pdf(client):
    pdf1 = _pdf_bytes()
    pdf2 = _pdf_bytes()
    data = {
        "files": [
            (BytesIO(pdf1), "a.pdf"),
            (BytesIO(pdf2), "b.pdf"),
        ],
        "output_name": "out.pdf",
    }
    resp = client.post("/merge", data=data, content_type="multipart/form-data")
    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert resp.headers.get("Content-Disposition") == 'attachment; filename="out.pdf"'
    assert resp.data.startswith(b"%PDF")
