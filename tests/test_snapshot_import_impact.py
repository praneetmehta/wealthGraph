"""Tests for CSV import snapshot impact heuristics."""

from datetime import date, timedelta

from app.models.models import ImportBatchItem
from app.services.snapshot_import_impact import assess_import_snapshot_impact


def _item(
    *,
    action: str = "transaction_added",
    trade_date: date | None = None,
    asset_created: bool = False,
    transaction_id: int = 1,
) -> ImportBatchItem:
    return ImportBatchItem(
        batch_id=1,
        row_number=1,
        action=action,
        transaction_id=transaction_id,
        asset_created=asset_created,
        preview_json={
            "trade_date": trade_date.isoformat() if trade_date else None,
        },
    )


def test_no_imported_items_is_none():
    result = assess_import_snapshot_impact([])
    assert result["snapshot_impact"] == "none"
    assert result["snapshot_rebuild_recommended"] is False
    assert result["snapshot_rebuild_auto"] is False


def test_single_recent_trade_is_none():
    today = date.today()
    result = assess_import_snapshot_impact([
        _item(trade_date=today, transaction_id=1),
    ])
    assert result["snapshot_impact"] == "none"
    assert result["snapshot_rebuild_recommended"] is False


def test_single_old_trade_is_minor_without_auto():
    old = date.today() - timedelta(days=120)
    result = assess_import_snapshot_impact([
        _item(trade_date=old, transaction_id=1),
    ])
    assert result["snapshot_impact"] == "minor"
    assert result["snapshot_rebuild_recommended"] is True
    assert result["snapshot_rebuild_auto"] is False
    assert result["snapshot_rebuild_from_date"] == old.isoformat()


def test_large_import_is_substantial():
    old = date.today() - timedelta(days=400)
    items = [
        _item(trade_date=old, transaction_id=i)
        for i in range(1, 11)
    ]
    result = assess_import_snapshot_impact(items)
    assert result["snapshot_impact"] == "substantial"
    assert result["snapshot_rebuild_auto"] is True
