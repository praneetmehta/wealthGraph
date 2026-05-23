from datetime import date
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from app.services import benchmark_price as bp


def test_historical_close_uses_date_not_latest():
    """Historical lookups must not substitute today's price for past dates."""
    on_date = date(2020, 3, 15)
    idx = pd.to_datetime(["2020-03-13", "2020-03-16"])
    hist = pd.DataFrame({"Close": [250.0, 275.0]}, index=idx)

    ticker = MagicMock()
    ticker.history.return_value = hist

    with patch.object(bp.yf, "Ticker", return_value=ticker):
        price = bp._fetch_historical_close("SPY", on_date)

    assert price == 250.0


def test_historical_close_returns_zero_when_no_data():
    ticker = MagicMock()
    ticker.history.return_value = pd.DataFrame()

    with patch.object(bp.yf, "Ticker", return_value=ticker):
        price = bp._fetch_historical_close("SPY", date(2015, 1, 1))

    assert price == 0.0


@pytest.mark.asyncio
async def test_latest_close_uses_separate_cache():
    bp._price_cache.clear()

    with patch.object(bp, "_fetch_latest_close", return_value=501.25):
        first = await bp.get_benchmark_latest_close("SPY")
        second = await bp.get_benchmark_latest_close("SPY")

    assert first == 501.25
    assert second == 501.25
    assert ("SPY", "__latest__") in bp._price_cache
    assert ("SPY", date.today().isoformat()) not in bp._price_cache
