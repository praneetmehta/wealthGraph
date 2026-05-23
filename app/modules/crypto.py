import logging
from app.modules.base import BaseAssetModule
from app.services.crypto_price_client import CryptoPriceClient
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class CryptoModule(BaseAssetModule):
    @property
    def asset_type(self) -> str:
        return "crypto"

    @property
    def refresh_interval(self) -> int:
        return 90

    def get_identifier_key(self, metadata: Dict[str, Any]) -> Optional[str]:
        """Coin ID (lowercased) is the deduplication key for crypto positions."""
        coin_id = metadata.get("coin_id", "").strip().lower()
        return coin_id if coin_id else None

    def get_input_schema(self) -> List[Dict[str, Any]]:
        return [
            {"field": "coin_id", "type": "string", "label": "Coin ID (e.g., bitcoin)", "group": "asset"},
            {"field": "quantity", "type": "number", "label": "Quantity", "group": "transaction"},
            {"field": "buy_price", "type": "number", "label": "Price Per Coin", "group": "transaction"},
        ]

    async def get_display_name(self, metadata: Dict[str, Any]) -> str:
        """Title-cases the coin_id as the display name (e.g. 'bitcoin' -> 'Bitcoin')."""
        coin_id = metadata.get("coin_id", "").strip()
        if not coin_id:
            return "Crypto Asset"
        return coin_id.replace("-", " ").title()

    async def resolve_native_currency(self, metadata: Dict[str, Any]) -> str:
        """Crypto spot prices are normalized to USD."""
        return "USD"

    @classmethod
    async def prefetch_prices(cls, coin_ids: List[str]) -> None:
        """Batch-fetch USD prices for all supplied coin ids."""
        await CryptoPriceClient.prefetch(coin_ids)

    async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
        coin_id = metadata.get("coin_id", "").strip().lower()
        if not coin_id:
            return 0.0

        price = await CryptoPriceClient.get_usd_price(coin_id)
        if price is None:
            logger.warning("No crypto price available for %s", coin_id)
            return 0.0
        return price

    async def calculate_value(self, metadata: Dict[str, Any]) -> float:
        coin_id = metadata.get("coin_id", "").strip().lower()
        quantity = float(metadata.get("quantity", 0.0))
        if not coin_id:
            return 0.0

        price = await CryptoPriceClient.get_usd_price(coin_id)
        if price is None:
            logger.warning("No crypto price available for %s", coin_id)
            return 0.0
        return price * quantity
