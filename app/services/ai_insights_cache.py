"""In-memory cache for AI-generated insight responses."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import Dict, Optional

from pydantic import BaseModel

# Daily brief uses one active entry per user + currency (model stored on the value).
_DAILY_BRIEF_SLOT = "active"


@dataclass(frozen=True)
class CachedInsightEntry:
    """Cached model output plus validity markers for invalidation."""

    value: BaseModel
    snapshot_id: Optional[int] = None
    fingerprint: str = ""


_store: Dict[str, CachedInsightEntry] = {}
_lock = Lock()


def _cache_key(endpoint: str, user_id: int, currency: str, model: str) -> str:
    return f"{endpoint}:{user_id}:{currency.upper()}:{model}"


def get_cached_entry(
    endpoint: str,
    user_id: int,
    currency: str,
    model: str,
) -> Optional[CachedInsightEntry]:
    """Return a cached entry with validity metadata, if any."""
    with _lock:
        return _store.get(_cache_key(endpoint, user_id, currency, model))


def set_cached_entry(
    endpoint: str,
    user_id: int,
    currency: str,
    model: str,
    value: BaseModel,
    *,
    snapshot_id: Optional[int],
    fingerprint: str,
) -> None:
    """Store a response and the portfolio snapshot state it reflects."""
    with _lock:
        _store[_cache_key(endpoint, user_id, currency, model)] = CachedInsightEntry(
            value=value,
            snapshot_id=snapshot_id,
            fingerprint=fingerprint,
        )


def get_daily_brief_entry(user_id: int, currency: str) -> Optional[CachedInsightEntry]:
    """Return the active daily brief cache entry for a user + currency."""
    return get_cached_entry("daily_brief", user_id, currency, _DAILY_BRIEF_SLOT)


def set_daily_brief_entry(
    user_id: int,
    currency: str,
    value: BaseModel,
    *,
    snapshot_id: Optional[int],
    fingerprint: str,
) -> None:
    """Overwrite the active daily brief cache for a user + currency."""
    set_cached_entry(
        "daily_brief",
        user_id,
        currency,
        _DAILY_BRIEF_SLOT,
        value,
        snapshot_id=snapshot_id,
        fingerprint=fingerprint,
    )


def clear_daily_brief_entry(user_id: int, currency: str) -> None:
    """Drop the active daily brief cache entry."""
    with _lock:
        _store.pop(_cache_key("daily_brief", user_id, currency.upper(), _DAILY_BRIEF_SLOT), None)


def get_news_insights_entry(
    user_id: int,
    currency: str,
    category_id: str,
) -> Optional[CachedInsightEntry]:
    """Return cached newsroom insights for a user, currency, and category."""
    return get_cached_entry("news_insights", user_id, currency, category_id)


def set_news_insights_entry(
    user_id: int,
    currency: str,
    category_id: str,
    value: BaseModel,
    *,
    fingerprint: str,
) -> None:
    """Store newsroom insights keyed by category."""
    set_cached_entry(
        "news_insights",
        user_id,
        currency,
        category_id,
        value,
        snapshot_id=None,
        fingerprint=fingerprint,
    )


def clear_news_insights_entry(user_id: int, currency: str, category_id: str) -> None:
    """Drop cached newsroom insights for one category."""
    clear_cached("news_insights", user_id, currency, category_id)


def clear_cached(
    endpoint: str,
    user_id: int,
    currency: str,
    model: str,
) -> None:
    """Drop one cache entry."""
    with _lock:
        _store.pop(_cache_key(endpoint, user_id, currency, model), None)


def clear_all() -> None:
    """Test helper — wipe the cache."""
    with _lock:
        _store.clear()


def clear_user_insights_cache(user_id: int) -> None:
    """Drop all in-memory AI insight cache entries for a user."""
    prefix = f":{user_id}:"
    with _lock:
        keys = [key for key in _store if prefix in key and key.startswith(("daily_brief:", "news_insights:"))]
        for key in keys:
            _store.pop(key, None)


def is_entry_valid(
    entry: CachedInsightEntry,
    *,
    snapshot_id: Optional[int],
    fingerprint: str,
) -> bool:
    """Cache is valid when it matches the latest snapshot and portfolio fingerprint."""
    if entry.snapshot_id != snapshot_id:
        return False
    return entry.fingerprint == fingerprint
