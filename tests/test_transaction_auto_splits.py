"""Auto-apply Yahoo stock splits when recording transactions."""

from datetime import datetime, timezone

import pytest

from app.api.asset_router import record_transaction
from app.models.models import Asset, User
from app.schemas.assets import TransactionCreate


@pytest.mark.asyncio
async def test_record_transaction_auto_applies_splits(session, monkeypatch):
    user = User(username="auto_split_tx", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="Apple",
        currency="USD",
        identifier_key="AAPL",
        asset_metadata={"ticker": "AAPL", "quantity": 0.0, "buy_price": 0.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    split_day = datetime(2020, 8, 31, tzinfo=timezone.utc)
    calls: list[int] = []

    async def fake_apply(session, user_id, asset_id, *, as_of=None):
        calls.append(asset_id)
        return 1

    monkeypatch.setattr(
        "app.services.corporate_action_service.auto_apply_splits_for_asset_after_transaction",
        fake_apply,
    )

    await record_transaction(
        asset.id,
        TransactionCreate(
            transaction_type="buy",
            quantity=10,
            price_per_unit=100,
            currency="USD",
            trade_date=split_day.date(),
        ),
        session,
        user,
    )

    assert calls == [asset.id]
