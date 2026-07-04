from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.api.deps import get_job_service, to_incoming_file, to_incoming_files
from app.schemas.job import JobCreated
from app.services import JobService

router = APIRouter()


@router.post("/merge", response_model=JobCreated, status_code=202)
def merge(
    files: list[UploadFile] = File(...),
    password: str | None = Form(None),
    output_name: str | None = Form(None),
    service: JobService = Depends(get_job_service),
) -> JobCreated:
    return service.merge(to_incoming_files(files), password, output_name)


@router.post("/split", response_model=JobCreated, status_code=202)
def split(
    file: UploadFile = File(...),
    password: str | None = Form(None),
    name_template: str | None = Form(None),
    service: JobService = Depends(get_job_service),
) -> JobCreated:
    return service.split(to_incoming_file(file), password, name_template)


@router.post("/render-pages-to-images", response_model=JobCreated, status_code=202)
def render_pages_to_images(
    file: UploadFile = File(...),
    password: str | None = Form(None),
    format: str = Form("png"),
    dpi: int = Form(200),
    service: JobService = Depends(get_job_service),
) -> JobCreated:
    return service.render_pages_to_images(to_incoming_file(file), format, dpi, password)


@router.post("/convert-images-to-pdf", response_model=JobCreated, status_code=202)
def convert_images_to_pdf(
    files: list[UploadFile] = File(...),
    output_name: str | None = Form(None),
    service: JobService = Depends(get_job_service),
) -> JobCreated:
    return service.images_to_pdf(to_incoming_files(files), output_name)


@router.post("/convert-office-to-pdf", response_model=JobCreated, status_code=202)
def convert_office_to_pdf(
    file: UploadFile = File(...),
    kind: str = Form("auto"),
    engine: str = Form("libreoffice"),
    output_name: str | None = Form(None),
    service: JobService = Depends(get_job_service),
) -> JobCreated:
    return service.office_to_pdf(to_incoming_file(file), kind, engine, output_name)


@router.post("/set-password", response_model=JobCreated, status_code=202)
def set_password(
    file: UploadFile = File(...),
    user_pass: str = Form(...),
    open_password: str | None = Form(None),
    output_name: str | None = Form(None),
    service: JobService = Depends(get_job_service),
) -> JobCreated:
    return service.set_password(to_incoming_file(file), user_pass, open_password, output_name)


@router.post("/optimize", response_model=JobCreated, status_code=202)
def optimize(
    file: UploadFile = File(...),
    method: str = Form("pikepdf"),
    open_password: str | None = Form(None),
    linearize: bool = Form(False),
    gs_preset: str = Form("ebook"),
    raster_dpi: int = Form(150),
    raster_jpeg_quality: int = Form(75),
    raster_grayscale: bool = Form(False),
    output_name: str | None = Form(None),
    service: JobService = Depends(get_job_service),
) -> JobCreated:
    return service.optimize(
        to_incoming_file(file),
        method,
        open_password,
        linearize,
        gs_preset,
        raster_dpi,
        raster_jpeg_quality,
        raster_grayscale,
        output_name,
    )
