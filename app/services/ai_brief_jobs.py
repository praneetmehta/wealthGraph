"""Background jobs to warm the AI daily brief cache after portfolio snapshots."""

from __future__ import annotations

import asyncio
import logging

from sqlmodel import Session

from app.db.session import engine
from app.services.display_currency import resolve_display_currency

logger = logging.getLogger(__name__)

_brief_locks: dict[str, asyncio.Lock] = {}


def _lock_for(user_id: int, currency: str) -> asyncio.Lock:
    key = f"{user_id}:{currency.upper()}"
    if key not in _brief_locks:
        _brief_locks[key] = asyncio.Lock()
    return _brief_locks[key]


async def generate_daily_brief_after_snapshot(user_id: int, snapshot_id: int) -> None:
    """Regenerate and cache the home-screen brief for a user after a new snapshot."""
    with Session(engine) as session:
        currency = resolve_display_currency(session, user_id, None)

    lock = _lock_for(user_id, currency)
    if lock.locked():
        logger.debug("Daily brief generation already running for user %s", user_id)
        return

    async with lock:
        try:
            with Session(engine) as session:
                from app.services.ai_insights_service import AiInsightsService

                service = AiInsightsService(session=session, target_currency=currency)
                await service.materialize_daily_brief(
                    user_id,
                    expected_snapshot_id=snapshot_id,
                )
            logger.info(
                "Daily brief cached for user %s after snapshot %s",
                user_id,
                snapshot_id,
            )
        except Exception:
            logger.exception(
                "Failed to generate daily brief for user %s after snapshot %s",
                user_id,
                snapshot_id,
            )


def schedule_daily_brief_after_snapshot(user_id: int, snapshot_id: int) -> None:
    """Fire-and-forget brief generation (API background task or scheduler)."""
    asyncio.create_task(generate_daily_brief_after_snapshot(user_id, snapshot_id))
