import pytest

from app.services import ticker_resolution as tr


def test_resolve_identifier_local_ticker():
    symbol, display, source, confidence = tr.resolve_identifier_local("AAPL")
    assert symbol == "AAPL"
    assert source == "ticker"
    assert confidence >= 0.9


def test_needs_external_resolution_for_company_name():
    assert tr.needs_external_resolution("Apple Inc") is True
    assert tr.needs_external_resolution("AAPL") is False


@pytest.mark.asyncio
async def test_resolve_company_name_via_yahoo(monkeypatch):
    async def fake_search(query: str, max_results: int = 8):
        if query.lower() == "apple inc":
            return [{
                "symbol": "AAPL",
                "shortname": "Apple Inc.",
                "quoteType": "EQUITY",
            }]
        return []

    monkeypatch.setattr(tr.YFinanceClient, "search_quotes", fake_search)

    symbol, display, source, confidence = await tr.resolve_security_identifier("Apple Inc")
    assert symbol == "AAPL"
    assert source == "resolved_name"
    assert confidence >= 0.7
