from unittest.mock import patch

from app.services.yfinance_client import YFinanceClient


def test_download_chunk_sync_continues_after_single_ticker_failure():
    tickers = ["AAPL", "GOOGLGOOGL", "MSFT"]

    with patch.object(YFinanceClient, "_parse_download_prices", return_value={"AAPL": 190.0}), patch(
        "app.services.yfinance_client.yf.download"
    ), patch.object(
        YFinanceClient,
        "_fetch_last_price_sync",
        side_effect=lambda ticker: {"MSFT": 420.0}.get(ticker),
    ):
        prices = YFinanceClient._download_chunk_sync(["AAPL", "MSFT", "BAD"])

    assert prices["AAPL"] == 190.0
    assert prices["MSFT"] == 420.0
    assert "BAD" not in prices
