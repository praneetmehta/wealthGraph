import pytest

from app.services.currency_codes import is_valid_currency_code


def test_ioc_is_not_valid_currency():
    assert not is_valid_currency_code("IOC")


def test_inr_is_valid_currency():
    assert is_valid_currency_code("INR")


def test_symbol_prefixed_codes_rejected():
    assert not is_valid_currency_code("$US")
