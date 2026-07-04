from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class JobState(str, Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    error = "error"


class JobCreated(BaseModel):
    job_id: str
    state: JobState = JobState.pending


class JobStatus(BaseModel):
    job_id: str
    state: JobState
    filename: str | None = None
    error: str | None = None
