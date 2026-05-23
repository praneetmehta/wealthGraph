"""Resolve company/security names to Yahoo Finance ticker symbols."""

from __future__ import annotations

import re
from typing import Callable, Dict, Optional, Tuple

ProgressFn = Callable[[dict], None]

from app.services.yfinance_client import YFinanceClient
from app.services.csv_import_field_mappers import (
    is_likely_company_name,
    is_likely_date_or_timestamp,
    is_likely_ticker_symbol,
)

from app.services.yfinance_client import TICKER_RE
ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_NAME_CACHE: Dict[str, Tuple[str, str, float]] = {}


def _looks_like_ticker(value: str) -> bool:
    return is_likely_ticker_symbol(value)


def _looks_like_isin(value: str) -> bool:
    return bool(ISIN_RE.match((value or "").strip().upper()))


def _looks_like_company_name(value: str) -> bool:
    return is_likely_company_name(value)


def resolve_identifier_from_cache(value: str) -> Optional[Tuple[str, str, str, float]]:
    """Return a cached Yahoo lookup without making a network call."""
    raw = (value or "").strip()
    if not raw:
        return None
    cached = _NAME_CACHE.get(raw.lower())
    if not cached:
        return None
    symbol, name, confidence = cached
    return symbol, name, "resolved_name", confidence


async def _search_ticker(query: str) -> Optional[Tuple[str, str, float]]:
    """Search Yahoo Finance and return (ticker, display_name, confidence)."""
    query = (query or "").strip()
    if not query:
        return None

    cached = _NAME_CACHE.get(query.lower())
    if cached:
        return cached

    try:
        results = await YFinanceClient.search_quotes(query, max_results=8)
    except Exception:
        return None

    if not results:
        return None

    query_lower = query.lower()
    best: Optional[Tuple[str, str, float]] = None
    for item in results:
        symbol = str(item.get("symbol") or "").strip().upper()
        name = str(item.get("shortname") or item.get("longname") or symbol).strip()
        if not symbol:
            continue

        confidence = 0.72
        name_lower = name.lower()
        if name_lower == query_lower:
            confidence = 0.96
        elif query_lower in name_lower or name_lower in query_lower:
            confidence = 0.88
        elif symbol.lower() == query_lower.replace(" ", ""):
            confidence = 0.9

        quote_type = str(item.get("quoteType") or "").upper()
        if quote_type in {"EQUITY", "ETF"}:
            confidence += 0.02

        candidate = (symbol, name, min(confidence, 0.99))
        if best is None or candidate[2] > best[2]:
            best = candidate

    if best:
        _NAME_CACHE[query.lower()] = best
    return best


def resolve_identifier_local(
    value: str,
    *,
    module_type_hint: Optional[str] = None,
) -> Tuple[str, str, str, float]:
    """Fast local resolution — no Yahoo Finance calls."""
    raw = (value or "").strip()
    if not raw:
        return "", "", "raw", 0.0

    if module_type_hint == "crypto" or (raw.islower() and "-" in raw):
        coin = raw.lower().replace(" ", "-")
        return coin, raw.title(), "coin_id", 0.85

    upper = raw.upper()
    if _looks_like_isin(raw):
        return upper, upper, "isin_pending", 0.0
    if _looks_like_ticker(raw):
        return upper, upper, "ticker", 0.98
    if _looks_like_company_name(raw):
        return "", raw, "unresolved_name", 0.0
    return upper, raw, "raw", 0.45


async def _resolve_with_external(
    value: str,
    *,
    module_type_hint: Optional[str] = None,
) -> Tuple[str, str, str, float]:
    raw = (value or "").strip()
    if not raw:
        return "", "", "raw", 0.0

    if module_type_hint == "crypto" or (raw.islower() and "-" in raw):
        coin = raw.lower().replace(" ", "-")
        return coin, raw.title(), "coin_id", 0.85

    upper = raw.upper()
    if _looks_like_isin(raw):
        found = await _search_ticker(upper)
        if found:
            symbol, name, confidence = found
            return symbol, name, "resolved_isin", confidence
        return "", raw, "isin_unresolved", 0.35

    if _looks_like_ticker(raw):
        return upper, upper, "ticker", 0.98

    if _looks_like_company_name(raw):
        found = await _search_ticker(raw)
        if found:
            symbol, name, confidence = found
            return symbol, name, "resolved_name", confidence

    return upper, raw, "raw", 0.45


async def resolve_security_identifier(
    value: str,
    *,
    module_type_hint: Optional[str] = None,
) -> Tuple[str, str, str, float]:
    """Resolve with optional Yahoo Finance lookup for ISINs and company names."""
    raw = (value or "").strip()
    if not raw:
        return "", "", "raw", 0.0
    local = resolve_identifier_local(value, module_type_hint=module_type_hint)
    if local[2] not in ("isin_pending", "unresolved_name"):
        return local
    return await _resolve_with_external(value, module_type_hint=module_type_hint)


def needs_external_resolution(value: str) -> bool:
    """True when this cell value requires a Yahoo Finance lookup."""
    raw = (value or "").strip()
    if not raw or is_likely_date_or_timestamp(raw):
        return False
    if _looks_like_ticker(raw):
        return False
    return _looks_like_isin(raw) or _looks_like_company_name(raw)


def _progress_label(value: str) -> str:
    """Short human label for progress events."""
    raw = (value or "").strip()
    if _looks_like_isin(raw):
        return raw
    if len(raw) > 36:
        return f"{raw[:33]}…"
    return raw


async def prefetch_security_identifiers(
    values: list[str],
    *,
    on_progress: Optional[ProgressFn] = None,
) -> None:
    """Warm the name-resolution cache for ISINs and company names only."""
    seen: set[str] = set()
    pending: list[str] = []
    for value in values:
        key = (value or "").strip()
        if not key or key.lower() in seen:
            continue
        seen.add(key.lower())
        if not needs_external_resolution(key):
            continue
        pending.append(key)

    total = len(pending)
    for index, key in enumerate(pending, start=1):
        label = _progress_label(key)
        if on_progress:
            on_progress({
                "type": "progress",
                "phase": "resolving",
                "progress": 20 + int(58 * (index - 1) / max(total, 1)),
                "message": f"Looking up {label}… ({index}/{total})",
                "current": index,
                "total": total,
                "lookup_label": label,
            })
        identifier, display, _source, _confidence = await resolve_security_identifier(key)
        if on_progress:
            if identifier:
                message = f"Resolved {display or label} → {identifier}"
            else:
                message = f"No ticker match for {label} ({index}/{total})"
            on_progress({
                "type": "progress",
                "phase": "resolving",
                "progress": 20 + int(58 * index / max(total, 1)),
                "message": message,
                "current": index,
                "total": total,
                "lookup_label": label,
                "resolved_label": display or label,
                "resolved_ticker": identifier or None,
            })
