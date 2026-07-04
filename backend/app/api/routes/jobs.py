from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from app.api.deps import get_job_service
from app.schemas.job import JobStatus
from app.services import JobService

router = APIRouter()


@router.get("/jobs/{job_id}", response_model=JobStatus)
def get_job(job_id: str, service: JobService = Depends(get_job_service)) -> JobStatus:
    return service.get_status(job_id)


@router.get("/jobs/{job_id}/result")
def get_job_result(job_id: str, service: JobService = Depends(get_job_service)) -> Response:
    result = service.get_result(job_id)
    return Response(
        content=result.data,
        media_type=result.media_type,
        headers={"Content-Disposition": f'attachment; filename="{result.filename}"'},
    )
