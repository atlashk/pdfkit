from __future__ import annotations


class JobError(Exception):
    """Base class for job-related service errors."""


class JobNotFound(JobError):
    """The job or its result does not exist (or has expired)."""


class JobNotReady(JobError):
    """The job exists but has not finished yet."""


class JobFailed(JobError):
    """The job finished with an error."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
