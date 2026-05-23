from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseAssetModule(ABC):
    """
    Abstract Base Class for all WealthGraph asset modules.
    Each subclass represents a specific asset type (e.g., Stock, Crypto, Manual).
    """

    @property
    @abstractmethod
    def asset_type(self) -> str:
        """Returns a unique string identifier for the asset type."""
        pass

    @property
    def refresh_interval(self) -> int:
        """Refresh interval in seconds for live value updates. Override per module."""
        return 300  # 5 minutes default

    def get_identifier_key(self, metadata: Dict[str, Any]) -> Optional[str]:
        """
        Returns the unique identifier used to detect duplicate positions for
        aggregation (e.g., ticker symbol for stocks, coin_id for crypto).

        Returns None by default — meaning this module never aggregates;
        each submission always creates a new independent asset.
        Override in modules that have a natural deduplication key.
        """
        return None

    @abstractmethod
    def get_input_schema(self) -> List[Dict[str, Any]]:
        """
        Returns a list of JSON-serializable dictionaries defining the UI fields
        required to create an asset of this type.
        Example: [{"field": "ticker", "type": "string", "label": "Ticker Symbol"}]
        """
        pass

    async def get_display_name(self, metadata: Dict[str, Any]) -> str:
        """
        Returns a human-readable display name for the asset, auto-derived from
        its metadata.  Override in each module to provide a richer name (e.g.
        fetching the company name from a financial API for stocks).
        Falls back to the module's asset_type title-cased.
        """
        return metadata.get("name", "").strip() or self.asset_type.title()

    async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
        """Returns the price per unit in the asset's native currency.
        Default: calculate_value with quantity forced to 1.0."""
        test_meta = dict(metadata)
        test_meta["quantity"] = 1.0
        return await self.calculate_value(test_meta)

    async def resolve_native_currency(self, metadata: Dict[str, Any]) -> str:
        """Quote currency for this instrument. Override per module."""
        return "USD"

    @abstractmethod
    async def calculate_value(self, metadata: Dict[str, Any]) -> float:
        """
        Calculates the current market value of the asset based on the
        provided metadata.

        Args:
            metadata: A dictionary of asset-specific data (e. e.g., {'ticker': 'AAPL', 'quantity': 10})

        Returns:
            The current market value as a float.
        """
        pass
