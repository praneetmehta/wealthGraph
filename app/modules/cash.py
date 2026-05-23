from typing import Any, Dict, List, Optional

from app.modules.base import BaseAssetModule


class CashModule(BaseAssetModule):
    """Bank accounts, savings, and currency holdings."""

    @property
    def asset_type(self) -> str:
        return "cash"

    @property
    def refresh_interval(self) -> int:
        return 0

    def get_identifier_key(self, metadata: Dict[str, Any]) -> Optional[str]:
        """Aggregate deposits into the same account by normalized name."""
        name = str(metadata.get("name", "")).strip().lower()
        return name or None

    def get_input_schema(self) -> List[Dict[str, Any]]:
        return [
            {"field": "name", "type": "string", "label": "Account Name", "group": "asset"},
            {"field": "balance", "type": "number", "label": "Current Value", "group": "transaction"},
        ]

    async def get_display_name(self, metadata: Dict[str, Any]) -> str:
        return str(metadata.get("name", "")).strip() or "Cash Account"

    async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
        return float(metadata.get("balance", 0.0))

    async def calculate_value(self, metadata: Dict[str, Any]) -> float:
        return max(0.0, float(metadata.get("balance", 0.0)))
