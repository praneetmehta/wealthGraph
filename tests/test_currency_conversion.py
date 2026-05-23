import pytest
from datetime import date
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.currency_conversion import CurrencyConversionService

@pytest.mark.asyncio
async def test_convert_same_currency():
    service = CurrencyConversionService()
    amount = 100.0
    result = await service.convert(amount, "USD", "USD")
    assert result == amount

@pytest.mark.asyncio
async def test_convert_success():
    service = CurrencyConversionService()
    amount = 100.0

    mock_response_data = {
        "amount": 1.0,
        "base": "USD",
        "date": "2024-05-15",
        "rate": 0.79,
    }

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        result = await service.convert(amount, "USD", "GBP")

        assert result == 79.0
        mock_get.assert_called_once()
        assert "/v2/rate/USD/GBP" in mock_get.call_args[0][0]

@pytest.mark.asyncio
async def test_convert_api_failure_fallback():
    service = CurrencyConversionService()
    amount = 100.0

    with patch("httpx.AsyncClient.get", side_effect=Exception("API Down")):
        result = await service.convert(amount, "USD", "EUR")
        assert result == amount

@pytest.mark.asyncio
async def test_convert_cache_usage():
    service = CurrencyConversionService()
    amount = 100.0

    mock_response_data = {
        "amount": 1.0,
        "base": "USD",
        "date": "2024-05-15",
        "rate": 0.79,
    }

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        await service.convert(amount, "USD", "GBP")
        await service.convert(amount, "USD", "GBP")

        assert mock_get.call_count == 1

@pytest.mark.asyncio
async def test_convert_on_date():
    service = CurrencyConversionService()
    trade_date = date(2024, 5, 15)

    mock_response_data = {
        "amount": 1.0,
        "base": "AED",
        "date": "2024-05-15",
        "rate": 0.27,
    }

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        converted, rate, effective = await service.convert_on_date(
            100.0, "AED", "USD", trade_date
        )

        assert converted == pytest.approx(27.0)
        assert rate == 0.27
        assert effective == trade_date
        assert mock_get.call_args.kwargs["params"]["date"] == "2024-05-15"
