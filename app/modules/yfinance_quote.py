"""Shared yfinance pricing for ticker-based market modules."""

from __future__ import annotations

import logging
from abc import abstractmethod
from typing import Any, Dict, List, Optional

from app.modules.base import BaseAssetModule
from app.services.currency_codes import is_valid_currency_code
from app.services.yfinance_client import (
    QUOTE_CURRENCY_KEY,
    YFinanceClient,
    _resolve_yahoo_ticker,
    valuation_metadata,
)

logger = logging.getLogger(__name__)

YFINANCE_MODULE_TYPES = frozenset({"stock", "etf", "commodities"})


class YFinanceQuoteModule(BaseAssetModule):
    """Base class for assets priced via Yahoo Finance ticker symbols."""

    ticker_field: str = "ticker"
    ticker_label: str = "Ticker Symbol"
    quantity_label: str = "Shares"
    price_label: str = "Price Per Share"
    default_name: str = "Market Asset"

    @property
    def refresh_interval(self) -> int:
        return 60

    @property
    @abstractmethod
    def asset_type(self) -> str:
        pass

    def get_identifier_key(self, metadata: Dict[str, Any]) -> Optional[str]:
        ticker = str(metadata.get(self.ticker_field, "")).strip().upper()
        return ticker if ticker else None

    def get_input_schema(self) -> List[Dict[str, Any]]:
        return [
            {
                "field": self.ticker_field,
                "type": "string",
                "label": self.ticker_label,
                "group": "asset",
            },
            {
                "field": "quantity",
                "type": "number",
                "label": self.quantity_label,
                "group": "transaction",
            },
            {
                "field": "buy_price",
                "type": "number",
                "label": self.price_label,
                "group": "transaction",
            },
        ]

    def _quote_currency(self, metadata: Dict[str, Any]) -> Optional[str]:
        ccy = metadata.get(QUOTE_CURRENCY_KEY)
        return ccy.strip().upper() if is_valid_currency_code(str(ccy or "")) else None

    def _yahoo_symbol(self, metadata: Dict[str, Any]) -> str:
        raw = str(metadata.get(self.ticker_field, "")).strip()
        return _resolve_yahoo_ticker(raw, currency=self._quote_currency(metadata))

    @classmethod
    async def prefetch_prices(
        cls,
        tickers: List[str],
        *,
        quotes: Optional[List[tuple[str, Optional[str]]]] = None,
        currency: Optional[str] = None,
    ) -> None:
        """Batch-fetch prices before valuation loops."""
        await YFinanceClient.prefetch_last_prices(tickers, currency=currency, quotes=quotes)

    async def get_display_name(self, metadata: Dict[str, Any]) -> str:
        ticker = self._yahoo_symbol(metadata)
        if not ticker:
            return self.default_name
        return await YFinanceClient.get_display_name(ticker)

    async def resolve_native_currency(
        self,
        metadata: Dict[str, Any],
        *,
        purchase_currency: Optional[str] = None,
    ) -> str:
        meta = valuation_metadata(metadata, purchase_currency or self._quote_currency(metadata))
        ticker = self._yahoo_symbol(meta)
        if not ticker:
            return (purchase_currency or "USD").strip().upper()
        return await YFinanceClient.get_currency(ticker)

    async def _fetch_last_price(self, metadata: Dict[str, Any]) -> float:
        return await YFinanceClient.get_last_price(self._yahoo_symbol(metadata))

    async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
        ticker = self._yahoo_symbol(metadata)
        if not ticker:
            return 0.0
        try:
            return await self._fetch_last_price(metadata)
        except Exception as exc:
            logger.warning("Error fetching unit price for %s: %s", ticker, exc)
            return 0.0

    async def calculate_value(self, metadata: Dict[str, Any]) -> float:
        ticker = self._yahoo_symbol(metadata)
        quantity = float(metadata.get("quantity", 0.0))
        if not ticker:
            return 0.0
        try:
            price = await self._fetch_last_price(metadata)
            return price * quantity
        except Exception as exc:
            logger.warning("Error fetching price for %s: %s", ticker, exc)
            return 0.0


__all__ = ["YFinanceQuoteModule", "YFINANCE_MODULE_TYPES", "valuation_metadata"]
