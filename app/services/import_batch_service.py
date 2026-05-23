"""Import batch persistence and undo."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlmodel import Session, select

from app.models.models import Asset, ImportBatch, ImportBatchItem, Transaction, User
from app.schemas.csv_import import CsvImportCommitResponse, CsvImportPreviewRow, ImportBatchItemResponse


def create_import_batch(
    session: Session,
    *,
    user_id: int,
    source: str = "csv",
    summary: Optional[Dict[str, Any]] = None,
) -> ImportBatch:
    batch = ImportBatch(user_id=user_id, source=source, summary_json=summary or {})
    session.add(batch)
    session.flush()
    return batch


def record_batch_item(
    session: Session,
    *,
    batch_id: int,
    row: CsvImportPreviewRow,
    action: str,
    asset_id: Optional[int] = None,
    transaction_id: Optional[int] = None,
    asset_created: bool = False,
) -> ImportBatchItem:
    item = ImportBatchItem(
        batch_id=batch_id,
        row_number=row.row_number,
        action=action,
        asset_id=asset_id,
        transaction_id=transaction_id,
        asset_created=asset_created,
        preview_json=row.model_dump(mode="json"),
    )
    session.add(item)
    return item


def batch_items_to_response(items: List[ImportBatchItem]) -> List[ImportBatchItemResponse]:
    return [
        ImportBatchItemResponse(
            row_number=item.row_number,
            action=item.action,
            asset_id=item.asset_id,
            transaction_id=item.transaction_id,
            asset_created=item.asset_created,
            identifier=item.preview_json.get("identifier", ""),
            friendly_name=item.preview_json.get("friendly_name", ""),
            module_type=item.preview_json.get("module_type", ""),
            transaction_type=item.preview_json.get("transaction_type", ""),
            quantity=float(item.preview_json.get("quantity") or 0),
            price_per_unit=float(item.preview_json.get("price_per_unit") or 0),
            currency=item.preview_json.get("currency", ""),
            trade_date=item.preview_json.get("trade_date"),
        )
        for item in items
    ]


async def undo_import_batch(
    session: Session,
    user: User,
    batch_id: int,
) -> Tuple[CsvImportCommitResponse, Optional[str]]:
    """
    Reverse an import batch: delete imported transactions and assets created by the batch.

    Returns (summary_response, error_message).
    """
    from app.services.snapshot_rebuild_jobs import wait_for_snapshot_rebuild_idle

    if user.id is not None and not await wait_for_snapshot_rebuild_idle(user.id):
        return CsvImportCommitResponse(
            created_assets=0,
            added_transactions=0,
            skipped=0,
            errors=["Snapshot sync is still running — try undo again in a moment"],
        ), "snapshot_busy"

    batch = session.exec(
        select(ImportBatch).where(ImportBatch.id == batch_id, ImportBatch.user_id == user.id)
    ).first()
    if not batch:
        return CsvImportCommitResponse(
            created_assets=0,
            added_transactions=0,
            skipped=0,
            errors=[f"Import batch {batch_id} not found"],
        ), "not_found"
    if batch.undone_at is not None:
        return CsvImportCommitResponse(
            created_assets=0,
            added_transactions=0,
            skipped=0,
            errors=["This import was already undone"],
            batch_id=batch_id,
            undone=True,
        ), "already_undone"

    items = session.exec(
        select(ImportBatchItem).where(ImportBatchItem.batch_id == batch_id)
    ).all()

    tx_ids = [item.transaction_id for item in items if item.transaction_id]
    created_asset_ids = {
        item.asset_id for item in items if item.asset_created and item.asset_id
    }
    touched_asset_ids = {
        item.asset_id for item in items if item.asset_id and item.action == "transaction_added"
    }

    deleted_tx = 0
    with session.no_autoflush:
        for tx_id in tx_ids:
            tx = session.get(Transaction, tx_id)
            if tx:
                session.delete(tx)
                deleted_tx += 1

        session.flush()

        deleted_assets = 0
        for asset_id in created_asset_ids:
            asset = session.exec(
                select(Asset).where(Asset.id == asset_id, Asset.user_id == user.id)
            ).first()
            if not asset:
                continue
            remaining = session.exec(
                select(Transaction).where(Transaction.asset_id == asset_id)
            ).all()
            if remaining:
                continue
            session.delete(asset)
            deleted_assets += 1

        session.flush()

    recomputed = 0
    from app.api.asset_router import _recompute_position

    for asset_id in touched_asset_ids - created_asset_ids:
        asset = session.exec(
            select(Asset).where(Asset.id == asset_id, Asset.user_id == user.id)
        ).first()
        if not asset:
            continue
        remaining = session.exec(
            select(Transaction).where(Transaction.asset_id == asset_id)
        ).all()
        asset.asset_metadata = _recompute_position(
            asset.asset_metadata or {},
            remaining,
            asset.module_type,
        )
        session.add(asset)
        recomputed += 1

    batch.undone_at = datetime.now(timezone.utc)
    batch.summary_json = {
        **(batch.summary_json or {}),
        "undone": True,
        "deleted_transactions": deleted_tx,
        "deleted_assets": deleted_assets,
        "recomputed_assets": recomputed,
    }
    session.add(batch)
    session.commit()

    return CsvImportCommitResponse(
        created_assets=-deleted_assets,
        added_transactions=-deleted_tx,
        skipped=0,
        errors=[],
        batch_id=batch_id,
        undone=True,
        recomputed_assets=recomputed,
    ), None


def finalize_import_batch(
    session: Session,
    user: User,
    batch_id: int,
    *,
    rebuild_snapshots: bool = False,
) -> Tuple[Optional[dict], Optional[str]]:
    """
    Mark an import batch accepted after the user closes the import dialog.

    Snapshot rebuild runs only when ``rebuild_snapshots`` is True or the import
    impact was assessed as substantial (auto).
    """
    batch = session.exec(
        select(ImportBatch).where(ImportBatch.id == batch_id, ImportBatch.user_id == user.id)
    ).first()
    if not batch:
        return None, "not_found"
    if batch.undone_at is not None:
        return None, "undone"

    summary = dict(batch.summary_json or {})
    total_imported = int(summary.get("created_assets", 0)) + int(summary.get("added_transactions", 0))
    impact = str(summary.get("snapshot_impact") or "none")
    auto_rebuild = bool(summary.get("snapshot_rebuild_auto"))
    should_rebuild = rebuild_snapshots or auto_rebuild

    if total_imported <= 0:
        return {
            "snapshot_rebuild_scheduled": False,
            "already_finalized": True,
            "snapshot_impact": impact,
        }, None

    if summary.get("import_finalized"):
        return {
            "snapshot_rebuild_scheduled": bool(summary.get("snapshots_rebuild_scheduled")),
            "already_finalized": True,
            "snapshot_impact": impact,
        }, None

    summary["import_finalized"] = True
    if should_rebuild and user.id is not None:
        from datetime import date as date_cls

        from app.services.snapshot_rebuild_jobs import schedule_snapshot_rebuild_after_import

        from_date_raw = summary.get("snapshot_rebuild_from_date")
        from_date = None
        if isinstance(from_date_raw, str) and from_date_raw:
            try:
                from_date = date_cls.fromisoformat(from_date_raw[:10])
            except ValueError:
                from_date = None
        schedule_snapshot_rebuild_after_import(user.id, from_date=from_date)
        summary["snapshots_rebuild_scheduled"] = True

    batch.summary_json = summary
    session.add(batch)
    session.commit()

    return {
        "snapshot_rebuild_scheduled": should_rebuild,
        "already_finalized": False,
        "snapshot_impact": impact,
    }, None
