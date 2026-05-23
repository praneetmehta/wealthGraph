import logging
import time
from datetime import date, datetime
from typing import Dict, Optional, Tuple

import httpx

from app.db.config import settings
from app.services.currency_codes import is_valid_currency_code

logger = logging.getLogger(__name__)


class CurrencyConversionService:
    """FX rates via Frankfurter (free, no API key). Supports latest and historical dates."""

    def __init__(self, cache_ttl_seconds: int = 3600):
        self.default_currency = getattr(settings, "DEFAULT_CURRENCY", "USD")
        self.cache_ttl = cache_ttl_seconds
        self._latest_cache: Dict[Tuple[str, str], Tuple[float, float]] = {}
        self._historical_cache: Dict[Tuple[str, str, str], float] = {}
        self.api_base_url = "https://api.frankfurter.dev/v2"

    async def get_rate(self, from_currency: str, to_currency: str) -> float:
        """Latest rate: how many `to_currency` per 1 `from_currency`."""
        from_currency = from_currency.upper()
        to_currency = to_currency.upper()
        if from_currency == to_currency:
            return 1.0
        if not is_valid_currency_code(from_currency) or not is_valid_currency_code(to_currency):
            logger.warning(
                "Skipping FX lookup for invalid currency code(s): %s -> %s",
                from_currency,
                to_currency,
            )
            return 1.0

        cache_key = (from_currency, to_currency)
        cached_val = self._latest_cache.get(cache_key)
        if cached_val:
            rate, timestamp = cached_val
            if time.time() - timestamp < self.cache_ttl:
                return rate

        rate = await self._fetch_rate(from_currency, to_currency, on_date=None)
        self._latest_cache[cache_key] = (rate, time.time())
        return rate

    async def get_rate_on_date(
        self,
        from_currency: str,
        to_currency: str,
        on_date: date,
    ) -> Tuple[float, date]:
        """Historical rate on `on_date` (or last business day). Returns (rate, effective_date)."""
        from_currency = from_currency.upper()
        to_currency = to_currency.upper()
        if from_currency == to_currency:
            return 1.0, on_date
        if not is_valid_currency_code(from_currency) or not is_valid_currency_code(to_currency):
            logger.warning(
                "Skipping historical FX lookup for invalid currency code(s): %s -> %s",
                from_currency,
                to_currency,
            )
            return 1.0, on_date

        date_str = on_date.isoformat()
        cache_key = (from_currency, to_currency, date_str)
        if cache_key in self._historical_cache:
            return self._historical_cache[cache_key], on_date

        rate, effective = await self._fetch_rate_with_date(from_currency, to_currency, on_date)
        self._historical_cache[cache_key] = rate
        return rate, effective

    async def convert(self, amount: float, from_currency: str, to_currency: str) -> float:
        """Convert using the latest rate."""
        if from_currency.upper() == to_currency.upper():
            return amount
        rate = await self.get_rate(from_currency, to_currency)
        return amount * rate

    async def convert_on_date(
        self,
        amount: float,
        from_currency: str,
        to_currency: str,
        on_date: date,
    ) -> Tuple[float, float, date]:
        """
        Convert using the transaction-day rate.
        Returns (converted_amount, fx_rate, effective_date).
        """
        if from_currency.upper() == to_currency.upper():
            return amount, 1.0, on_date
        rate, effective = await self.get_rate_on_date(from_currency, to_currency, on_date)
        return amount * rate, rate, effective

    async def _fetch_rate(
        self,
        from_currency: str,
        to_currency: str,
        on_date: Optional[date],
    ) -> float:
        rate, _ = await self._fetch_rate_with_date(from_currency, to_currency, on_date)
        return rate

    async def _fetch_rate_with_date(
        self,
        from_currency: str,
        to_currency: str,
        on_date: Optional[date],
    ) -> Tuple[float, date]:
        try:
            url = f"{self.api_base_url}/rate/{from_currency}/{to_currency}"
            params = {}
            if on_date is not None:
                params["date"] = on_date.isoformat()

            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, params=params or None)
                response.raise_for_status()
                data = response.json()
                effective = datetime.strptime(data["date"], "%Y-%m-%d").date()
                return float(data["rate"]), effective
        except Exception:
            logger.exception(
                "Failed to fetch exchange rate from %s to %s on %s",
                from_currency,
                to_currency,
                on_date,
            )
            return 1.0, on_date or date.today()
