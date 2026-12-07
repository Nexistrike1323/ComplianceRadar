"""
ComplianceRadar Persistent Background Worker & Scheduler Daemon.
Operates without requiring an open terminal window when launched via the
graphical desktop launcher or container compose stack.
"""
from __future__ import annotations

import os
import signal
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Allow importing backend/app
BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.logging_config import configure_logging, get_logger  # noqa: E402
from app.db.sqlite_store import get_store  # noqa: E402
from app.services.pipeline import run_gtm_pipeline  # noqa: E402

configure_logging(os.getenv("LOG_LEVEL", "INFO"))
logger = get_logger("worker")

_RUNNING = True


def _handle_signal(signum, _frame):
    global _RUNNING
    logger.info(f"Received signal {signum}, shutting down worker gracefully...")
    _RUNNING = False


signal.signal(signal.SIGTERM, _handle_signal)
signal.signal(signal.SIGINT, _handle_signal)


def process_due_schedules() -> int:
    store = get_store()
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    due_jobs = store.query_all(
        "SELECT * FROM scheduled_jobs WHERE is_paused = 0 AND (next_run_at IS NULL OR next_run_at <= ?)",
        (now_iso,),
    )
    executed = 0
    for job in due_jobs:
        logger.info(f"Executing scheduled job '{job['name']}' ({job['id']})")
        try:
            run_gtm_pipeline(store, trigger_type="scheduled")
            executed += 1
        except Exception as exc:
            logger.error(f"Scheduled job '{job['name']}' failed: {exc}")
        next_run = (now + timedelta(minutes=int(job["interval_minutes"]))).isoformat()
        store.execute(
            "UPDATE scheduled_jobs SET last_run_at = ?, next_run_at = ? WHERE id = ?",
            (now_iso, next_run, job["id"]),
        )
    return executed


def main() -> None:
    logger.info("ComplianceRadar Background Worker & Scheduler started")
    poll_seconds = int(os.getenv("WORKER_POLL_SECONDS", "30"))
    while _RUNNING:
        try:
            process_due_schedules()
        except Exception as exc:
            logger.exception(f"Worker loop error: {exc}")
        for _ in range(poll_seconds):
            if not _RUNNING:
                break
            time.sleep(1)
    logger.info("ComplianceRadar Worker stopped cleanly")


if __name__ == "__main__":
    main()
