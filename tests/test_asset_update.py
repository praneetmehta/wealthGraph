import pytest
from fastapi import HTTPException

from app.api.asset_router import update_asset
from app.models.models import Asset, User
from app.schemas.assets import AssetUpdate


@pytest.mark.asyncio
async def test_update_asset_friendly_name(session):
    user = User(username="rename_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="Apple Inc.",
        identifier_key="stock:AAPL",
        currency="USD",
        asset_metadata={"ticker": "AAPL", "quantity": 10.0, "buy_price": 150.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    updated = await update_asset(
        asset.id,
        AssetUpdate(friendly_name="My Apple Position"),
        session,
        user,
    )

    assert updated.friendly_name == "My Apple Position"
    assert updated.asset_metadata["ticker"] == "AAPL"

    session.refresh(asset)
    assert asset.friendly_name == "My Apple Position"


@pytest.mark.asyncio
async def test_update_asset_rejects_empty_name(session):
    user = User(username="rename_empty", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Cash",
        currency="USD",
        asset_metadata={"value": 1000.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    with pytest.raises(HTTPException) as exc:
        await update_asset(asset.id, AssetUpdate(friendly_name="   "), session, user)

    assert exc.value.status_code == 422


@pytest.mark.asyncio
async def test_update_asset_not_found(session):
    user = User(username="rename_missing", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    with pytest.raises(HTTPException) as exc:
        await update_asset(999, AssetUpdate(friendly_name="Nope"), session, user)

    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_update_manual_asset_category(session):
    user = User(username="manual_category_update", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="SGB",
        currency="INR",
        asset_metadata={"name": "SGB", "purchase_value": 50000, "value": 62000},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    updated = await update_asset(
        asset.id,
        AssetUpdate(category="commodities"),
        session,
        user,
    )

    assert updated.asset_metadata["category"] == "commodities"
