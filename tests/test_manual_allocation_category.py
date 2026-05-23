"""Manual asset allocation category resolution."""

from app.constants.asset_taxonomy import resolve_allocation_category


def test_resolve_allocation_category_defaults_to_manual():
    assert resolve_allocation_category("manual", {}) == "manual"
    assert resolve_allocation_category("manual", {"category": ""}) == "manual"


def test_resolve_allocation_category_uses_metadata():
    assert resolve_allocation_category("manual", {"category": "commodities"}) == "commodities"
    assert resolve_allocation_category("manual", {"category": "stock"}) == "stock"


def test_resolve_allocation_category_passthrough_for_other_modules():
    assert resolve_allocation_category("stock", {"category": "commodities"}) == "stock"
