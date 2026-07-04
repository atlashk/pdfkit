"""In-process job runner: replaces Celery + Redis for this single-server app.

Jobs run in a ``ProcessPoolExecutor`` and their state lives in an in-memory
registry, so restarting the server forgets jobs (result files already written
to storage are untouched). Finished entries are pruned after
``result_ttl_seconds``, matching the old Celery ``result_expires`` behaviour.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import Future, ProcessPoolExecutor
from typing import Any, Callable

from app.core.config import settings


class JobRunner:
    def __init__(self) -> None:
        self._executor: ProcessPoolExecutor | None = None
        self._lock = threading.Lock()
        self._jobs: dict[str, Future] = {}
        self._expiry: dict[str, float] = {}

    def _get_executor(self) -> ProcessPoolExecutor:
        # Created lazily so importing this module (e.g. in worker child
        # processes on Windows) never spawns a pool of its own.
        with self._lock:
            if self._executor is None:
                self._executor = ProcessPoolExecutor(max_workers=settings.job_workers)
            return self._executor

    def submit(self, job_id: str, fn: Callable[..., Any], *args: Any) -> None:
        if settings.jobs_eager:
            future: Future = Future()
            try:
                future.set_result(fn(*args))
            except Exception as exc:  # recorded as the job's failure, not raised
                future.set_exception(exc)
        else:
            future = self._get_executor().submit(fn, *args)
        future.add_done_callback(lambda _: self._mark_finished(job_id))
        with self._lock:
            self._prune_locked()
            self._jobs[job_id] = future

    def get(self, job_id: str) -> Future | None:
        with self._lock:
            self._prune_locked()
            return self._jobs.get(job_id)

    def _mark_finished(self, job_id: str) -> None:
        with self._lock:
            self._expiry[job_id] = time.monotonic() + settings.result_ttl_seconds

    def _prune_locked(self) -> None:
        now = time.monotonic()
        for job_id, expires_at in list(self._expiry.items()):
            if now >= expires_at:
                self._jobs.pop(job_id, None)
                del self._expiry[job_id]


job_runner = JobRunner()
