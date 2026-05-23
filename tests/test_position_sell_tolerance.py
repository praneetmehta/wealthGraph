"""Tests for sell quantity tolerance."""

import pytest
from fastapi import HTTPException

from app.api.asset_router import _apply_position_change
from app.services.position_math import normalize_sell_quantity, position_sell_tolerance


def test_normalize_sell_within_tolerance_clamps_to_available():
    assert normalize_sell_quantity(1907.19, 1907.18) == 1907.18


def test_normalize_sell_handles_float_drift():
    available = 1907.18 - 1e-9
    assert normalize_sell_quantity(1907.19, available) == pytest.approx(1907.18, rel=0, abs=1e-8)


def test_normalize_sell_exact_and_under():
    assert normalize_sell_quantity(10.0, 10.0) == 10.0
    assert normalize_sell_quantity(4.0, 10.0) == 4.0


def test_normalize_sell_beyond_tolerance_returns_none():
    tol = position_sell_tolerance(10.0)
    assert normalize_sell_quantity(10.0 + tol + 0.01, 10.0) is None


def test_apply_stock_sell_within_tolerance_closes_position():
    metadata = {"quantity": 1907.18, "buy_price": 100.0}
    new_meta, realised = _apply_position_change("stock", metadata, "sell", 1907.19, 150.0)
    assert new_meta["quantity"] == 0.0
    assert realised == pytest.approx((150.0 - 100.0) * 1907.18)


def test_apply_stock_sell_beyond_tolerance_raises():
    metadata = {"quantity": 10.0, "buy_price": 50.0}
    with pytest.raises(HTTPException) as exc:
        _apply_position_change("stock", metadata, "sell", 11.0, 60.0)
    assert exc.value.status_code == 400
