from app.services.csv_import_field_mappers import (
    is_likely_company_name,
    is_likely_date_or_timestamp,
    is_likely_numeric_amount,
    is_likely_ticker_symbol,
    is_likely_transaction_code,
)
from app.services.mf_scheme_resolution import needs_scheme_resolution


def test_timestamps_are_not_company_names():
    ts = "2026-05-19 16:57:37.194000"
    assert is_likely_date_or_timestamp(ts) is True
    assert is_likely_company_name(ts) is False
    assert needs_scheme_resolution(ts) is False


def test_dates_are_not_company_names():
    assert is_likely_date_or_timestamp("2024-06-01") is True
    assert is_likely_company_name("2024-06-01") is False
    assert needs_scheme_resolution("2024-06-01") is False


def test_fund_names_still_need_scheme_resolution():
    name = "Motilal Oswal Nasdaq 100 FOF Direct Growth"
    assert is_likely_company_name(name) is True
    assert needs_scheme_resolution(name) is True


def test_short_term_debt_fund_is_not_transaction_code():
    name = "HDFC Short Term Debt Fund Direct Plan Growth"
    assert is_likely_transaction_code(name) is False
    assert is_likely_company_name(name) is True
    assert needs_scheme_resolution(name) is True


def test_map_indian_mutual_fund_transaction_types():
    from app.services.csv_import_field_mappers import map_transaction_type
    from app.services.csv_import_service import _normalize_transaction_type

    for raw in ("PURCHASE", "SIP", "SWITCH IN", "Dividend Reinvestment"):
        assert map_transaction_type(raw) == "buy"
        assert _normalize_transaction_type(raw) == "buy"
    for raw in ("REDEEM", "REDEMPTION", "SWP", "Switch Out", "Partial Redemption"):
        assert map_transaction_type(raw) == "sell"
        assert _normalize_transaction_type(raw) == "sell"


def test_prices_are_not_ticker_symbols():
    for value in ("1427.52", "670.62", "730.0", "150.25", "1,427.52"):
        assert is_likely_numeric_amount(value) is True
        assert is_likely_ticker_symbol(value) is False


def test_extract_field_respects_skipped_columns():
    from app.services.csv_import_field_mappers import extract_field_from_row

    row = {"Amount": "USD", "Price": "142.50", "Name": "Apple Inc."}
    mapping = {"Amount": "skip", "Price": "buy_price", "Name": "skip"}
    currency, _ = extract_field_from_row(row, mapping, list(row.keys()), "currency")
    price, _ = extract_field_from_row(row, mapping, list(row.keys()), "buy_price")
    name, _ = extract_field_from_row(row, mapping, list(row.keys()), "security_name")

    assert currency is None
    assert price == 142.50
    assert name is None


def test_extract_field_uses_mapped_currency_column_only():
    from app.services.csv_import_field_mappers import extract_field_from_row

    row = {"Ccy": "EUR", "Notes": "USD payment"}
    mapping = {"Ccy": "currency", "Notes": "skip"}
    currency, rule = extract_field_from_row(row, mapping, list(row.keys()), "currency")

    assert currency == "EUR"
    assert rule and "Ccy" in rule


def test_find_isin_ignores_skipped_columns():
    from app.services.csv_import_field_mappers import find_isin_in_row

    row = {"Wrong": "US0378331005", "Ticker": "AAPL"}
    mapping = {"Wrong": "skip", "Ticker": "ticker"}
    assert find_isin_in_row(row, mapping) is None

    mapping["Wrong"] = "ticker"
    assert find_isin_in_row(row, mapping) == "US0378331005"

