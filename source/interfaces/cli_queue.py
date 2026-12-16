"""CLI tool for inspecting and retrying Book-Flow fulfillment outbox jobs."""

from __future__ import annotations

import argparse
import sys

from source.core.config import Settings, get_settings
from source.services.job_queue import SqliteJobQueue


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bookflow-queue",
        description="Inspect and retry Book-Flow SQLite outbox jobs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    list_p = sub.add_parser("list", help="List jobs in the outbox queue")
    list_p.add_argument(
        "--status",
        choices=["pending", "running", "completed", "failed"],
        default=None,
        help="Filter by job status",
    )
    list_p.add_argument("--limit", type=int, default=25, help="Max rows to show")

    retry_p = sub.add_parser("retry", help="Reset a failed job for immediate retry")
    retry_p.add_argument("job_id", type=int, help="Numeric ID of the job to retry")

    retry_all_p = sub.add_parser("retry-all-failed", help="Retry all failed jobs")
    retry_all_p.add_argument(
        "--limit", type=int, default=100, help="Max failed jobs to reset"
    )

    args = parser.parse_args(argv)
    cfg = settings or get_settings()
    queue = SqliteJobQueue(cfg.workspace_root / "workspace" / "orders.db")

    if args.command == "list":
        jobs = queue.list_jobs(status=args.status, limit=args.limit)
        if not jobs:
            print("No matching jobs found.")
            return 0
        for job in jobs:
            err = f" | error: {job['last_error']}" if job["last_error"] else ""
            print(
                f"#{job['id']} [{job['status'].upper()}] {job['dedupe_key']} "
                f"(attempts {job['attempts']}/{job['max_attempts']}, next={job['next_run_at']}){err}"
            )
        return 0

    if args.command == "retry":
        if queue.retry_job(args.job_id):
            print(f"Job #{args.job_id} reset to 'pending' for immediate retry.")
            return 0
        print(f"Job #{args.job_id} not found or currently running.", file=sys.stderr)
        return 1

    if args.command == "retry-all-failed":
        failed = queue.list_jobs(status="failed", limit=args.limit)
        count = sum(1 for j in failed if queue.retry_job(int(j["id"])))
        print(f"Reset {count} failed job(s) to 'pending'.")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
