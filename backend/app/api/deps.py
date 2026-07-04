from __future__ import annotations

from fastapi import HTTPException, UploadFile

from app.services import IncomingFile, JobService


def get_job_service() -> JobService:
    """FastAPI dependency providing the application service."""
    return JobService()


def to_incoming_files(uploads: list[UploadFile]) -> list[IncomingFile]:
    valid = [
        IncomingFile(filename=f.filename or "", stream=f.file)
        for f in uploads
        if f is not None and f.filename
    ]
    if not valid:
        raise HTTPException(status_code=400, detail="No files uploaded.")
    return valid


def to_incoming_file(upload: UploadFile) -> IncomingFile:
    if upload is None or not upload.filename:
        raise HTTPException(status_code=400, detail="No file uploaded.")
    return IncomingFile(filename=upload.filename, stream=upload.file)
