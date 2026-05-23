from app.constants.asset_taxonomy import MANUAL_ALLOCATION_CATEGORIES, MODULE_DEFINITIONS
from app.modules.base import BaseAssetModule
from typing import Any, Dict, List


def _manual_category_options() -> List[Dict[str, str]]:
    return [
        {
            "value": module_type,
            "label": MODULE_DEFINITIONS[module_type].label,
        }
        for module_type in MANUAL_ALLOCATION_CATEGORIES
        if module_type in MODULE_DEFINITIONS
    ]


class ManualModule(BaseAssetModule):
    @property
    def asset_type(self) -> str:
        return "manual"

    @property
    def refresh_interval(self) -> int:
        return 0  # Manual assets have fixed values, no refresh needed

    def get_input_schema(self) -> List[Dict[str, Any]]:
        return [
            {"field": "name", "type": "string", "label": "Asset Name", "group": "asset"},
            {
                "field": "category",
                "type": "select",
                "label": "Track As",
                "group": "asset",
                "options": _manual_category_options(),
            },
            {
                "field": "purchase_value",
                "type": "number",
                "label": "Purchase Value",
                "group": "transaction",
            },
            {
                "field": "value",
                "type": "number",
                "label": "Current Value",
                "group": "transaction",
            },
        ]

    async def get_display_name(self, metadata: Dict[str, Any]) -> str:
        """Uses the user-provided name field as the asset display name."""
        return metadata.get("name", "").strip() or "Manual Asset"

    async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
        return float(metadata.get("value", 0.0))

    async def calculate_value(self, metadata: Dict[str, Any]) -> float:
        return float(metadata.get("value", 0.0))
