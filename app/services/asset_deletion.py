"""Delete an asset and all rows that reference it."""

from __future__ import annotations

from sqlalchemy import or_
from sqlmodel import Session, delete, select

from app.models.models import (
    Asset,
    CorporateAction,
    ImportBatchItem,
    SnapshotDetail,
    Transaction,
)


def delete_asset_cascade(session: Session, asset: Asset) -> None:
    """Remove an asset together with transactions and dependent rows."""
    if asset.id is None:
        return

    asset_id = asset.id
    tx_ids = [
        tx.id
        for tx in session.exec(select(Transaction).where(Transaction.asset_id == asset_id)).all()
        if tx.id is not None
    ]

    item_filters = [ImportBatchItem.asset_id == asset_id]
    if tx_ids:
        item_filters.append(ImportBatchItem.transaction_id.in_(tx_ids))
    session.exec(delete(ImportBatchItem).where(or_(*item_filters)))

    session.exec(delete(Transaction).where(Transaction.asset_id == asset_id))
    session.exec(delete(SnapshotDetail).where(SnapshotDetail.asset_id == asset_id))
    session.exec(delete(CorporateAction).where(CorporateAction.asset_id == asset_id))
    session.delete(asset)
