from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.router import api_router
from app.core.config import settings
from app.services.errors import JobFailed, JobNotFound, JobNotReady


def _register_exception_handlers(app: FastAPI) -> None:
    """Map service/domain errors to HTTP responses (presentation concern)."""

    @app.exception_handler(ValueError)
    async def _value_error(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(JobNotFound)
    async def _not_found(_: Request, exc: JobNotFound) -> JSONResponse:
        return JSONResponse(
            status_code=404, content={"detail": "Result not available or expired."}
        )

    @app.exception_handler(JobNotReady)
    async def _not_ready(_: Request, exc: JobNotReady) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "Job is not finished yet."})

    @app.exception_handler(JobFailed)
    async def _failed(_: Request, exc: JobFailed) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": exc.message})


def create_app() -> FastAPI:
    app = FastAPI(title=settings.api_title, version=__version__)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @app.middleware("http")
    async def limit_upload_size(request: Request, call_next):
        if request.method == "POST" and settings.max_upload_bytes > 0:
            content_length = request.headers.get("content-length")
            if content_length and int(content_length) > settings.max_upload_bytes:
                return JSONResponse(
                    status_code=413,
                    content={"detail": f"Upload exceeds {settings.max_upload_mb} MB limit."},
                )
        return await call_next(request)

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    _register_exception_handlers(app)
    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
