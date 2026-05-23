"""Tests for stock split corporate actions."""

from datetime import datetime, timezone

import pytest

from app.models.models import Asset, Transaction, User
from app.services.corporate_action_service import (
    apply_stock_split,
    preview_stock_split,
    undo_corporate_action,
)
from app.services.transaction_import_hash import compute_transaction_import_hash


@pytest.mark.asyncio
async def test_stock_split_adjusts_transactions_preserves_import_hash(session):
    user = User(username="split_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="NVIDIA",
        currency="USD",
        identifier_key="NVDA",
        asset_metadata={"ticker": "NVDA", "quantity": 10.0, "buy_price": 400.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    trade_day = datetime(2024, 6, 1, 15, 0, 0, tzinfo=timezone.utc)
    import_hash = compute_transaction_import_hash(
        module_type="stock",
        identifier="NVDA",
        transaction_type="buy",
        quantity=10.0,
        price_per_unit=400.0,
        currency="USD",
        trade_date=trade_day.date(),
        trade_timestamp=trade_day,
    )
    tx = Transaction(
        asset_id=asset.id,
        transaction_type="buy",
        quantity=10.0,
        price_per_unit=400.0,
        currency="USD",
        timestamp=trade_day,
        import_hash=import_hash,
    )
    session.add(tx)
    session.commit()
    session.refresh(tx)

    effective = datetime(2024, 6, 10, tzinfo=timezone.utc)
    preview = preview_stock_split(
        session,
        user.id,
        asset.id,
        effective_at=effective,
        ratio_numerator=4,
        ratio_denominator=1,
    )
    assert preview.affected_count == 1
    assert preview.transactions[0].quantity_after == 40.0
    assert preview.transactions[0].price_after == 100.0

    action = apply_stock_split(
        session,
        user.id,
        asset.id,
        effective_at=effective,
        ratio_numerator=4,
        ratio_denominator=1,
    )
    session.commit()
    session.refresh(tx)
    session.refresh(asset)

    assert tx.quantity == 40.0
    assert tx.price_per_unit == 100.0
    assert tx.import_hash == import_hash
    assert asset.asset_metadata["quantity"] == 40.0
    assert asset.asset_metadata["buy_price"] == 100.0

    undo_corporate_action(session, user, action.id)
    session.commit()
    session.refresh(tx)
    session.refresh(asset)

    assert tx.quantity == 10.0
    assert tx.price_per_unit == 400.0
    assert asset.asset_metadata["quantity"] == 10.0


@pytest.mark.asyncio
async def test_reverse_split_preview(session):
    user = User(username="reverse_split_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="Penny Co",
        currency="USD",
        identifier_key="PENNY",
        asset_metadata={"ticker": "PENNY", "quantity": 100.0, "buy_price": 1.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    tx = Transaction(
        asset_id=asset.id,
        transaction_type="buy",
        quantity=100.0,
        price_per_unit=1.0,
        currency="USD",
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    session.add(tx)
    session.commit()

    preview = preview_stock_split(
        session,
        user.id,
        asset.id,
        effective_at=datetime(2024, 7, 1, tzinfo=timezone.utc),
        ratio_numerator=1,
        ratio_denominator=10,
    )
    assert preview.action_type == "reverse_split"
    assert preview.transactions[0].quantity_after == 10.0
    assert preview.transactions[0].price_after == 10.0
