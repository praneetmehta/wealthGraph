"""Manual (Other) assets: purchase vs current value and editable transactions."""

import pytest
from sqlmodel import select

from app.api.asset_router import create_asset, update_manual_current_value, update_transaction
from app.models.models import Asset, Transaction, User
from app.schemas.assets import AssetCreate, ManualCurrentValueUpdate, TransactionUpdate


@pytest.mark.asyncio
async def test_manual_asset_stores_purchase_and_current_value(session):
    user = User(username="manual_create", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    result = await create_asset(
        AssetCreate(
            module_type="manual",
            currency="INR",
            metadata={
                "name": "SGB Jun 2031",
                "purchase_value": 50000,
                "value": 62000,
            },
            trade_date=None,
        ),
        session,
        user,
    )

    meta = result.asset["asset_metadata"]
    assert meta["purchase_value"] == 50000
    assert meta["value"] == 62000
    assert meta["value_adjustment"] == 12000
    assert meta["category"] == "manual"


@pytest.mark.asyncio
async def test_manual_asset_stores_category(session):
    user = User(username="manual_category", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    result = await create_asset(
        AssetCreate(
            module_type="manual",
            currency="INR",
            metadata={
                "name": "SGB Jun 2031",
                "category": "commodities",
                "purchase_value": 50000,
                "value": 62000,
            },
        ),
        session,
        user,
    )

    assert result.asset["asset_metadata"]["category"] == "commodities"


@pytest.mark.asyncio
async def test_manual_current_value_update_preserves_purchase(session):
    user = User(username="manual_value", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    created = await create_asset(
        AssetCreate(
            module_type="manual",
            currency="INR",
            metadata={"name": "SGB", "purchase_value": 100000, "value": 100000},
        ),
        session,
        user,
    )
    asset_id = created.asset["id"]

    updated = await update_manual_current_value(
        asset_id,
        ManualCurrentValueUpdate(value=115000, currency="INR"),
        session,
        user,
    )

    meta = updated.asset["asset_metadata"]
    assert meta["purchase_value"] == 100000
    assert meta["value"] == 115000


@pytest.mark.asyncio
async def test_update_transaction_recomputes_manual_purchase_value(session):
    user = User(username="manual_edit", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    created = await create_asset(
        AssetCreate(
            module_type="manual",
            currency="INR",
            metadata={"name": "Collectible", "purchase_value": 10000, "value": 12000},
        ),
        session,
        user,
    )
    asset_id = created.asset["id"]
    tx = session.exec(select(Transaction).where(Transaction.asset_id == asset_id)).first()
    assert tx is not None

    await update_transaction(
        asset_id,
        tx.id,
        TransactionUpdate(price_per_unit=15000, quantity=1),
        session,
        user,
    )

    asset = session.get(Asset, asset_id)
    assert asset.asset_metadata["purchase_value"] == 15000
    assert asset.asset_metadata["value"] == 17000


@pytest.mark.asyncio
async def test_update_transaction_currency(session):
    user = User(username="tx_currency", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    created = await create_asset(
        AssetCreate(
            module_type="manual",
            currency="INR",
            metadata={"name": "SGB", "category": "commodities", "purchase_value": 50000, "value": 50000},
        ),
        session,
        user,
    )
    asset_id = created.asset["id"]
    tx = session.exec(select(Transaction).where(Transaction.asset_id == asset_id)).first()
    assert tx is not None
    assert tx.currency == "INR"

    updated = await update_transaction(
        asset_id,
        tx.id,
        TransactionUpdate(currency="USD", price_per_unit=600),
        session,
        user,
    )

    assert updated.purchase_currency == "USD"
    assert updated.purchase_price == 600
    assert updated.currency != "USD" or updated.fx_rate is not None or updated.price_per_unit == 600
