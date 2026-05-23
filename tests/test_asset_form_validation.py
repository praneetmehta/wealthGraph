import pytest
from fastapi import HTTPException

from app.api.asset_router import _validate_asset_submission
from app.modules.stock import StockModule


def test_validate_stock_submission_rejects_missing_transaction_fields():
    module = StockModule()
    with pytest.raises(HTTPException) as exc:
        _validate_asset_submission(module, {"ticker": "AAPL"}, "USD")
    assert exc.value.status_code == 422
    detail = exc.value.detail
    assert isinstance(detail, list)
    assert "Shares is required" in detail
    assert "Price Per Share is required" in detail


def test_validate_stock_submission_rejects_non_positive_numbers():
    module = StockModule()
    with pytest.raises(HTTPException) as exc:
        _validate_asset_submission(
            module,
            {"ticker": "AAPL", "quantity": 0, "buy_price": -1},
            "USD",
        )
    detail = exc.value.detail
    assert "Shares must be greater than zero" in detail
    assert "Price Per Share must be greater than zero" in detail


def test_validate_stock_submission_rejects_invalid_currency():
    module = StockModule()
    with pytest.raises(HTTPException) as exc:
        _validate_asset_submission(
            module,
            {"ticker": "AAPL", "quantity": 1, "buy_price": 100},
            "US",
        )
    assert "Currency must be a 3-letter code" in exc.value.detail


def test_validate_mutual_fund_accepts_scheme_code_without_ticker():
    from app.modules.mutual_fund import MutualFundModule

    module = MutualFundModule()
    _validate_asset_submission(
        module,
        {
            "scheme_code": "119016",
            "scheme_name": "HDFC Short Term Debt Fund - Growth Option - Direct Plan",
            "quantity": 10,
            "buy_price": 25.5,
        },
        "INR",
    )


def test_validate_mutual_fund_accepts_us_ticker_without_scheme_code():
    from app.modules.mutual_fund import MutualFundModule

    module = MutualFundModule()
    _validate_asset_submission(
        module,
        {"ticker": "VFIAX", "quantity": 10, "buy_price": 350.0},
        "USD",
    )


def test_validate_mutual_fund_rejects_missing_identity():
    from app.modules.mutual_fund import MutualFundModule

    module = MutualFundModule()
    with pytest.raises(HTTPException) as exc:
        _validate_asset_submission(
            module,
            {"quantity": 10, "buy_price": 25.5},
            "INR",
        )
    assert "AMFI Scheme Code or US Fund Symbol is required" in exc.value.detail
