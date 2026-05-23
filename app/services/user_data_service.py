"""Delete all portfolio data for a user while keeping their login account."""

from __future__ import annotations

from typing import Dict, List

from sqlalchemy import or_
from sqlmodel import Session, delete, select

from app.models.models import (
    Asset,
    CorporateAction,
    ImportBatch,
    ImportBatchItem,
    Snapshot,
    SnapshotDetail,
    Transaction,
    UserProfile,
)
from app.services.ai_insights_cache import clear_user_insights_cache
from app.services.news_service import clear_user_news_cache
from app.services.snapshot_rebuild_jobs import clear_snapshot_rebuild_state


def erase_all_user_data(session: Session, user_id: int) -> Dict[str, int]:
    """
    Remove every portfolio-related row for ``user_id``.

    The ``User`` row (username / password) is kept. ``UserProfile`` is reset to defaults.
    Returns counts of deleted rows by table.
    """
    asset_ids: List[int] = [
        asset.id
        for asset in session.exec(select(Asset).where(Asset.user_id == user_id)).all()
        if asset.id is not None
    ]
    batch_ids: List[int] = [
        batch.id
        for batch in session.exec(select(ImportBatch).where(ImportBatch.user_id == user_id)).all()
        if batch.id is not None
    ]
    snapshot_ids: List[int] = [
        snap.id
        for snap in session.exec(select(Snapshot).where(Snapshot.user_id == user_id)).all()
        if snap.id is not None
    ]

    deleted: Dict[str, int] = {
        "import_batch_items": 0,
        "transactions": 0,
        "snapshot_details": 0,
        "corporate_actions": 0,
        "snapshots": 0,
        "assets": 0,
        "import_batches": 0,
        "profile_reset": 0,
    }

    if batch_ids:
        result = session.exec(delete(ImportBatchItem).where(ImportBatchItem.batch_id.in_(batch_ids)))
        deleted["import_batch_items"] = result.rowcount or 0

    if asset_ids:
        result = session.exec(delete(Transaction).where(Transaction.asset_id.in_(asset_ids)))
        deleted["transactions"] = result.rowcount or 0

    detail_filters = []
    if snapshot_ids:
        detail_filters.append(SnapshotDetail.snapshot_id.in_(snapshot_ids))
    if asset_ids:
        detail_filters.append(SnapshotDetail.asset_id.in_(asset_ids))
    if detail_filters:
        result = session.exec(delete(SnapshotDetail).where(or_(*detail_filters)))
        deleted["snapshot_details"] = result.rowcount or 0

    result = session.exec(delete(CorporateAction).where(CorporateAction.user_id == user_id))
    deleted["corporate_actions"] = result.rowcount or 0

    result = session.exec(delete(Snapshot).where(Snapshot.user_id == user_id))
    deleted["snapshots"] = result.rowcount or 0

    result = session.exec(delete(Asset).where(Asset.user_id == user_id))
    deleted["assets"] = result.rowcount or 0

    result = session.exec(delete(ImportBatch).where(ImportBatch.user_id == user_id))
    deleted["import_batches"] = result.rowcount or 0

    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == user_id)
    ).first()
    if profile:
        session.delete(profile)
        deleted["profile_reset"] = 1

    session.commit()

    clear_user_insights_cache(user_id)
    clear_user_news_cache(user_id)
    clear_snapshot_rebuild_state(user_id)

    return deleted
