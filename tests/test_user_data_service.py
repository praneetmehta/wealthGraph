from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.api.profile_router import erase_user_data
from app.models.models import (
    Asset,
    ImportBatch,
    ImportBatchItem,
    Snapshot,
    SnapshotDetail,
    Transaction,
    User,
    UserProfile,
)
from app.schemas.profile import EraseUserDataRequest, ERASE_USER_DATA_CONFIRMATION_PHRASE
from app.services.user_data_service import erase_all_user_data


@pytest.mark.asyncio
async def test_erase_all_user_data_removes_portfolio_rows(session):
    user = User(username="wipe_me", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Savings",
        currency="USD",
        asset_metadata={"value": 1000.0},
    )
    session.add(asset)
    session.flush()

    session.add(
        Transaction(
            asset_id=asset.id,
            transaction_type="buy",
            quantity=1,
            price_per_unit=1000,
            currency="USD",
        )
    )
    batch = ImportBatch(user_id=user.id, source="csv_studio")
    session.add(batch)
    session.flush()
    session.add(
        ImportBatchItem(
            batch_id=batch.id,
            action="asset_created",
            asset_id=asset.id,
            preview_json={"identifier": "x"},
        )
    )
    snap = Snapshot(user_id=user.id, total_value=1000, currency="USD", timestamp=datetime.now(timezone.utc))
    session.add(snap)
    session.flush()
    session.add(
        SnapshotDetail(
            snapshot_id=snap.id,
            asset_id=asset.id,
            recorded_value=1000,
            currency="USD",
        )
    )
    session.add(
        UserProfile(
            user_id=user.id,
            onboarding_complete=True,
            preference_vector={"goal": "growth"},
        )
    )
    session.commit()

    deleted = erase_all_user_data(session, user.id)

    assert deleted["assets"] == 1
    assert deleted["transactions"] == 1
    assert deleted["snapshots"] == 1
    assert deleted["snapshot_details"] == 1
    assert deleted["import_batches"] == 1
    assert deleted["import_batch_items"] == 1
    assert deleted["profile_reset"] == 1

    assert session.exec(select(Asset).where(Asset.user_id == user.id)).all() == []
    assert session.exec(select(UserProfile).where(UserProfile.user_id == user.id)).first() is None
    assert session.get(User, user.id) is not None


@pytest.mark.asyncio
async def test_erase_user_data_requires_exact_confirmation(session):
    user = User(username="confirm_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    with pytest.raises(HTTPException) as exc:
        await erase_user_data(
            EraseUserDataRequest(confirmation="wrong phrase"),
            current_user=user,
            session=session,
        )
    assert exc.value.status_code == 400

    session.add(
        Asset(
            user_id=user.id,
            module_type="manual",
            friendly_name="Cash",
            currency="USD",
            asset_metadata={"value": 1.0},
        )
    )
    session.commit()

    result = await erase_user_data(
        EraseUserDataRequest(confirmation=ERASE_USER_DATA_CONFIRMATION_PHRASE),
        current_user=user,
        session=session,
    )
    assert "erased" in result.message.lower()
    assert result.deleted["assets"] == 1
    assert session.exec(select(Asset).where(Asset.user_id == user.id)).all() == []
