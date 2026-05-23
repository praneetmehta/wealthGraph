"""Mutual fund positions — AMFI NAV (India) with optional Yahoo fallback (US)."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.modules.base import BaseAssetModule
from app.services.amfi_scheme_client import AmfiSchemeClient
from app.services.yfinance_client import YFinanceClient, sanitize_ticker

logger = logging.getLogger(__name__)


class MutualFundModule(BaseAssetModule):
    """Mutual fund holdings priced by AMFI scheme code (India) or Yahoo symbol (US)."""

    @property
    def asset_type(self) -> str:
        return "mutual_fund"

    @property
    def refresh_interval(self) -> int:
        return 300

    def get_identifier_key(self, metadata: Dict[str, Any]) -> Optional[str]:
        code = str(metadata.get("scheme_code") or "").strip()
        if code:
            return f"mf:{code}"
        ticker = str(metadata.get("ticker") or "").strip().upper()
        return ticker if ticker else None

    def get_input_schema(self) -> List[Dict[str, Any]]:
        return [
            {
                "field": "scheme_code",
                "type": "string",
                "label": "AMFI Scheme Code",
                "group": "asset",
                "required": False,
            },
            {
                "field": "scheme_name",
                "type": "string",
                "label": "Scheme Name",
                "group": "asset",
                "required": False,
            },
            {
                "field": "ticker",
                "type": "string",
                "label": "US Fund Symbol (optional)",
                "group": "asset",
                "required": False,
            },
            {
                "field": "quantity",
                "type": "number",
                "label": "Units",
                "group": "transaction",
            },
            {
                "field": "buy_price",
                "type": "number",
                "label": "NAV Per Unit",
                "group": "transaction",
            },
        ]

    def _scheme_code(self, metadata: Dict[str, Any]) -> str:
        return str(metadata.get("scheme_code") or "").strip()

    def _us_ticker(self, metadata: Dict[str, Any]) -> str:
        raw = str(metadata.get("ticker") or "").strip()
        return sanitize_ticker(raw) or raw.strip().upper()

    @classmethod
    async def prefetch_navs(cls, scheme_codes: List[str]) -> None:
        await AmfiSchemeClient.prefetch_latest_navs(scheme_codes)

    async def get_display_name(self, metadata: Dict[str, Any]) -> str:
        name = str(metadata.get("scheme_name") or "").strip()
        if name:
            return name
        code = self._scheme_code(metadata)
        if code:
            meta = await AmfiSchemeClient.get_scheme_meta(code)
            if meta and meta.get("scheme_name"):
                return str(meta["scheme_name"])
        ticker = self._us_ticker(metadata)
        if ticker:
            return await YFinanceClient.get_display_name(ticker)
        return self.asset_type.replace("_", " ").title()

    async def resolve_native_currency(self, metadata: Dict[str, Any]) -> str:
        if self._scheme_code(metadata):
            return "INR"
        ticker = self._us_ticker(metadata)
        if ticker:
            return await YFinanceClient.get_currency(ticker)
        return "INR"

    async def _fetch_unit_price(self, metadata: Dict[str, Any]) -> float:
        code = self._scheme_code(metadata)
        if code:
            nav = await AmfiSchemeClient.get_latest_nav(code)
            return nav if nav is not None else 0.0
        ticker = self._us_ticker(metadata)
        if ticker:
            try:
                return await YFinanceClient.get_last_price(ticker)
            except Exception as exc:
                logger.warning("Yahoo NAV fetch failed for US fund %s: %s", ticker, exc)
        return 0.0

    async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
        return await self._fetch_unit_price(metadata)

    async def calculate_value(self, metadata: Dict[str, Any]) -> float:
        quantity = float(metadata.get("quantity") or 0.0)
        if quantity <= 0:
            return 0.0
        price = await self._fetch_unit_price(metadata)
        return price * quantity

    async def get_historical_nav(self, metadata: Dict[str, Any], as_of) -> Optional[float]:
        """NAV on or before a date — AMFI for Indian schemes, Yahoo for US tickers."""
        from datetime import date

        if not isinstance(as_of, date):
            return None
        code = self._scheme_code(metadata)
        if code:
            return await AmfiSchemeClient.get_nav_on_or_before(code, as_of)
        ticker = self._us_ticker(metadata)
        if ticker:
            return await YFinanceClient.get_historical_close(ticker, as_of)
        return None
