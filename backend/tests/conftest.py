from __future__ import annotations

import os
import tempfile

import pytest

# Configure the app before it is imported: throwaway storage dir, and run
# jobs inline in the API process instead of the worker pool.
_TMP = tempfile.mkdtemp(prefix="pdfkit_test_storage_")
os.environ.setdefault("PDFKIT_STORAGE_BACKEND", "filesystem")
os.environ["PDFKIT_STORAGE_ROOT"] = _TMP
os.environ["PDFKIT_JOBS_EAGER"] = "1"


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def sample_pdf(tmp_path):
    """Return a factory that writes a small multi-page PDF and returns its bytes."""
    import fitz

    def _make(pages: int = 1, text: str = "hello") -> bytes:
        doc = fitz.open()
        for i in range(pages):
            page = doc.new_page()
            page.insert_text((72, 72), f"{text} {i + 1}")
        data = doc.tobytes()
        doc.close()
        return data

    return _make
