from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import jobs, operations

api_router = APIRouter()
api_router.include_router(operations.router, tags=["operations"])
api_router.include_router(jobs.router, tags=["jobs"])

__all__ = ["api_router"]
