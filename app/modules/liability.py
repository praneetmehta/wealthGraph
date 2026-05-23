from app.modules.base import BaseAssetModule
from typing import Any, Dict, List


class LiabilityModule(BaseAssetModule):
    @property
    def asset_type(self) -> str:
        return "liability"

    @property
    def refresh_interval(self) -> int:
        return 0  # Liability amounts are fixed, no refresh needed

    def get_input_schema(self) -> List[Dict[str, Any]]:
        return [
            {"field": "name",   "type": "string", "label": "Liability Name", "group": "asset"},
            {"field": "amount", "type": "number", "label": "Amount Owed",    "group": "transaction"},
        ]

    async def get_display_name(self, metadata: Dict[str, Any]) -> str:
        """Uses the user-provided name field as the liability display name."""
        return metadata.get("name", "").strip() or "Liability"

    async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
        return -abs(float(metadata.get("amount", 0.0)))

    async def calculate_value(self, metadata: Dict[str, Any]) -> float:
        return -abs(float(metadata.get("amount", 0.0)))
