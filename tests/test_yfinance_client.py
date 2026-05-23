from app.services.yfinance_client import (
    _resolve_yahoo_ticker,
    collect_yahoo_quotes,
    preferred_yahoo_ticker,
    qualify_yfinance_symbol,
    sanitize_ticker,
)


def test_preferred_yahoo_ticker_keeps_exchange_qualified_symbol():
    assert preferred_yahoo_ticker("IOC.NS", currency="INR") == "IOC.NS"


def test_preferred_yahoo_ticker_adds_nse_suffix_for_inr():
    assert preferred_yahoo_ticker("IOC", currency="INR") == "IOC.NS"


def test_preferred_yahoo_ticker_leaves_us_symbols_untouched():
    assert preferred_yahoo_ticker("AAPL", currency="USD") == "AAPL"


def test_collect_yahoo_quotes_applies_inr_suffix_for_bare_symbols():
    assert collect_yahoo_quotes([
        ("HCLTECH", "INR"),
        ("ICICIBANK", "INR"),
        ("AAPL", "USD"),
    ]) == ["AAPL", "HCLTECH.NS", "ICICIBANK.NS"]


def test_stored_ns_ticker_not_double_suffixed():
    assert qualify_yfinance_symbol("HCLTECH.NS", currency="INR") == "HCLTECH.NS"
    assert collect_yahoo_quotes([("HCLTECH.NS", "INR")]) == ["HCLTECH.NS"]


def test_long_nse_tickers_are_valid():
    for symbol in (
        "IDFCFIRSTB.NS",
        "TATAMOTORS.NS",
        "TATASTLBSL.NS",
        "BHARTIARTL.NS",
        "FEDERALBNK.NS",
    ):
        assert sanitize_ticker(symbol) == symbol
        assert _resolve_yahoo_ticker(symbol) == symbol
