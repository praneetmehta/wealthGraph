"""Rate-limited, cached access to Yahoo Finance."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

T = TypeVar("T")

# ---------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------

MIN_REQUEST_INTERVAL_SECONDS = 0.35
BATCH_CHUNK_SIZE = 20
PRICE_CACHE_TTL_SECONDS = 300       # 5 min — keeps prices hot across an import session
METADATA_CACHE_TTL_SECONDS = 3600   # 1 h — display names / currencies don't change often

# NSE tickers can be ~20 chars + an exchange suffix (.NS / .BO).
MAX_YAHOO_SYMBOL_LEN = 24
TICKER_RE = re.compile(r"^[A-Z0-9.\-]{1,%d}$" % MAX_YAHOO_SYMBOL_LEN)

# Historical close: try successively wider windows before giving up.
_HIST_LOOKBACK_DAYS = (14, 60, 365)

# Extension point — map trade currency → Yahoo exchange suffix when the ticker
# has no suffix already.  Add entries here to support more markets.
_CURRENCY_TO_EXCHANGE_SUFFIX: Dict[str, str] = {
    "INR": ".NS",   # NSE India
}

QUOTE_CURRENCY_KEY = "_quote_currency"


# ---------------------------------------------------------------------------
# Generic time-aware cache
# ---------------------------------------------------------------------------

@dataclass
class _Cache:
    """Simple time-aware in-memory cache with per-entry TTL."""

    _store: Dict[str, Tuple[Any, float]] = field(default_factory=dict)

    def get(self, key: str, ttl: float) -> Optional[Any]:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, fetched_at = entry
        if (time.monotonic() - fetched_at) >= ttl:
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (value, time.monotonic())

    def get_stale(self, key: str) -> Optional[Any]:
        """Return a cached value regardless of TTL — used as fallback on errors."""
        entry = self._store.get(key)
        return entry[0] if entry else None


# ---------------------------------------------------------------------------
# Module-level helpers — pure functions, no I/O
# ---------------------------------------------------------------------------

def sanitize_ticker(ticker: str) -> Optional[str]:
    """Normalize a ticker symbol and reject obvious bad values.

    Returns the uppercase cleaned symbol, or ``None`` if the input is invalid.
    """
    value = (ticker or "").strip().upper()
    if not value:
        return None

    if not TICKER_RE.match(value):
        logger.debug("Rejected ticker symbol (format): %s", value)
        return None

    # Reject pure numerics (quantity / price accidentally in ticker column).
    cleaned = value.replace(",", "")
    if re.match(r"^-?\d+(\.\d+)?$", cleaned):
        logger.debug("Rejected numeric value as ticker: %s", value)
        return None

    if not any(ch.isalpha() for ch in value):
        logger.debug("Rejected symbol without letters as ticker: %s", value)
        return None

    return value


def resolve_yahoo_symbol(symbol: str, *, currency: Optional[str] = None) -> Optional[str]:
    """Return the best Yahoo Finance symbol for ``symbol``.

    * If the symbol already carries an exchange suffix (a ``.`` is present) it
      is returned as-is after sanitization.
    * Otherwise an exchange suffix is appended when the trade ``currency``
      maps to a known exchange (e.g. ``INR`` → ``.NS``).
    * Returns ``None`` if the symbol fails basic validation.

    This is the single authoritative resolver used everywhere in the codebase.
    """
    cleaned = sanitize_ticker(symbol)
    if not cleaned:
        return None
    if "." in cleaned:
        return cleaned
    suffix = _CURRENCY_TO_EXCHANGE_SUFFIX.get((currency or "").strip().upper())
    return f"{cleaned}{suffix}" if suffix else cleaned


def _is_rate_limit_error(exc: BaseException) -> bool:
    if exc.__class__.__name__ == "YFRateLimitError":
        return True
    msg = str(exc)
    return "Too Many Requests" in msg or "Rate limited" in msg


def _ts_to_utc_datetime(ts: Any) -> datetime:
    """Coerce a pandas Timestamp or ISO string to an aware UTC datetime."""
    dt = ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else datetime.fromisoformat(str(ts))
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


# ---------------------------------------------------------------------------
# Public qualifier helpers (used by asset modules + import service)
# ---------------------------------------------------------------------------

def valuation_metadata(metadata: Dict[str, Any], native_currency: Optional[str]) -> Dict[str, Any]:
    """Attach native quote currency so Yahoo lookups can infer exchange suffixes."""
    from app.services.currency_codes import is_valid_currency_code

    meta = dict(metadata or {})
    if is_valid_currency_code(native_currency or ""):
        meta[QUOTE_CURRENCY_KEY] = str(native_currency).strip().upper()
    return meta


def qualify_yfinance_symbol(symbol: str, currency: Optional[str] = None) -> Optional[str]:
    """Return the Yahoo symbol to store on an asset — delegates to ``resolve_yahoo_symbol``."""
    return resolve_yahoo_symbol(symbol, currency=currency)


def qualify_yfinance_metadata(metadata: Dict[str, Any], currency: Optional[str]) -> Dict[str, Any]:
    """Return metadata with the Yahoo-qualified ticker persisted for later fetches."""
    from app.services.currency_codes import is_valid_currency_code

    meta = dict(metadata)
    if not is_valid_currency_code(currency or ""):
        return meta
    raw = str(meta.get("ticker") or "").strip()
    if not raw:
        return meta
    qualified = qualify_yfinance_symbol(raw, currency=currency)
    if qualified:
        meta["ticker"] = qualified
    return meta


def collect_yahoo_quotes(pairs: List[Tuple[str, Optional[str]]]) -> List[str]:
    """Return sorted unique Yahoo symbols for a list of (raw_symbol, currency) pairs."""
    return sorted({
        sym
        for raw, currency in pairs
        if (sym := resolve_yahoo_symbol(raw, currency=currency))
    })


def collect_yahoo_quotes_from_assets(assets: List[Any]) -> List[str]:
    """Build Yahoo quote symbols from portfolio assets (applies INR → .NS, etc.)."""
    from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES
    from app.services.currency_codes import is_valid_currency_code

    pairs: List[Tuple[str, Optional[str]]] = []
    for asset in assets:
        if asset.module_type not in YFINANCE_MODULE_TYPES:
            continue
        meta = asset.asset_metadata or {}
        raw = str(meta.get("ticker") or asset.identifier_key or "").strip()
        if not raw:
            continue
        currency = asset.currency if is_valid_currency_code(asset.currency) else None
        pairs.append((raw, currency))
    return collect_yahoo_quotes(pairs)


# ---------------------------------------------------------------------------
# Back-compat shims — old names kept for callers outside this module
# ---------------------------------------------------------------------------

def preferred_yahoo_ticker(symbol: str, *, currency: Optional[str] = None) -> Optional[str]:
    """Alias for ``resolve_yahoo_symbol`` kept for backward compatibility."""
    return resolve_yahoo_symbol(symbol, currency=currency)


def _resolve_yahoo_ticker(symbol: str, *, currency: Optional[str] = None) -> str:
    """Alias for ``resolve_yahoo_symbol`` returning ``""`` instead of ``None``."""
    return resolve_yahoo_symbol(symbol, currency=currency) or ""


# ---------------------------------------------------------------------------
# YFinanceClient
# ---------------------------------------------------------------------------

class YFinanceClient:
    """Serialized, cached Yahoo Finance client.

    All public async methods share a single throttle lock so that concurrent
    callers never hammer the Yahoo API simultaneously.
    """

    _lock = asyncio.Lock()
    _last_request_at: float = 0.0

    _price_cache: _Cache = _Cache()
    _currency_cache: _Cache = _Cache()
    _display_name_cache: _Cache = _Cache()

    # ------------------------------------------------------------------
    # Core async infrastructure
    # ------------------------------------------------------------------

    @classmethod
    async def _throttle(cls) -> None:
        async with cls._lock:
            now = time.monotonic()
            wait = MIN_REQUEST_INTERVAL_SECONDS - (now - cls._last_request_at)
            if wait > 0:
                await asyncio.sleep(wait)
            cls._last_request_at = time.monotonic()

    @classmethod
    async def run_sync(cls, fn: Callable[[], T], *, retries: int = 3) -> T:
        """Run a blocking yfinance call off-thread with throttling and 429 retry."""
        for attempt in range(retries):
            await cls._throttle()
            try:
                return await asyncio.to_thread(fn)
            except Exception as exc:
                if not _is_rate_limit_error(exc) or attempt == retries - 1:
                    raise
                backoff = min(8.0, 2 ** attempt)
                logger.warning("Yahoo Finance rate limited; backing off %.1fs", backoff)
                await asyncio.sleep(backoff)
        raise RuntimeError("unreachable")  # loop always raises before here

    # ------------------------------------------------------------------
    # Price fetching
    # ------------------------------------------------------------------

    @staticmethod
    def _to_scalar_float(value: Any) -> Optional[float]:
        """Coerce a scalar, Series, or single-column frame to float."""
        while isinstance(value, pd.Series):
            if value.empty:
                return None
            value = value.iloc[-1]
        if isinstance(value, pd.DataFrame):
            if value.empty:
                return None
            value = value.to_numpy().ravel()[-1]
        try:
            result = float(value)
        except (TypeError, ValueError):
            return None
        return None if result != result else result  # NaN guard

    @classmethod
    def _last_close_from_hist(cls, hist: Any) -> Optional[float]:
        """Extract the most-recent close from a history DataFrame."""
        if hist is None or getattr(hist, "empty", True):
            return None
        close = hist["Close"].dropna()
        return cls._to_scalar_float(close.iloc[-1]) if not close.empty else None

    @classmethod
    def _close_on_or_before_from_hist(cls, hist: Any, on_date: date) -> Optional[float]:
        """Return the last close on or before ``on_date`` from a history frame."""
        if hist is None or getattr(hist, "empty", True):
            return None
        index = hist.index
        ts = pd.Timestamp(on_date)
        if getattr(index, "tz", None) is not None:
            ts = ts.tz_localize(index.tz)
        filtered = hist[index.normalize() <= ts.normalize()]
        if filtered.empty:
            return None
        close = filtered["Close"].dropna()
        return cls._to_scalar_float(close.iloc[-1]) if not close.empty else None

    @classmethod
    def _parse_download_prices(cls, data: Any, tickers: List[str]) -> Dict[str, float]:
        """Extract per-ticker last-close from a ``yf.download`` result."""
        prices: Dict[str, float] = {}
        if data is None or getattr(data, "empty", True):
            return prices

        if len(tickers) == 1:
            price = cls._to_scalar_float(data["Close"].dropna().iloc[-1] if not data["Close"].dropna().empty else None)
            if price is not None and price > 0:
                prices[tickers[0]] = price
            return prices

        for ticker in tickers:
            try:
                if hasattr(data.columns, "get_level_values") and ticker in data.columns.get_level_values(0):
                    price = cls._last_close_from_hist(data[ticker])
                    if price is not None and price > 0:
                        prices[ticker] = price
            except Exception:
                logger.debug("Could not parse download price for %s", ticker, exc_info=True)
        return prices

    @classmethod
    def _fetch_last_price_sync(cls, ticker: str) -> Optional[float]:
        """Single-ticker price via history (avoids quoteSummary .info 404 noise)."""
        try:
            hist = yf.Ticker(ticker).history(period="5d", interval="1d", auto_adjust=True)
            return cls._last_close_from_hist(hist)
        except Exception:
            logger.debug("history fetch failed for %s", ticker, exc_info=True)
            return None

    @classmethod
    def _download_chunk_sync(cls, tickers: List[str]) -> Dict[str, float]:
        """Bulk-download latest prices for a chunk; falls back per-ticker on failures."""
        if len(tickers) == 1:
            price = cls._fetch_last_price_sync(tickers[0])
            return {tickers[0]: price} if price and price > 0 else {}

        prices: Dict[str, float] = {}
        try:
            data = yf.download(
                tickers=" ".join(tickers),
                period="5d",
                interval="1d",
                group_by="ticker",
                threads=False,
                progress=False,
                auto_adjust=True,
            )
            prices.update(cls._parse_download_prices(data, tickers))
        except Exception:
            logger.warning("Batch yfinance download failed for chunk %s", tickers, exc_info=True)

        # Per-ticker fallback for anything the batch missed.
        for ticker in tickers:
            if prices.get(ticker, 0) > 0:
                continue
            try:
                price = cls._fetch_last_price_sync(ticker)
                if price and price > 0:
                    prices[ticker] = price
                else:
                    logger.debug("No Yahoo Finance price available for %s", ticker)
            except Exception:
                logger.warning("Failed to fetch price for %s", ticker, exc_info=True)

        return prices

    @classmethod
    async def _fetch_price_chunk(cls, tickers: List[str]) -> None:
        try:
            prices = await cls.run_sync(lambda: cls._download_chunk_sync(tickers))
        except Exception:
            logger.exception("Unexpected yfinance chunk failure for %s", tickers)
            prices = {}
        for ticker, price in prices.items():
            if price > 0:
                cls._price_cache.set(ticker, price)

    @classmethod
    async def prefetch_last_prices(
        cls,
        tickers: List[str],
        *,
        currency: Optional[str] = None,
        quotes: Optional[List[Tuple[str, Optional[str]]]] = None,
    ) -> None:
        """Batch-prefetch latest prices into the cache with minimal HTTP calls."""
        if quotes is not None:
            normalized = collect_yahoo_quotes(quotes)
        else:
            normalized = collect_yahoo_quotes([(t, currency) for t in tickers])

        missing = [t for t in normalized if cls._price_cache.get(t, PRICE_CACHE_TTL_SECONDS) is None]
        if not missing:
            return

        for start in range(0, len(missing), BATCH_CHUNK_SIZE):
            await cls._fetch_price_chunk(missing[start : start + BATCH_CHUNK_SIZE])

    @classmethod
    async def get_last_price(cls, ticker: str, *, currency: Optional[str] = None) -> float:
        """Return the latest market price, or ``0.0`` if unavailable."""
        ticker = _resolve_yahoo_ticker(ticker, currency=currency)
        if not ticker:
            return 0.0

        cached = cls._price_cache.get(ticker, PRICE_CACHE_TTL_SECONDS)
        if cached is not None:
            return float(cached)

        await cls.prefetch_last_prices([ticker], currency=currency)
        cached = cls._price_cache.get(ticker, PRICE_CACHE_TTL_SECONDS)
        if cached is not None:
            return float(cached)

        try:
            price = await cls.run_sync(lambda: cls._fetch_last_price_sync(ticker) or 0.0)
            if price > 0:
                cls._price_cache.set(ticker, price)
            return price
        except Exception as exc:
            logger.warning("Error fetching price for %s: %s", ticker, exc)
            stale = cls._price_cache.get_stale(ticker)
            return float(stale) if stale is not None else 0.0

    # ------------------------------------------------------------------
    # Metadata (currency + display name) — generic cached .info lookup
    # ------------------------------------------------------------------

    @classmethod
    async def _fetch_info_field(
        cls,
        ticker: str,
        cache: _Cache,
        fields: Tuple[str, ...],
        default: str,
    ) -> str:
        """Resolve ``ticker``, check ``cache``, fetch ``.info[fields[0]]``, store result."""
        ticker = _resolve_yahoo_ticker(ticker)
        if not ticker:
            return default

        cached = cache.get(ticker, METADATA_CACHE_TTL_SECONDS)
        if cached:
            return str(cached)

        def _fetch() -> str:
            info = yf.Ticker(ticker).info
            for key in fields:
                val = info.get(key)
                if val:
                    return str(val).upper() if key == "currency" else str(val)
            return default

        try:
            value = await cls.run_sync(_fetch)
            cache.set(ticker, value)
            return value
        except Exception:
            return default

    @classmethod
    async def get_currency(cls, ticker: str, *, currency: Optional[str] = None) -> str:
        ticker = _resolve_yahoo_ticker(ticker, currency=currency)
        return await cls._fetch_info_field(
            ticker,
            cls._currency_cache,
            ("currency", "financialCurrency"),
            "USD",
        )

    @classmethod
    async def get_display_name(cls, ticker: str, *, currency: Optional[str] = None) -> str:
        ticker = _resolve_yahoo_ticker(ticker, currency=currency)
        return await cls._fetch_info_field(
            ticker,
            cls._display_name_cache,
            ("shortName", "longName"),
            ticker or "Market Asset",
        )

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    @classmethod
    async def search_quotes(cls, query: str, *, max_results: int = 6) -> List[dict]:
        query = (query or "").strip()
        if not query:
            return []
        try:
            return await cls.run_sync(
                lambda: list(yf.Search(query, max_results=max_results).quotes or [])
            )
        except Exception:
            logger.exception("Yahoo Finance search failed for %r", query)
            return []

    # ------------------------------------------------------------------
    # Stock splits
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_split_series(splits: Any) -> List[Tuple[datetime, float]]:
        """Convert a pandas Series of split ratios to sorted (UTC datetime, ratio) pairs."""
        if splits is None or getattr(splits, "empty", True):
            return []
        events = []
        for ts, ratio in splits.items():
            if ratio is None or float(ratio) <= 0:
                continue
            events.append((_ts_to_utc_datetime(ts), float(ratio)))
        events.sort(key=lambda e: e[0])
        return events

    @classmethod
    def _fetch_splits_sync(cls, ticker: str) -> List[Tuple[datetime, float]]:
        """Try ``Ticker.splits`` first; fall back to history actions column."""
        try:
            events = cls._parse_split_series(yf.Ticker(ticker).splits)
            if events:
                return events
        except AttributeError:
            pass

        # History fallback — yfinance sometimes omits .splits on older versions.
        try:
            hist = yf.Ticker(ticker).history(period="max", actions=True)
            if hist is not None and not hist.empty and "Stock Splits" in hist.columns:
                split_rows = hist[hist["Stock Splits"] > 0]["Stock Splits"]
                return cls._parse_split_series(split_rows)
        except Exception:
            pass

        return []

    @classmethod
    async def get_stock_splits(
        cls,
        ticker: str,
        *,
        currency: Optional[str] = None,
    ) -> List[Tuple[datetime, float]]:
        """Return sorted ``(effective_at UTC, multiplier)`` split events for a ticker."""
        ticker = _resolve_yahoo_ticker(ticker, currency=currency)
        if not ticker:
            return []
        try:
            return await cls.run_sync(lambda: cls._fetch_splits_sync(ticker))
        except Exception:
            logger.warning("Yahoo Finance splits fetch failed for %r", ticker, exc_info=True)
            return []

    # ------------------------------------------------------------------
    # Historical close
    # ------------------------------------------------------------------

    @classmethod
    async def get_historical_close(
        cls,
        ticker: str,
        as_of: date,
        *,
        currency: Optional[str] = None,
    ) -> Optional[float]:
        """Return the closing price on or before ``as_of``."""
        ticker = _resolve_yahoo_ticker(ticker, currency=currency)
        if not ticker:
            return None

        def _fetch() -> Optional[float]:
            ticker_obj = yf.Ticker(ticker)
            for lookback in _HIST_LOOKBACK_DAYS:
                start = as_of - timedelta(days=lookback)
                end = as_of + timedelta(days=1)
                hist = ticker_obj.history(
                    start=start.isoformat(),
                    end=end.isoformat(),
                    auto_adjust=False,
                )
                price = cls._close_on_or_before_from_hist(hist, as_of)
                if price is not None and price > 0:
                    return price
            return None

        try:
            return await cls.run_sync(_fetch)
        except Exception:
            logger.exception("Historical price fetch failed for %s on %s", ticker, as_of)
            return None
