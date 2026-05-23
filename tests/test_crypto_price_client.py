"""Tests for crypto price client provider fallbacks."""

from unittest.mock import AsyncMock, patch

import pytest

from app.constants.crypto_symbols import coin_id_to_symbol
from app.services.crypto_price_client import CryptoPriceClient


@pytest.fixture(autouse=True)
def clear_crypto_price_cache():
    CryptoPriceClient._cache.clear()
    yield
    CryptoPriceClient._cache.clear()


def test_coin_id_to_symbol_maps_common_slugs():
    assert coin_id_to_symbol("bitcoin") == "BTC"
    assert coin_id_to_symbol("ethereum") == "ETH"
    assert coin_id_to_symbol("solana") == "SOL"


def test_coin_id_to_symbol_accepts_bare_symbols():
    assert coin_id_to_symbol("btc") == "BTC"
    assert coin_id_to_symbol("ETH") == "ETH"


@pytest.mark.asyncio
async def test_prefetch_uses_binance_first():
    async def fake_get(url, params=None):
        assert "binance.com" in url
        return AsyncMock(
            status_code=200,
            raise_for_status=lambda: None,
            json=lambda: [
                {"symbol": "BTCUSDT", "price": "70000.5"},
                {"symbol": "ETHUSDT", "price": "2000.25"},
            ],
        )

    client = AsyncMock()
    client.get = fake_get

    with patch("app.services.crypto_price_client.httpx.AsyncClient") as mock_client_cls:
        mock_client_cls.return_value.__aenter__.return_value = client
        await CryptoPriceClient.prefetch(["bitcoin", "ethereum"])

    assert CryptoPriceClient._cache["bitcoin"][0] == 70000.5
    assert CryptoPriceClient._cache["ethereum"][0] == 2000.25


@pytest.mark.asyncio
async def test_prefetch_falls_back_to_cryptocompare():
    calls: list[str] = []

    async def fake_get(url, params=None):
        calls.append(url)
        if "binance.com" in url:
            raise RuntimeError("binance down")
        if "cryptocompare.com" in url:
            return AsyncMock(
                status_code=200,
                raise_for_status=lambda: None,
                json=lambda: {"BTC": {"USD": 70123.0}},
            )
        raise AssertionError(f"unexpected url: {url}")

    client = AsyncMock()
    client.get = fake_get

    with patch("app.services.crypto_price_client.httpx.AsyncClient") as mock_client_cls:
        mock_client_cls.return_value.__aenter__.return_value = client
        await CryptoPriceClient.prefetch(["bitcoin"])

    assert any("cryptocompare.com" in url for url in calls)
    assert CryptoPriceClient._cache["bitcoin"][0] == 70123.0


@pytest.mark.asyncio
async def test_get_usd_price_returns_stale_cache_when_providers_fail():
    CryptoPriceClient._cache["bitcoin"] = (65000.0, 0.0)

    async def fake_get(url, params=None):
        raise RuntimeError("all providers down")

    client = AsyncMock()
    client.get = fake_get

    with patch("app.services.crypto_price_client.httpx.AsyncClient") as mock_client_cls:
        mock_client_cls.return_value.__aenter__.return_value = client
        price = await CryptoPriceClient.get_usd_price("bitcoin")

    assert price == 65000.0
