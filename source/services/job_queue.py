"""Persistent SQLite-backed outbox job queue with retries, leases, and handler registry."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import socket
import threading
from typing import Callable
import uuid

from .db import sqlite_connection, sqlite_transaction

DEFAULT_LEASE_SECONDS = 300
JobHandler = Callable[[str], None]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_iso(dt: datetime) -> str:
    return dt.isoformat()


def _generate_worker_id() -> str:
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:6]}"


@dataclass(frozen=True)
class QueuedJob:
    id: int
    job_type: str
    dedupe_key: str
    payload_json: str
    attempts: int
    max_attempts: int


class SqliteJobQueue:
    """Durable, domain-agnostic SQLite outbox queue supporting multiple worker processes."""

    def __init__(
        self,
        db_path: Path,
        lease_seconds: int = DEFAULT_LEASE_SECONDS,
        worker_id: str | None = None,
    ) -> None:
        self.db_path = db_path
        self.lease_seconds = lease_seconds
        self.worker_id = worker_id or _generate_worker_id()
        self._handlers: dict[str, JobHandler] = {}

        with sqlite_transaction(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS fulfillment_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_type TEXT NOT NULL,
                    dedupe_key TEXT NOT NULL UNIQUE,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL DEFAULT 5,
                    next_run_at TEXT NOT NULL,
                    locked_by TEXT,
                    locked_until TEXT,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            existing_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(fulfillment_jobs)").fetchall()
            }
            if "locked_by" not in existing_cols:
                conn.execute("ALTER TABLE fulfillment_jobs ADD COLUMN locked_by TEXT")
            if "locked_until" not in existing_cols:
                conn.execute("ALTER TABLE fulfillment_jobs ADD COLUMN locked_until TEXT")

            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_fulfillment_jobs_status_next
                ON fulfillment_jobs (status, next_run_at, locked_until)
                """
            )

    def register_handler(self, job_type: str, handler: JobHandler) -> None:
        """Registers an execution callback for a specific job_type."""
        self._handlers[job_type] = handler

    def enqueue(
        self,
        job_type: str,
        dedupe_key: str,
        payload_json: str,
        max_attempts: int = 5,
    ) -> int:
        """Persists a job idempotently by dedupe_key and returns its job ID."""
        now = _to_iso(_utc_now())
        with sqlite_transaction(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO fulfillment_jobs
                (job_type, dedupe_key, payload_json, status, attempts, max_attempts, next_run_at, created_at, updated_at)
                VALUES (?, ?, ?, 'pending', 0, ?, ?, ?, ?)
                """,
                (job_type, dedupe_key, payload_json, max_attempts, now, now, now),
            )
            row = conn.execute(
                "SELECT id FROM fulfillment_jobs WHERE dedupe_key = ?",
                (dedupe_key,),
            ).fetchone()
            if row is None:
                raise RuntimeError(
                    f"Failed to retrieve enqueued job for key '{dedupe_key}'."
                )
            return int(row["id"])

    def claim_next_job(self) -> QueuedJob | None:
        """Atomically claims the oldest due pending job or an expired running lease."""
        now_dt = _utc_now()
        now = _to_iso(now_dt)
        lease_until = _to_iso(now_dt + timedelta(seconds=self.lease_seconds))

        with sqlite_transaction(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT id, job_type, dedupe_key, payload_json, attempts, max_attempts
                FROM fulfillment_jobs
                WHERE (status = 'pending' AND next_run_at <= ?)
                   OR (status = 'running' AND locked_until IS NOT NULL AND locked_until <= ?)
                ORDER BY id ASC
                LIMIT 1
                """,
                (now, now),
            ).fetchone()
            if row is None:
                return None

            job_id = int(row["id"])
            new_attempts = int(row["attempts"]) + 1
            conn.execute(
                """
                UPDATE fulfillment_jobs
                SET status = 'running',
                    attempts = ?,
                    locked_by = ?,
                    locked_until = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (new_attempts, self.worker_id, lease_until, now, job_id),
            )
            return QueuedJob(
                id=job_id,
                job_type=str(row["job_type"]),
                dedupe_key=str(row["dedupe_key"]),
                payload_json=str(row["payload_json"]),
                attempts=new_attempts,
                max_attempts=int(row["max_attempts"]),
            )

    def mark_completed(self, job_id: int) -> None:
        now = _to_iso(_utc_now())
        with sqlite_transaction(self.db_path) as conn:
            conn.execute(
                """
                UPDATE fulfillment_jobs
                SET status = 'completed',
                    locked_by = NULL,
                    locked_until = NULL,
                    last_error = NULL,
                    updated_at = ?
                WHERE id = ? AND locked_by = ?
                """,
                (now, job_id, self.worker_id),
            )

    def mark_failed(self, job: QueuedJob, error_message: str) -> None:
        now_dt = _utc_now()
        now = _to_iso(now_dt)
        if job.attempts >= job.max_attempts:
            status = "failed"
            next_run = now
        else:
            status = "pending"
            delay_seconds = 30 * (4 ** (job.attempts - 1))
            next_run = _to_iso(now_dt + timedelta(seconds=delay_seconds))

        with sqlite_transaction(self.db_path) as conn:
            conn.execute(
                """
                UPDATE fulfillment_jobs
                SET status = ?,
                    next_run_at = ?,
                    locked_by = NULL,
                    locked_until = NULL,
                    last_error = ?,
                    updated_at = ?
                WHERE id = ? AND locked_by = ?
                """,
                (status, next_run, error_message[:2000], now, job.id, self.worker_id),
            )

    def process_one(self) -> bool:
        """Claims and executes a single due job via its registered handler."""
        job = self.claim_next_job()
        if job is None:
            return False

        try:
            handler = self._handlers.get(job.job_type)
            if handler is None:
                raise ValueError(f"No handler registered for job_type: '{job.job_type}'")

            handler(job.payload_json)
            print(f"[QUEUE-OK] Job #{job.id} ({job.job_type}, key={job.dedupe_key})")
            self.mark_completed(job.id)
        except Exception as exc:
            print(
                f"[QUEUE-RETRY] Job #{job.id} (attempt {job.attempts}/{job.max_attempts}) failed: {exc}"
            )
            self.mark_failed(job, str(exc))
        return True

    def list_jobs(
        self, status: str | None = None, limit: int = 50
    ) -> list[dict[str, object]]:
        """Returns recent jobs, optionally filtered by status."""
        with sqlite_connection(self.db_path) as conn:
            if status:
                rows = conn.execute(
                    """
                    SELECT id, job_type, dedupe_key, status, attempts, max_attempts,
                           next_run_at, locked_by, locked_until, last_error, updated_at
                    FROM fulfillment_jobs
                    WHERE status = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, job_type, dedupe_key, status, attempts, max_attempts,
                           next_run_at, locked_by, locked_until, last_error, updated_at
                    FROM fulfillment_jobs
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def retry_job(self, job_id: int) -> bool:
        """Resets a failed (or stuck) job back to 'pending' with attempts=0."""
        now = _to_iso(_utc_now())
        with sqlite_transaction(self.db_path) as conn:
            cur = conn.execute(
                """
                UPDATE fulfillment_jobs
                SET status = 'pending',
                    attempts = 0,
                    next_run_at = ?,
                    locked_by = NULL,
                    locked_until = NULL,
                    last_error = NULL,
                    updated_at = ?
                WHERE id = ? AND status IN ('failed', 'pending')
                """,
                (now, now, job_id),
            )
            return cur.rowcount > 0

class OutboxWorkerThread:
    """Background polling loop running inside the FastAPI server process."""

    def __init__(
            self,
            queue: SqliteJobQueue,
            poll_interval: float = 1.0,
    ) -> None:
        self.queue = queue
        self.poll_interval = poll_interval
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                worked = self.queue.process_one()
                if not worked:
                    self._stop_event.wait(self.poll_interval)
            except Exception as exc:
                print(f"[QUEUE-WORKER-ERROR] {exc}")
                self._stop_event.wait(self.poll_interval)

