"""Import batch finalize (deferred snapshot rebuild) tests."""

from datetime import datetime, timezone

import pytest
from sqlmodel import Session, select

from app.models.models import ImportBatch, User
from app.services.import_batch_service import create_import_batch, finalize_import_batch, undo_import_batch


def _user(session: Session) -> User:
    user = User(username="finalize_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_finalize_minor_import_does_not_schedule_rebuild(session: Session, monkeypatch):
    user = _user(session)
    scheduled: list[int] = []

    monkeypatch.setattr(
        "app.services.snapshot_rebuild_jobs.schedule_snapshot_rebuild_after_import",
        lambda user_id, **kwargs: scheduled.append(user_id),
    )

    batch = create_import_batch(
        session,
        user_id=user.id,
        summary={
            "created_assets": 0,
            "added_transactions": 1,
            "snapshot_impact": "minor",
            "snapshot_rebuild_auto": False,
            "snapshot_rebuild_recommended": True,
        },
    )
    session.commit()

    result, err = finalize_import_batch(session, user, batch.id)
    assert err is None
    assert result["snapshot_rebuild_scheduled"] is False
    assert result["already_finalized"] is False
    assert scheduled == []


@pytest.mark.asyncio
async def test_finalize_substantial_import_auto_schedules_rebuild(session: Session, monkeypatch):
    user = _user(session)
    scheduled: list[int] = []

    monkeypatch.setattr(
        "app.services.snapshot_rebuild_jobs.schedule_snapshot_rebuild_after_import",
        lambda user_id, **kwargs: scheduled.append(user_id),
    )

    batch = create_import_batch(
        session,
        user_id=user.id,
        summary={
            "created_assets": 2,
            "added_transactions": 8,
            "snapshot_impact": "substantial",
            "snapshot_rebuild_auto": True,
        },
    )
    session.commit()

    result, err = finalize_import_batch(session, user, batch.id)
    assert err is None
    assert result["snapshot_rebuild_scheduled"] is True
    assert scheduled == [user.id]


@pytest.mark.asyncio
async def test_finalize_manual_rebuild_request(session: Session, monkeypatch):
    user = _user(session)
    scheduled: list[int] = []

    monkeypatch.setattr(
        "app.services.snapshot_rebuild_jobs.schedule_snapshot_rebuild_after_import",
        lambda user_id, **kwargs: scheduled.append(user_id),
    )

    batch = create_import_batch(
        session,
        user_id=user.id,
        summary={
            "created_assets": 0,
            "added_transactions": 1,
            "snapshot_impact": "minor",
            "snapshot_rebuild_auto": False,
        },
    )
    session.commit()

    result, err = finalize_import_batch(session, user, batch.id, rebuild_snapshots=True)
    assert err is None
    assert result["snapshot_rebuild_scheduled"] is True
    assert scheduled == [user.id]


@pytest.mark.asyncio
async def test_finalize_is_idempotent(session: Session, monkeypatch):
    user = _user(session)
    scheduled: list[int] = []

    monkeypatch.setattr(
        "app.services.snapshot_rebuild_jobs.schedule_snapshot_rebuild_after_import",
        lambda user_id, **kwargs: scheduled.append(user_id),
    )

    batch = create_import_batch(
        session,
        user_id=user.id,
        summary={
            "created_assets": 2,
            "added_transactions": 3,
            "snapshot_impact": "substantial",
            "snapshot_rebuild_auto": True,
        },
    )
    session.commit()

    result, err = finalize_import_batch(session, user, batch.id)
    assert err is None
    assert result["already_finalized"] is False
    assert scheduled == [user.id]

    result2, err2 = finalize_import_batch(session, user, batch.id)
    assert err2 is None
    assert result2["already_finalized"] is True
    assert scheduled == [user.id]


@pytest.mark.asyncio
async def test_finalize_skipped_for_undone_batch(session: Session, monkeypatch):
    user = _user(session)
    scheduled: list[int] = []

    monkeypatch.setattr(
        "app.services.snapshot_rebuild_jobs.schedule_snapshot_rebuild_after_import",
        lambda user_id, **kwargs: scheduled.append(user_id),
    )

    batch = create_import_batch(session, user_id=user.id, summary={"created_assets": 1, "added_transactions": 0})
    session.commit()

    batch.undone_at = datetime.now(timezone.utc)
    session.add(batch)
    session.commit()

    result, err = finalize_import_batch(session, user, batch.id)
    assert result is None
    assert err == "undone"
    assert scheduled == []


@pytest.mark.asyncio
async def test_undo_before_finalize_has_no_snapshot_lock(session: Session):
    user = _user(session)
    batch = create_import_batch(session, user_id=user.id, summary={"created_assets": 0, "added_transactions": 0})
    session.commit()

    result, err = await undo_import_batch(session, user, batch.id)
    assert err is None
    assert result.undone is True

    refreshed = session.exec(select(ImportBatch).where(ImportBatch.id == batch.id)).first()
    assert refreshed is not None
    assert refreshed.undone_at is not None
