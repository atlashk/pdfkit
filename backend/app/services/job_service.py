"""Application layer: orchestrates job submission and retrieval.

The service is framework-agnostic — it does not depend on FastAPI. Routers adapt
HTTP uploads into :class:`IncomingFile` values and translate the exceptions in
:mod:`app.services.errors` into HTTP responses.
"""

from __future__ import annotations

import uuid
from concurrent.futures import Future
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Callable

from app.core.jobs import job_runner
from app.infrastructure.storage import Storage, get_storage
from app.infrastructure.tasks import pdf_tasks
from app.schemas.job import JobCreated, JobState, JobStatus
from app.services.errors import JobFailed, JobNotFound, JobNotReady
from app.utils.files import (
    IMAGE_EXTS,
    infer_office_kind,
    resolve_pdf_output_name,
    safe_filename,
)

DEFAULT_SPLIT_TEMPLATE = "{stem}_p{page:0{width}d}.pdf"


@dataclass(slots=True)
class IncomingFile:
    """A file to process, decoupled from any web framework."""

    filename: str
    stream: BinaryIO


@dataclass(slots=True)
class ResultFile:
    data: bytes
    filename: str
    media_type: str


def _clean(value: str | None) -> str | None:
    v = (value or "").strip()
    return v or None


def _state_of(future: Future) -> JobState:
    if future.running():
        return JobState.processing
    if not future.done():
        return JobState.pending
    return JobState.error if future.exception() else JobState.done


class JobService:
    def __init__(self, storage: Storage | None = None) -> None:
        self._storage = storage or get_storage()

    # ------------------------------------------------------------------ #
    # submission helpers
    # ------------------------------------------------------------------ #
    def _new_job(self, files: list[IncomingFile]) -> tuple[str, list[str]]:
        job_id = uuid.uuid4().hex
        keys: list[str] = []
        for i, f in enumerate(files):
            name = safe_filename(f.filename or f"input_{i}")
            key = f"jobs/{job_id}/inputs/{i:03d}_{name}"
            f.stream.seek(0)
            self._storage.put_stream(key, f.stream)
            keys.append(key)
        return job_id, keys

    @staticmethod
    def _dispatch(fn: Callable[..., object], job_id: str, *args: object) -> JobCreated:
        job_runner.submit(job_id, fn, job_id, *args)
        return JobCreated(job_id=job_id)

    # ------------------------------------------------------------------ #
    # operations
    # ------------------------------------------------------------------ #
    def merge(self, files: list[IncomingFile], password: str | None, output_name: str | None) -> JobCreated:
        job_id, keys = self._new_job(files)
        name = resolve_pdf_output_name(output_name, "merged.pdf")
        return self._dispatch(pdf_tasks.merge_task, job_id, keys, _clean(password), name)

    def split(self, file: IncomingFile, password: str | None, name_template: str | None) -> JobCreated:
        job_id, keys = self._new_job([file])
        template = (name_template or "").strip() or DEFAULT_SPLIT_TEMPLATE
        return self._dispatch(pdf_tasks.split_task, job_id, keys[0], template, _clean(password))

    def render_pages_to_images(
        self, file: IncomingFile, fmt: str, dpi: int, password: str | None
    ) -> JobCreated:
        job_id, keys = self._new_job([file])
        return self._dispatch(
            pdf_tasks.render_images_task, job_id, keys[0], (fmt or "png").strip().lower(), int(dpi), _clean(password)
        )

    def images_to_pdf(self, files: list[IncomingFile], output_name: str | None) -> JobCreated:
        for f in files:
            ext = Path(safe_filename(f.filename or "")).suffix.lower()
            if ext not in IMAGE_EXTS:
                raise ValueError("Images -> PDF supports only image files.")
        job_id, keys = self._new_job(files)
        name = resolve_pdf_output_name(output_name, "images.pdf")
        return self._dispatch(pdf_tasks.images_to_pdf_task, job_id, keys, name)

    def office_to_pdf(
        self, file: IncomingFile, kind: str, engine: str, output_name: str | None
    ) -> JobCreated:
        resolved = (kind or "auto").strip().lower()
        if resolved == "auto":
            resolved = infer_office_kind(Path(safe_filename(file.filename or "")).suffix)
        if resolved not in {"word", "excel", "powerpoint"}:
            raise ValueError("Invalid type.")
        job_id, keys = self._new_job([file])
        name = resolve_pdf_output_name(output_name, "output.pdf")
        engine_v = (engine or "libreoffice").strip().lower()
        return self._dispatch(pdf_tasks.office_to_pdf_task, job_id, keys[0], resolved, engine_v, name)

    def set_password(
        self, file: IncomingFile, user_pass: str, open_password: str | None, output_name: str | None
    ) -> JobCreated:
        pwd = (user_pass or "").strip()
        if not pwd:
            raise ValueError("User password is required.")
        job_id, keys = self._new_job([file])
        name = resolve_pdf_output_name(output_name, "encrypted.pdf")
        return self._dispatch(
            pdf_tasks.set_password_task, job_id, keys[0], pwd, _clean(open_password), name
        )

    def optimize(
        self,
        file: IncomingFile,
        method: str,
        open_password: str | None,
        linearize: bool,
        gs_preset: str,
        raster_dpi: int,
        raster_jpeg_quality: int,
        raster_grayscale: bool,
        output_name: str | None,
    ) -> JobCreated:
        job_id, keys = self._new_job([file])
        name = resolve_pdf_output_name(output_name, "optimized.pdf")
        return self._dispatch(
            pdf_tasks.optimize_task,
            job_id,
            keys[0],
            (method or "pikepdf").strip(),
            _clean(open_password),
            bool(linearize),
            (gs_preset or "ebook").strip(),
            int(raster_dpi),
            int(raster_jpeg_quality),
            bool(raster_grayscale),
            name,
        )

    # ------------------------------------------------------------------ #
    # retrieval
    # ------------------------------------------------------------------ #
    def _future(self, job_id: str) -> Future:
        future = job_runner.get(job_id)
        if future is None:
            raise JobNotFound()
        return future

    def get_status(self, job_id: str) -> JobStatus:
        future = self._future(job_id)
        state = _state_of(future)
        if state is JobState.error:
            return JobStatus(job_id=job_id, state=state, error=str(future.exception()))
        if state is JobState.done:
            payload = future.result() or {}
            return JobStatus(job_id=job_id, state=state, filename=payload.get("filename"))
        return JobStatus(job_id=job_id, state=state)

    def get_result(self, job_id: str) -> ResultFile:
        future = self._future(job_id)
        state = _state_of(future)
        if state is JobState.error:
            raise JobFailed(str(future.exception()))
        if state is not JobState.done:
            raise JobNotReady()

        payload = future.result() or {}
        key = payload.get("result_key")
        if not key:
            raise JobNotFound()
        try:
            data = self._storage.get_bytes(key)
        except FileNotFoundError as e:
            raise JobNotFound() from e
        return ResultFile(
            data=data,
            filename=payload.get("filename", "download"),
            media_type=payload.get("media_type", "application/octet-stream"),
        )
