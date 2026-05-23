import pytest

from app.constants.asset_taxonomy import (
    get_class_group,
    get_invested_native,
    get_taxonomy_payload,
    get_value_field,
    is_balance_module,
    is_quantity_module,
)
from app.modules.cash import CashModule
from app.modules.real_estate import RealEstateModule


def test_taxonomy_includes_new_modules_when_registered():
    payload = get_taxonomy_payload([
        "cash", "stock", "etf", "mutual_fund", "crypto", "commodities",
        "real_estate", "manual", "liability",
    ])
    ids = [group["id"] for group in payload]
    assert ids == ["liquid", "market", "alternatives", "debt"]

    liquid = next(group for group in payload if group["id"] == "liquid")
    alternatives = next(group for group in payload if group["id"] == "alternatives")
    assert liquid["modules"] == ["cash"]
    assert alternatives["modules"] == ["real_estate", "manual"]


def test_module_class_groups():
    assert get_class_group("cash") == "liquid"
    assert get_class_group("real_estate") == "alternatives"
    assert get_class_group("manual") == "alternatives"
    assert get_class_group("stock") == "market"
    assert get_class_group("etf") == "market"
    assert get_class_group("commodities") == "market"
    assert get_class_group("liability") == "debt"


def test_debt_module_helpers():
    from app.constants.asset_taxonomy import is_debt_module, is_investment_module

    assert is_debt_module("liability") is True
    assert is_debt_module("stock") is False
    assert is_investment_module("cash") is True
    assert is_investment_module("liability") is False


def test_value_field_helpers():
    assert is_quantity_module("stock") is True
    assert is_quantity_module("etf") is True
    assert is_quantity_module("commodities") is True
    assert is_quantity_module("cash") is False
    assert is_balance_module("cash") is True
    assert is_balance_module("real_estate") is True
    assert get_value_field("cash") == "balance"
    assert get_value_field("real_estate") == "estimated_value"


def test_get_invested_native_for_balance_modules():
    assert get_invested_native("cash", {"balance": 2500.0}, 2500.0) == 2500.0
    assert get_invested_native("real_estate", {"estimated_value": 450000.0}, 450000.0) == 450000.0


@pytest.mark.asyncio
async def test_cash_module_calculate_value():
    module = CashModule()
    assert module.asset_type == "cash"
    assert module.get_identifier_key({"name": "EUR Savings"}) == "eur savings"
    result = await module.calculate_value({"name": "Checking", "balance": 1200.0})
    assert result == 1200.0


@pytest.mark.asyncio
async def test_real_estate_module_calculate_value():
    module = RealEstateModule()
    assert module.asset_type == "real_estate"
    result = await module.calculate_value({
        "name": "Primary Home",
        "property_type": "primary",
        "estimated_value": 850000.0,
    })
    assert result == 850000.0
    name = await module.get_display_name({"name": "Primary Home"})
    assert name == "Primary Home"
