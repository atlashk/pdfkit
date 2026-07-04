"""Job functions run by the in-process runner (:mod:`app.core.jobs`).

A job downloads its input(s) from storage into a local temp workspace, runs the
PDF operation, uploads the result back to storage, and returns a small metadata
dict (``result_key``, ``filename``, ``media_type``) that the API uses to serve
the finished file. These execute in worker processes, so they must stay
module-level and picklable.
"""

from __future__ import annotations

import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, TypedDict

from app.domain import pdf as core
from app.core.config import settings
from app.infrastructure.storage import get_storage
from app.utils.files import unique_path, zip_dir_to_bytes

PDF_MEDIA_TYPE = "application/pdf"
ZIP_MEDIA_TYPE = "application/zip"


class JobResult(TypedDict):
    result_key: str
    filename: str
    media_type: str


@contextmanager
def _workspace() -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="pdfkit_job_") as td:
        yield Path(td)


def _fetch(key: str, workdir: Path) -> Path:
    """Download a stored input into the workspace, keeping its basename."""
    dest = unique_path(workdir, Path(key).name)
    return get_storage().download(key, dest)


def _result_key(job_id: str, filename: str) -> str:
    return f"jobs/{job_id}/output/{filename}"


def _store_file(job_id: str, path: Path, media_type: str) -> JobResult:
    key = _result_key(job_id, path.name)
    with path.open("rb") as fh:
        get_storage().put_stream(key, fh)
    return {"result_key": key, "filename": path.name, "media_type": media_type}


def _store_bytes(job_id: str, filename: str, data: bytes, media_type: str) -> JobResult:
    key = _result_key(job_id, filename)
    get_storage().put_bytes(key, data)
    return {"result_key": key, "filename": filename, "media_type": media_type}


def merge_task(job_id: str, input_keys: list[str], password: str | None, output_name: str) -> JobResult:
    with _workspace() as work:
        inputs = [_fetch(k, work) for k in input_keys]
        out = work / output_name
        core.merge_pdfs(inputs, out, password)
        return _store_file(job_id, out, PDF_MEDIA_TYPE)


def split_task(job_id: str, input_key: str, name_template: str, password: str | None) -> JobResult:
    with _workspace() as work:
        src = _fetch(input_key, work)
        out_dir = work / "pages"
        core.split_pdf(src, out_dir, name_template, password)
        data = zip_dir_to_bytes(out_dir)
        return _store_bytes(job_id, f"{src.stem}_pages.zip", data, ZIP_MEDIA_TYPE)


def render_images_task(
    job_id: str, input_key: str, fmt: str, dpi: int, password: str | None
) -> JobResult:
    with _workspace() as work:
        src = _fetch(input_key, work)
        out_dir = work / "images"
        core.convert_to_images(src, out_dir, fmt, dpi, password)
        data = zip_dir_to_bytes(out_dir)
        return _store_bytes(job_id, f"{src.stem}_images.zip", data, ZIP_MEDIA_TYPE)


def images_to_pdf_task(job_id: str, input_keys: list[str], output_name: str) -> JobResult:
    with _workspace() as work:
        inputs = [_fetch(k, work) for k in input_keys]
        out = work / output_name
        core.convert_images_to_pdf(inputs, out)
        return _store_file(job_id, out, PDF_MEDIA_TYPE)


def office_to_pdf_task(
    job_id: str, input_key: str, kind: str, engine: str, output_name: str
) -> JobResult:
    with _workspace() as work:
        src = _fetch(input_key, work)
        out = work / output_name
        lo_path = settings.libreoffice_path
        if kind == "word":
            core.convert_word_to_pdf(src, out, libreoffice_path=lo_path, engine=engine)
        elif kind == "excel":
            core.convert_excel_to_pdf(src, out, libreoffice_path=lo_path, engine=engine)
        elif kind == "powerpoint":
            core.convert_powerpoint_to_pdf(src, out, libreoffice_path=lo_path, engine=engine)
        else:
            raise ValueError("kind must be word, excel, or powerpoint")
        return _store_file(job_id, out, PDF_MEDIA_TYPE)


def set_password_task(
    job_id: str, input_key: str, user_password: str, open_password: str | None, output_name: str
) -> JobResult:
    with _workspace() as work:
        src = _fetch(input_key, work)
        out = work / output_name
        core.set_password(
            input_pdf=src,
            output_pdf=out,
            user_password=user_password,
            open_password=open_password,
            inplace=False,
        )
        return _store_file(job_id, out, PDF_MEDIA_TYPE)


def optimize_task(
    job_id: str,
    input_key: str,
    method: str,
    open_password: str | None,
    linearize: bool,
    gs_preset: str,
    raster_dpi: int,
    raster_jpeg_quality: int,
    raster_grayscale: bool,
    output_name: str,
) -> JobResult:
    with _workspace() as work:
        src = _fetch(input_key, work)
        out = work / output_name
        core.optimize_pdf(
            input_pdf=src,
            output_pdf=out,
            open_password=open_password,
            inplace=False,
            linearize=linearize,
            method=method,
            gs_path=settings.ghostscript_path,
            gs_preset=gs_preset,
            raster_dpi=raster_dpi,
            raster_jpeg_quality=raster_jpeg_quality,
            raster_grayscale=raster_grayscale,
        )
        return _store_file(job_id, out, PDF_MEDIA_TYPE)
