"""Background historical snapshot rebuild with in-memory progress tracking."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import date
from typing import Callable, Dict, Optional

from sqlmodel import Session

from app.db.session import engine

logger = logging.getLogger(__name__)

ProgressFn = Callable[[dict], None]

_rebuild_locks: dict[int, asyncio.Lock] = {}


@dataclass
class SnapshotRebuildJobState:
    """Latest snapshot rebuild job for a user (single in-flight job per user)."""

    status: str = "idle"  # idle | running | complete | error
    phase: str = ""
    progress: int = 0
    message: str = ""
    current: Optional[int] = None
    total: Optional[int] = None
    snapshots_created: int = 0
    error: Optional[str] = None


_user_jobs: Dict[int, SnapshotRebuildJobState] = {}


def get_snapshot_rebuild_status(user_id: int) -> SnapshotRebuildJobState:
    """Return the current or last snapshot rebuild job state for a user."""
    return _user_jobs.get(user_id, SnapshotRebuildJobState())


def clear_snapshot_rebuild_state(user_id: int) -> None:
    """Clear in-memory snapshot rebuild progress for a user."""
    _user_jobs.pop(user_id, None)
    _rebuild_locks.pop(user_id, None)


def _lock_for(user_id: int) -> asyncio.Lock:
    if user_id not in _rebuild_locks:
        _rebuild_locks[user_id] = asyncio.Lock()
    return _rebuild_locks[user_id]


def _job_progress_callback(user_id: int) -> ProgressFn:
    def on_progress(event: dict) -> None:
        state = _user_jobs.get(user_id)
        if not state:
            return
        state.phase = str(event.get("phase") or state.phase)
        state.progress = int(event.get("progress") or state.progress)
        state.message = str(event.get("message") or state.message)
        current = event.get("current")
        total = event.get("total")
        state.current = int(current) if current is not None else None
        state.total = int(total) if total is not None else None

    return on_progress


async def run_snapshot_rebuild_job(
    user_id: int,
    *,
    from_date: Optional[date] = None,
) -> int:
    """Rebuild month-end snapshots for one user, updating shared job state."""
    from app.services.historical_snapshot_service import rebuild_monthly_snapshots

    lock = _lock_for(user_id)
    if lock.locked():
        logger.debug("Snapshot rebuild already running for user %s", user_id)
        return get_snapshot_rebuild_status(user_id).snapshots_created

    async with lock:
        state = SnapshotRebuildJobState(
            status="running",
            phase="snapshots",
            progress=0,
            message="Starting snapshot sync…",
        )
        _user_jobs[user_id] = state
        on_progress = _job_progress_callback(user_id)

        try:
            with Session(engine) as session:
                created = await rebuild_monthly_snapshots(
                    session,
                    user_id,
                    from_date=from_date,
                    on_progress=on_progress,
                )
                session.commit()
            state.status = "complete"
            state.phase = "done"
            state.progress = 100
            state.snapshots_created = created
            state.message = f"Updated {created} monthly snapshot{'s' if created != 1 else ''}"
            return created
        except Exception as exc:
            logger.exception("Snapshot rebuild failed for user %s", user_id)
            state.status = "error"
            state.error = str(exc)
            state.message = "Snapshot sync failed"
            raise


async def _run_import_snapshot_rebuild(
    user_id: int,
    *,
    from_date: Optional[date] = None,
) -> None:
    from app.services.historical_snapshot_service import _first_transaction_date

    rebuild_from = from_date
    if rebuild_from is None:
        try:
            with Session(engine) as session:
                rebuild_from = _first_transaction_date(session, user_id)
        except Exception:
            logger.exception("Could not resolve first transaction date for user %s", user_id)

    try:
        await run_snapshot_rebuild_job(user_id, from_date=rebuild_from)
    except Exception:
        pass


def schedule_snapshot_rebuild_after_import(
    user_id: int,
    *,
    from_date: Optional[date] = None,
) -> None:
    """Fire-and-forget month-end snapshot rebuild after CSV import is finalized."""
    asyncio.create_task(_run_import_snapshot_rebuild(user_id, from_date=from_date))


async def wait_for_snapshot_rebuild_idle(user_id: int, *, timeout: float = 120.0) -> bool:
    """Return True when no snapshot rebuild is holding the per-user lock."""
    lock = _lock_for(user_id)
    if not lock.locked():
        return True
    deadline = time.monotonic() + timeout
    while lock.locked():
        if time.monotonic() >= deadline:
            return False
        await asyncio.sleep(0.05)
    return True
