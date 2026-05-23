import pytest
from unittest.mock import patch

from app.constants.asset_taxonomy import (
    MARKET_MODULE_TYPES,
    get_class_group,
    is_quantity_module,
)
from app.modules.commodities import CommoditiesModule
from app.modules.etf import EtfModule
from app.modules.mutual_fund import MutualFundModule
from app.modules.stock import StockModule
from app.services.amfi_scheme_client import AmfiSchemeClient
from app.services.registry import registry


def test_registry_discovers_market_modules():
    registry.discover_modules(force=True)
    for module_type in ("commodities", "etf", "mutual_fund", "stock"):
        assert module_type in registry.registered_types
        module = registry.get_module(module_type)
        assert module.asset_type == module_type


def test_market_module_taxonomy():
    assert get_class_group("commodities") == "market"
    assert get_class_group("etf") == "market"
    assert get_class_group("mutual_fund") == "market"
    assert is_quantity_module("commodities") is True
    assert is_quantity_module("etf") is True
    assert is_quantity_module("mutual_fund") is True
    assert "commodities" in MARKET_MODULE_TYPES
    assert "etf" in MARKET_MODULE_TYPES
    assert "mutual_fund" in MARKET_MODULE_TYPES


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "module_cls,ticker,quantity,price,expected",
    [
        (StockModule, "AAPL", 2.0, 150.0, 300.0),
        (EtfModule, "SPY", 3.0, 400.0, 1200.0),
        (CommoditiesModule, "GLD", 5.0, 180.0, 900.0),
    ],
)
async def test_yfinance_modules_calculate_value(module_cls, ticker, quantity, price, expected):
    module = module_cls()
    with patch.object(module, "_fetch_last_price", return_value=price):
        result = await module.calculate_value({"ticker": ticker, "quantity": quantity})
    assert result == expected


@pytest.mark.asyncio
async def test_mutual_fund_us_ticker_calculate_value():
    module = MutualFundModule()
    with patch.object(module, "_fetch_unit_price", return_value=350.0):
        result = await module.calculate_value({"ticker": "VFIAX", "quantity": 10.0})
    assert result == 3500.0


@pytest.mark.asyncio
async def test_mutual_fund_amfi_scheme_calculate_value():
    module = MutualFundModule()
    with patch.object(AmfiSchemeClient, "get_latest_nav", return_value=25.5):
        result = await module.calculate_value({"scheme_code": "133386", "quantity": 10.0})
    assert result == 255.0


def test_mutual_fund_identifier_key():
    module = MutualFundModule()
    assert module.get_identifier_key({"scheme_code": "133386"}) == "mf:133386"
    assert module.get_identifier_key({"ticker": "VFIAX"}) == "VFIAX"


@pytest.mark.asyncio
async def test_commodities_identifier_key():
    module = CommoditiesModule()
    assert module.get_identifier_key({"ticker": "gld"}) == "GLD"
