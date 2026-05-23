from typing import Any, Dict, List

from app.modules.base import BaseAssetModule


class RealEstateModule(BaseAssetModule):
    """Property, land, and home equity tracked via manual estimates."""

    @property
    def asset_type(self) -> str:
        return "real_estate"

    @property
    def refresh_interval(self) -> int:
        return 0

    def get_input_schema(self) -> List[Dict[str, Any]]:
        return [
            {"field": "name", "type": "string", "label": "Property Name", "group": "asset"},
            {
                "field": "property_type",
                "type": "string",
                "label": "Property Type",
                "group": "asset",
            },
            {
                "field": "estimated_value",
                "type": "number",
                "label": "Estimated Value",
                "group": "transaction",
            },
        ]

    async def get_display_name(self, metadata: Dict[str, Any]) -> str:
        name = str(metadata.get("name", "")).strip()
        if name:
            return name
        prop_type = str(metadata.get("property_type", "")).strip()
        return prop_type.title() if prop_type else "Real Estate"

    async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
        return float(metadata.get("estimated_value", 0.0))

    async def calculate_value(self, metadata: Dict[str, Any]) -> float:
        return max(0.0, float(metadata.get("estimated_value", 0.0)))
