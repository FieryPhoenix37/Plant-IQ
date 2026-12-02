"""Thread-safe in-memory job store with 2-hour TTL.

Each job has a type (simulation or optimization), a payload dict, a status, progress,
an optional result, and an optional error message.  All mutations are protected by a
single re-entrant lock so the FastAPI async routes and the background worker threads
can read/write concurrently without data races.
"""

from __future__ import annotations

import threading
import time
import uuid
from typing import Any

from vineyard.schemas import JobInfo, JobStatus


_TTL_SECONDS = 7200  # 2 hours


class _JobRecord:
    __slots__ = (
        "job_id", "job_type", "status", "progress", "message",
        "result", "error", "created_at", "payload",
    )

    def __init__(self, job_id: str, job_type: str, payload: dict) -> None:
        self.job_id = job_id
        self.job_type = job_type
        self.status: JobStatus = JobStatus.QUEUED
        self.progress: float = 0.0
        self.message: str = ""
        self.result: Any = None
        self.error: str | None = None
        self.created_at: float = time.monotonic()
        self.payload: dict = payload


class JobStore:
    """Thread-safe in-memory store for simulation and optimisation jobs."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._jobs: dict[str, _JobRecord] = {}

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create_job(self, job_type: str, payload: dict) -> str:
        """Create a new job and return its unique ID."""
        job_id = str(uuid.uuid4())
        with self._lock:
            self._purge_expired()
            self._jobs[job_id] = _JobRecord(job_id, job_type, payload)
        return job_id

    def update_status(
        self,
        job_id: str,
        status: JobStatus,
        progress: float | None = None,
        message: str | None = None,
        result: Any = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            rec = self._jobs.get(job_id)
            if rec is None:
                return
            rec.status = status
            if progress is not None:
                rec.progress = float(progress)
            if message is not None:
                rec.message = message
            if result is not None:
                rec.result = result
            if error is not None:
                rec.error = error

    def cancel(self, job_id: str) -> bool:
        """Mark the job CANCELLED.  Returns True if the job existed and was running/queued."""
        with self._lock:
            rec = self._jobs.get(job_id)
            if rec is None:
                return False
            if rec.status in (JobStatus.QUEUED, JobStatus.RUNNING):
                rec.status = JobStatus.CANCELLED
                return True
            return False

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get(self, job_id: str) -> _JobRecord | None:
        with self._lock:
            return self._jobs.get(job_id)

    def get_info(self, job_id: str) -> JobInfo | None:
        """Return a lightweight JobInfo schema object, or None if not found."""
        with self._lock:
            rec = self._jobs.get(job_id)
            if rec is None:
                return None
            return JobInfo(
                job_id=rec.job_id,
                job_type=rec.job_type,  # type: ignore[arg-type]
                status=rec.status,
                progress=rec.progress,
                message=rec.message,
                result_available=rec.result is not None,
                error=rec.error,
            )

    def is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            rec = self._jobs.get(job_id)
            return rec is not None and rec.status == JobStatus.CANCELLED

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _purge_expired(self) -> None:
        """Remove jobs older than TTL (called under the lock)."""
        now = time.monotonic()
        expired = [jid for jid, r in self._jobs.items() if now - r.created_at > _TTL_SECONDS]
        for jid in expired:
            del self._jobs[jid]


# Module-level singleton used by both routes and worker
job_store = JobStore()
