from typing import Dict, Optional


class PriceCache:
    """In-memory store of raw unit prices keyed by (module_type, identifier_key)."""

    _prices: Dict[str, Dict[str, float]] = {"stock": {}, "crypto": {}, "manual": {}, "liability": {}}
    _last_updated: float = 0

    @classmethod
    def set(cls, module_type: str, identifier: str, price: float) -> None:
        if module_type not in cls._prices:
            cls._prices[module_type] = {}
        cls._prices[module_type][identifier] = price
        cls._last_updated = __import__("time").monotonic()

    @classmethod
    def get(cls, module_type: str, identifier: str) -> Optional[float]:
        return cls._prices.get(module_type, {}).get(identifier)

    @classmethod
    def snapshot(cls) -> Dict[str, Dict[str, float]]:
        return {
            mt: dict(prices)
            for mt, prices in cls._prices.items()
        }
