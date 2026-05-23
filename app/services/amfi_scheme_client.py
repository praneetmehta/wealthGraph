"""AMFI mutual fund NAV access via mfapi.in (India)."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

MFAPI_BASE = "https://api.mfapi.in/mf"
REQUEST_TIMEOUT = 20.0
MIN_REQUEST_INTERVAL_SECONDS = 0.2
NAV_CACHE_TTL_SECONDS = 300
SEARCH_CACHE_TTL_SECONDS = 3600

_NAV_CACHE: Dict[str, Tuple[float, float]] = {}
_SEARCH_CACHE: Dict[str, Tuple[List[Dict[str, Any]], float]] = {}
_META_CACHE: Dict[str, Tuple[Dict[str, Any], float]] = {}

_lock = asyncio.Lock()
_last_request_at: float = 0.0


def _fresh(cache: Dict[str, Tuple[Any, float]], key: str, ttl: float) -> Optional[Any]:
    entry = cache.get(key)
    if not entry:
        return None
    value, fetched_at = entry
    if (time.monotonic() - fetched_at) >= ttl:
        return None
    return value


def _store(cache: Dict[str, Tuple[Any, float]], key: str, value: Any) -> None:
    cache[key] = (value, time.monotonic())


def _parse_nav_date(raw: str) -> Optional[date]:
    text = (raw or "").strip()
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


class AmfiSchemeClient:
    """Fetch Indian mutual fund scheme metadata and NAV from mfapi.in."""

    @classmethod
    async def _throttle(cls) -> None:
        global _last_request_at
        async with _lock:
            now = time.monotonic()
            wait_for = MIN_REQUEST_INTERVAL_SECONDS - (now - _last_request_at)
            if wait_for > 0:
                await asyncio.sleep(wait_for)
            _last_request_at = time.monotonic()

    @classmethod
    async def _get_json(cls, url: str) -> Any:
        await cls._throttle()
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()

    @classmethod
    async def search_schemes(cls, query: str, *, limit: int = 12) -> List[Dict[str, Any]]:
        """Search schemes by name. Returns dicts with schemeCode and schemeName."""
        q = (query or "").strip()
        if not q:
            return []
        cache_key = q.lower()
        cached = _fresh(_SEARCH_CACHE, cache_key, SEARCH_CACHE_TTL_SECONDS)
        if cached is not None:
            return cached[:limit]

        try:
            payload = await cls._get_json(f"{MFAPI_BASE}/search?q={quote(q)}")
        except Exception as exc:
            logger.warning("AMFI search failed for %r: %s", q, exc)
            return []

        results: List[Dict[str, Any]] = []
        if isinstance(payload, list):
            for item in payload:
                code = item.get("schemeCode")
                name = item.get("schemeName")
                if code is None or not name:
                    continue
                results.append({
                    "scheme_code": str(code),
                    "scheme_name": str(name).strip(),
                })
        _store(_SEARCH_CACHE, cache_key, results)
        return results[:limit]

    @classmethod
    async def get_scheme_meta(cls, scheme_code: str) -> Optional[Dict[str, Any]]:
        code = str(scheme_code or "").strip()
        if not code:
            return None
        cached = _fresh(_META_CACHE, code, SEARCH_CACHE_TTL_SECONDS)
        if cached is not None:
            return cached

        try:
            payload = await cls._get_json(f"{MFAPI_BASE}/{code}/latest")
        except Exception as exc:
            logger.warning("AMFI meta fetch failed for %s: %s", code, exc)
            return None

        meta = payload.get("meta") if isinstance(payload, dict) else None
        if not isinstance(meta, dict):
            return None
        normalized = {
            "scheme_code": str(meta.get("scheme_code") or code),
            "scheme_name": str(meta.get("scheme_name") or "").strip(),
            "fund_house": str(meta.get("fund_house") or "").strip(),
            "scheme_category": str(meta.get("scheme_category") or "").strip(),
        }
        _store(_META_CACHE, code, normalized)
        return normalized

    @classmethod
    async def get_latest_nav(cls, scheme_code: str) -> Optional[float]:
        code = str(scheme_code or "").strip()
        if not code:
            return None
        cached = _fresh(_NAV_CACHE, code, NAV_CACHE_TTL_SECONDS)
        if cached is not None:
            return cached

        try:
            payload = await cls._get_json(f"{MFAPI_BASE}/{code}/latest")
        except Exception as exc:
            logger.warning("AMFI NAV fetch failed for %s: %s", code, exc)
            return None

        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, list) or not data:
            return None
        nav_raw = data[0].get("nav")
        try:
            nav = float(nav_raw)
        except (TypeError, ValueError):
            return None
        _store(_NAV_CACHE, code, nav)
        return nav

    @classmethod
    async def prefetch_latest_navs(cls, scheme_codes: List[str]) -> None:
        codes = sorted({str(c).strip() for c in scheme_codes if str(c).strip()})
        for code in codes:
            await cls.get_latest_nav(code)

    @classmethod
    async def get_nav_on_or_before(cls, scheme_code: str, as_of: date) -> Optional[float]:
        code = str(scheme_code or "").strip()
        if not code:
            return None
        start = as_of - timedelta(days=21)
        start_s = start.strftime("%Y-%m-%d")
        end_s = as_of.strftime("%Y-%m-%d")
        try:
            payload = await cls._get_json(
                f"{MFAPI_BASE}/{code}?startDate={start_s}&endDate={end_s}",
            )
        except Exception as exc:
            logger.warning("AMFI historical NAV failed for %s @ %s: %s", code, as_of, exc)
            return None

        rows = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            return None

        best_date: Optional[date] = None
        best_nav: Optional[float] = None
        for row in rows:
            row_date = _parse_nav_date(str(row.get("date") or ""))
            if row_date is None or row_date > as_of:
                continue
            try:
                nav = float(row.get("nav"))
            except (TypeError, ValueError):
                continue
            if best_date is None or row_date >= best_date:
                best_date = row_date
                best_nav = nav
        return best_nav
