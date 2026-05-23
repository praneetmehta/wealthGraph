import pytest
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, patch

from sqlmodel import select

from app.models.models import Asset, Snapshot, SnapshotDetail, Transaction, User
from app.services.historical_snapshot_service import (
    _month_end_dates,
    _year_end_dates,
    rebuild_historical_snapshots,
)
from app.services.snapshot_service import SnapshotService


def test_month_end_dates_includes_boundaries():
    start = date(2024, 1, 15)
    end = date(2024, 3, 31)
    points = _month_end_dates(start, end)
    assert [p.date() for p in points] == [date(2024, 1, 31), date(2024, 2, 29), date(2024, 3, 31)]


def test_year_end_dates():
    start = date(2022, 6, 1)
    end = date(2024, 2, 1)
    points = _year_end_dates(start, end)
    assert [p.date() for p in points] == [date(2022, 12, 31), date(2023, 12, 31)]


@pytest.mark.asyncio
async def test_delete_snapshot_removes_details(session):
    user = User(username="snap_delete", password_hash="hash")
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

    snapshot = Snapshot(user_id=user.id, total_value=1000.0, currency="USD")
    session.add(snapshot)
    session.flush()
    session.add(
        SnapshotDetail(
            snapshot_id=snapshot.id,
            asset_id=asset.id,
            recorded_value=1000.0,
            currency="USD",
        )
    )
    session.commit()
    session.refresh(snapshot)

    service = SnapshotService(session=session)
    service.delete_snapshot(user.id, snapshot.id)

    assert session.get(Snapshot, snapshot.id) is None
    assert session.exec(select(SnapshotDetail)).all() == []


@pytest.mark.asyncio
async def test_rebuild_historical_snapshots_monthly_manual_asset(session):
    user = User(username="snap_backfill", password_hash="hash")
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

    session.add(
        Transaction(
            asset_id=asset.id,
            transaction_type="buy",
            quantity=1.0,
            price_per_unit=1000.0,
            currency="USD",
            timestamp=datetime(2024, 1, 10, tzinfo=timezone.utc),
        )
    )
    session.commit()

    with patch(
        "app.services.historical_snapshot_service._value_holdings",
        new_callable=AsyncMock,
        return_value=[(asset.id, 1000.0, "USD")],
    ):
        created = await rebuild_historical_snapshots(
            session,
            user.id,
            interval="monthly",
            span=3,
            from_date=date(2024, 1, 1),
        )

    assert created >= 1
    snapshots = session.exec(select(Snapshot).where(Snapshot.user_id == user.id)).all()
    assert len(snapshots) == created
