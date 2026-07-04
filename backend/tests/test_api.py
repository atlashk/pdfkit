from __future__ import annotations

import io
import zipfile


def _poll_result(client, job_id):
    status = client.get(f"/api/jobs/{job_id}")
    assert status.status_code == 200, status.text
    body = status.json()
    assert body["state"] == "done", body
    result = client.get(f"/api/jobs/{job_id}/result")
    assert result.status_code == 200, result.text
    return body, result


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_merge_end_to_end(client, sample_pdf):
    files = [
        ("files", ("a.pdf", sample_pdf(1, "a"), "application/pdf")),
        ("files", ("b.pdf", sample_pdf(2, "b"), "application/pdf")),
    ]
    resp = client.post("/api/merge", files=files, data={"output_name": "out.pdf"})
    assert resp.status_code == 202, resp.text
    job_id = resp.json()["job_id"]

    body, result = _poll_result(client, job_id)
    assert body["filename"] == "out.pdf"
    assert result.content[:4] == b"%PDF"
    assert 'filename="out.pdf"' in result.headers["content-disposition"]


def test_merge_requires_files(client):
    resp = client.post("/api/merge", data={})
    # FastAPI validates required File(...) -> 422
    assert resp.status_code in (400, 422)


def test_split_produces_zip(client, sample_pdf):
    resp = client.post(
        "/api/split",
        files={"file": ("doc.pdf", sample_pdf(3), "application/pdf")},
    )
    assert resp.status_code == 202, resp.text
    job_id = resp.json()["job_id"]

    _, result = _poll_result(client, job_id)
    zf = zipfile.ZipFile(io.BytesIO(result.content))
    assert len(zf.namelist()) == 3


def test_optimize_end_to_end(client, sample_pdf):
    resp = client.post(
        "/api/optimize",
        files={"file": ("big.pdf", sample_pdf(2), "application/pdf")},
        data={"method": "pikepdf"},
    )
    assert resp.status_code == 202, resp.text
    job_id = resp.json()["job_id"]

    _, result = _poll_result(client, job_id)
    assert result.content[:4] == b"%PDF"


def test_images_to_pdf_rejects_non_image(client, sample_pdf):
    resp = client.post(
        "/api/convert-images-to-pdf",
        files={"files": ("nope.pdf", sample_pdf(1), "application/pdf")},
    )
    assert resp.status_code == 400
