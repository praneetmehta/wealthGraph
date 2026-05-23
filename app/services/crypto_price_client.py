"""Reliable free crypto USD price fetcher with provider fallbacks."""

from __future__ import annotations

import json
import logging
import time
from typing import Dict, Iterable, List, Optional

import httpx

from app.constants.crypto_symbols import coin_id_to_symbol

logger = logging.getLogger(__name__)

_CACHE_TTL_SECONDS = 90
_BINANCE_URL = "https://api.binance.com/api/v3/ticker/price"
_CRYPTOCOMPARE_URL = "https://min-api.cryptocompare.com/data/pricemulti"
_COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
_PROVIDER_CHUNK = 40


class CryptoPriceClient:
    """Fetch USD prices for CoinGecko-style coin ids with layered fallbacks."""

    _cache: Dict[str, tuple[float, float]] = {}

    @classmethod
    def _now(cls) -> float:
        return time.monotonic()

    @classmethod
    def _is_fresh(cls, coin_id: str, now: float) -> bool:
        cached = cls._cache.get(coin_id)
        return cached is not None and (now - cached[1]) < _CACHE_TTL_SECONDS

    @classmethod
    def _store(cls, coin_id: str, price: float, now: float) -> None:
        if price > 0:
            cls._cache[coin_id] = (price, now)

    @classmethod
    def _stale_price(cls, coin_id: str) -> Optional[float]:
        cached = cls._cache.get(coin_id)
        return cached[0] if cached else None

    @classmethod
    async def prefetch(cls, coin_ids: Iterable[str]) -> None:
        """Batch-fetch prices for many coin ids into the shared cache."""
        now = cls._now()
        pending = [
            coin_id.strip().lower()
            for coin_id in coin_ids
            if coin_id and not cls._is_fresh(coin_id.strip().lower(), now)
        ]
        if not pending:
            return

        pending = list(dict.fromkeys(pending))
        resolved: Dict[str, str] = {}
        for coin_id in pending:
            symbol = coin_id_to_symbol(coin_id)
            if symbol:
                resolved[coin_id] = symbol

        still_missing = set(pending)
        async with httpx.AsyncClient(timeout=10.0) as client:
            still_missing = await cls._fetch_binance(client, resolved, still_missing, now)
            if still_missing:
                symbol_missing = {cid: resolved[cid] for cid in still_missing if cid in resolved}
                still_missing = await cls._fetch_cryptocompare(
                    client, symbol_missing, still_missing, now
                )
            if still_missing:
                await cls._fetch_coingecko(client, still_missing, now)

    @classmethod
    async def get_usd_price(cls, coin_id: str) -> Optional[float]:
        """Return a USD price for one coin id, using cache and provider fallbacks."""
        normalized = (coin_id or "").strip().lower()
        if not normalized:
            return None

        now = cls._now()
        if cls._is_fresh(normalized, now):
            return cls._cache[normalized][0]

        await cls.prefetch([normalized])
        if cls._is_fresh(normalized, cls._now()):
            return cls._cache[normalized][0]
        return cls._stale_price(normalized)

    @classmethod
    async def _fetch_binance(
        cls,
        client: httpx.AsyncClient,
        resolved: Dict[str, str],
        pending: set[str],
        now: float,
    ) -> set[str]:
        if not resolved:
            return pending

        symbol_to_coin_ids: Dict[str, List[str]] = {}
        for coin_id, symbol in resolved.items():
            symbol_to_coin_ids.setdefault(symbol, []).append(coin_id)

        remaining = set(pending)
        symbols = sorted(symbol_to_coin_ids)
        for chunk_start in range(0, len(symbols), _PROVIDER_CHUNK):
            chunk = symbols[chunk_start : chunk_start + _PROVIDER_CHUNK]
            binance_symbols = [f"{symbol}USDT" for symbol in chunk]
            payload = json.dumps(binance_symbols, separators=(",", ":"))
            try:
                response = await client.get(
                    _BINANCE_URL,
                    params={"symbols": payload},
                )
                response.raise_for_status()
                rows = response.json()
            except Exception as exc:
                logger.warning("Binance crypto price fetch failed: %s", exc)
                continue

            for row in rows:
                pair = str(row.get("symbol") or "")
                if not pair.endswith("USDT"):
                    continue
                symbol = pair[:-4]
                try:
                    price = float(row.get("price") or 0)
                except (TypeError, ValueError):
                    continue
                for coin_id in symbol_to_coin_ids.get(symbol, []):
                    cls._store(coin_id, price, now)
                    remaining.discard(coin_id)

        return remaining

    @classmethod
    async def _fetch_cryptocompare(
        cls,
        client: httpx.AsyncClient,
        resolved: Dict[str, str],
        pending: set[str],
        now: float,
    ) -> set[str]:
        if not resolved:
            return pending

        symbol_to_coin_ids: Dict[str, List[str]] = {}
        for coin_id, symbol in resolved.items():
            if coin_id in pending:
                symbol_to_coin_ids.setdefault(symbol, []).append(coin_id)

        remaining = set(pending)
        symbols = sorted(symbol_to_coin_ids)
        for chunk_start in range(0, len(symbols), _PROVIDER_CHUNK):
            chunk = symbols[chunk_start : chunk_start + _PROVIDER_CHUNK]
            try:
                response = await client.get(
                    _CRYPTOCOMPARE_URL,
                    params={"fsyms": ",".join(chunk), "tsyms": "USD"},
                )
                response.raise_for_status()
                data = response.json()
            except Exception as exc:
                logger.warning("CryptoCompare price fetch failed: %s", exc)
                continue

            for symbol in chunk:
                try:
                    price = float((data.get(symbol) or {}).get("USD") or 0)
                except (TypeError, ValueError):
                    continue
                for coin_id in symbol_to_coin_ids.get(symbol, []):
                    cls._store(coin_id, price, now)
                    remaining.discard(coin_id)

        return remaining

    @classmethod
    async def _fetch_coingecko(
        cls,
        client: httpx.AsyncClient,
        pending: Iterable[str],
        now: float,
    ) -> None:
        coin_ids = list(dict.fromkeys(coin_id.strip().lower() for coin_id in pending if coin_id))
        if not coin_ids:
            return

        for chunk_start in range(0, len(coin_ids), _PROVIDER_CHUNK):
            chunk = coin_ids[chunk_start : chunk_start + _PROVIDER_CHUNK]
            try:
                response = await client.get(
                    _COINGECKO_URL,
                    params={"ids": ",".join(chunk), "vs_currencies": "usd"},
                )
                response.raise_for_status()
                data = response.json()
            except Exception as exc:
                logger.warning("CoinGecko fallback price fetch failed: %s", exc)
                continue

            for coin_id in chunk:
                try:
                    price = float((data.get(coin_id) or {}).get("usd") or 0)
                except (TypeError, ValueError):
                    continue
                cls._store(coin_id, price, now)
