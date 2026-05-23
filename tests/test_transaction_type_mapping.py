"""Transaction side mapping for CSV import (brokers + Indian mutual fund registrars)."""

import pytest

from app.services.csv_import_field_mappers import map_transaction_type
from app.services.csv_import_service import _normalize_transaction_type


BUY_LABELS = (
    "BUY",
    "Buy",
    "b",
    "PURCHASE",
    "Purchase",
    "FRESH PURCHASE",
    "Additional Purchase",
    "SUBSCRIPTION",
    "Subscribe",
    "SIP",
    "Systematic Investment Plan",
    "SWITCH IN",
    "Switch-In",
    "switch_in",
    "STP IN",
    "Transfer In",
    "NFO",
    "NFO Subscription",
    "Allotment",
    "Bonus Units",
    "Dividend Reinvestment",
    "IDCW Reinvestment",
    "Reinvestment",
    "Lump Sum",
    "ASSET_TRADE_BUY",
    "Trade Buy",
    "Kauf",
    "Achat",
    "Long",
)

SELL_LABELS = (
    "SELL",
    "Sell",
    "s",
    "REDEEM",
    "Redeem",
    "REDEMPTION",
    "Partial Redemption",
    "Full Redemption",
    "WITHDRAWAL",
    "Withdraw",
    "SWP",
    "Systematic Withdrawal Plan",
    "SWITCH OUT",
    "Switch-Out",
    "switch_out",
    "STP OUT",
    "Transfer Out",
    "SOLD",
    "Short",
    "ASSET_TRADE_SELL",
    "Trade Sell",
    "Verkauf",
    "Vente",
    "Disposal",
)


@pytest.mark.parametrize("label", BUY_LABELS)
def test_buy_transaction_labels(label: str):
    assert map_transaction_type(label) == "buy"
    assert _normalize_transaction_type(label) == "buy"


@pytest.mark.parametrize("label", SELL_LABELS)
def test_sell_transaction_labels(label: str):
    assert map_transaction_type(label) == "sell"
    assert _normalize_transaction_type(label) == "sell"


def test_short_term_fund_name_is_not_transaction_code():
    from app.services.csv_import_field_mappers import is_likely_transaction_code

    assert is_likely_transaction_code("HDFC Short Term Debt Fund Direct Plan Growth") is False


def test_unknown_transaction_type_returns_none():
    assert map_transaction_type("") is None
    assert map_transaction_type("Corporate Action") is None
    assert map_transaction_type("IDCW Payout") is None
