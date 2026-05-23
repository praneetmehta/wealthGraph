import pytest
from sqlmodel import select

from app.models.models import Asset, Snapshot, SnapshotDetail, User
from app.services.snapshot_service import SnapshotService


@pytest.mark.asyncio
async def test_snapshot_with_manual_and_liability(session):
    user = User(username="test_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    manual_asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Cash",
        asset_metadata={"value": 1000.0}
    )
    liability_asset = Asset(
        user_id=user.id,
        module_type="liability",
        friendly_name="Debt",
        asset_metadata={"name": "Debt", "amount": 300.0}
    )
    session.add(manual_asset)
    session.add(liability_asset)
    session.commit()
    session.refresh(manual_asset)
    session.refresh(liability_asset)

    service = SnapshotService(session=session)
    snapshot = await service.create_snapshot(user.id)

    assert snapshot.total_value == 700.0

    details = session.exec(select(SnapshotDetail).where(SnapshotDetail.snapshot_id == snapshot.id)).all()
    assert len(details) == 2
    detail_values = {d.asset_id: d.recorded_value for d in details}
    assert detail_values[manual_asset.id] == 1000.0
    assert detail_values[liability_asset.id] == -300.0


@pytest.mark.asyncio
async def test_get_history(session):
    user = User(username="test_user_history", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    service = SnapshotService(session=session)

    for i in range(3):
        await service.create_snapshot(user.id)

    history = await service.get_history(user.id)
    assert len(history) == 3


@pytest.mark.asyncio
async def test_create_snapshot_with_yfinance_asset(session):
    user = User(username="snapshot_stock_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    session.add(
        Asset(
            user_id=user.id,
            module_type="stock",
            friendly_name="Apple",
            currency="USD",
            asset_metadata={"ticker": "AAPL", "quantity": 10.0, "buy_price": 150.0},
        )
    )
    session.commit()

    service = SnapshotService(session=session)
    snapshot = await service.create_snapshot(user.id)

    assert snapshot.id is not None
    assert snapshot.total_value > 0
