"""Historical benchmark prices for simulation mode."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from typing import Dict, Optional, Tuple

import yfinance as yf

logger = logging.getLogger(__name__)

BENCHMARKS: Dict[str, Dict[str, str]] = {
    "sp500": {"label": "S&P 500 (SPY)", "symbol": "SPY", "color": "#6eb5ff"},
    "btc": {"label": "Bitcoin", "symbol": "BTC-USD", "color": "#a87ec8"},
    "gold": {"label": "Gold", "symbol": "GLD", "color": "#d4af37"},
}

# (symbol, date_iso | "__latest__") -> close price
_price_cache: Dict[Tuple[str, str], float] = {}

# Wider lookback windows when a short fetch misses the target date.
_HIST_LOOKBACK_DAYS = (14, 60, 365, 1825)


def get_benchmark_config(benchmark_id: str) -> Dict[str, str]:
    key = benchmark_id.lower()
    if key not in BENCHMARKS:
        raise ValueError(f"Unknown benchmark: {benchmark_id}")
    return {"id": key, **BENCHMARKS[key]}


def _close_on_or_before(hist, on_date: date) -> Optional[float]:
    if hist.empty:
        return None
    filtered = hist[hist.index.date <= on_date]
    if filtered.empty:
        return None
    return float(filtered["Close"].iloc[-1])


def _fetch_historical_close(symbol: str, on_date: date) -> float:
    """Return the close on or before `on_date`. Never substitutes today's price."""
    ticker = yf.Ticker(symbol)
    for lookback in _HIST_LOOKBACK_DAYS:
        start = on_date - timedelta(days=lookback)
        end = on_date + timedelta(days=1)
        hist = ticker.history(start=start.isoformat(), end=end.isoformat(), auto_adjust=True)
        price = _close_on_or_before(hist, on_date)
        if price is not None and price > 0:
            return price

    logger.warning("No historical close for %s on or before %s", symbol, on_date)
    return 0.0


def _fetch_latest_close(symbol: str) -> float:
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period="5d", auto_adjust=True)
    if not hist.empty:
        return float(hist["Close"].iloc[-1])
    last = getattr(ticker.fast_info, "last_price", None)
    return float(last or 0.0)


async def get_benchmark_close_on_or_before(symbol: str, on_date: date) -> float:
    """Close price on or before `on_date` in the benchmark's quote currency."""
    cache_key = (symbol, on_date.isoformat())
    if cache_key in _price_cache:
        return _price_cache[cache_key]

    price = await asyncio.to_thread(_fetch_historical_close, symbol, on_date)
    if price > 0:
        _price_cache[cache_key] = price
    return price


async def get_benchmark_latest_close(symbol: str) -> float:
    cache_key = (symbol, "__latest__")
    if cache_key in _price_cache:
        return _price_cache[cache_key]

    price = await asyncio.to_thread(_fetch_latest_close, symbol)
    if price > 0:
        _price_cache[cache_key] = price
    return price


def tx_effective_date(timestamp: datetime, fx_date: Optional[date]) -> date:
    if fx_date:
        return fx_date
    if timestamp.tzinfo is None:
        return timestamp.date()
    return timestamp.astimezone().date()
