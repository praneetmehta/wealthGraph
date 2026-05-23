import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.api.asset_router import _apply_position_change, record_transaction
from app.models.models import Asset, Transaction, User
from app.schemas.assets import TransactionCreate


@pytest.mark.asyncio
async def test_record_liability_borrow_and_paydown(session):
    user = User(username="tx_liability_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="liability",
        friendly_name="Mortgage",
        currency="USD",
        asset_metadata={"name": "Mortgage", "amount": 1000.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    await record_transaction(
        asset.id,
        TransactionCreate(transaction_type="buy", quantity=1, price_per_unit=500, currency="USD"),
        session,
        user,
    )
    session.refresh(asset)
    assert asset.asset_metadata["amount"] == 1500.0

    await record_transaction(
        asset.id,
        TransactionCreate(transaction_type="sell", quantity=1, price_per_unit=200, currency="USD"),
        session,
        user,
    )
    session.refresh(asset)
    assert asset.asset_metadata["amount"] == 1300.0


@pytest.mark.asyncio
async def test_record_liability_paydown_rejects_over_balance(session):
    user = User(username="tx_liability_over", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="liability",
        friendly_name="Loan",
        currency="USD",
        asset_metadata={"name": "Loan", "amount": 100.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    with pytest.raises(HTTPException) as exc:
        await record_transaction(
            asset.id,
            TransactionCreate(transaction_type="sell", quantity=1, price_per_unit=150, currency="USD"),
            session,
            user,
        )
    assert exc.value.status_code == 400


def test_apply_stock_sell_reduces_quantity():
    metadata = {"quantity": 10.0, "buy_price": 50.0}
    new_meta, realised = _apply_position_change("stock", metadata, "sell", 4.0, 60.0)
    assert new_meta["quantity"] == 6.0
    assert realised == 40.0
