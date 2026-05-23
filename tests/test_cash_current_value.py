import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.api.asset_router import update_cash_current_value, create_asset, _apply_cash_current_value
from app.models.models import Asset, Transaction, User
from app.schemas.assets import AssetCreate, CashCurrentValueUpdate


@pytest.mark.asyncio
async def test_update_cash_current_value_records_deposit(session):
    user = User(username="cash_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="cash",
        friendly_name="Checking",
        currency="USD",
        identifier_key="checking",
        asset_metadata={"name": "Checking", "balance": 1000.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    result = await update_cash_current_value(
        asset.id,
        CashCurrentValueUpdate(balance=1500.0, currency="USD"),
        session=session,
        current_user=user,
    )

    assert result.transaction.transaction_type == "buy"
    assert result.transaction.price_per_unit == 500.0
    assert result.asset["asset_metadata"]["balance"] == 1500.0


@pytest.mark.asyncio
async def test_update_cash_current_value_records_withdrawal(session):
    user = User(username="cash_user2", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="cash",
        friendly_name="Savings",
        currency="USD",
        identifier_key="savings",
        asset_metadata={"name": "Savings", "balance": 2000.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    result = await update_cash_current_value(
        asset.id,
        CashCurrentValueUpdate(balance=1500.0, currency="USD"),
        session=session,
        current_user=user,
    )

    assert result.transaction.transaction_type == "sell"
    assert result.transaction.price_per_unit == 500.0
    assert result.asset["asset_metadata"]["balance"] == 1500.0


@pytest.mark.asyncio
async def test_create_cash_matches_account_name_and_infers_delta(session):
    user = User(username="cash_user3", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="cash",
        friendly_name="Wallet",
        currency="USD",
        identifier_key="wallet",
        asset_metadata={"name": "Wallet", "balance": 800.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    response = await create_asset(
        AssetCreate(
            module_type="cash",
            currency="USD",
            metadata={"name": "Wallet", "balance": 1000.0},
        ),
        session=session,
        current_user=user,
    )

    assert response.action == "transaction_added"
    assert response.asset["asset_metadata"]["balance"] == 1000.0
    txs = session.exec(select(Transaction).where(Transaction.asset_id == asset.id)).all()
    assert len(txs) == 1
    assert txs[0].transaction_type == "buy"
    assert txs[0].price_per_unit == 200.0


@pytest.mark.asyncio
async def test_apply_cash_current_value_rejects_unchanged(session):
    user = User(username="cash_user4", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="cash",
        friendly_name="Checking",
        currency="USD",
        identifier_key="checking",
        asset_metadata={"name": "Checking", "balance": 500.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    with pytest.raises(HTTPException) as exc:
        await _apply_cash_current_value(asset, 500.0, "USD", None, None)
    assert exc.value.status_code == 422
