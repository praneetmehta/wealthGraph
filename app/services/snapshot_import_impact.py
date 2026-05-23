"""Heuristics for whether a CSV import should trigger snapshot rebuild."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from app.models.models import ImportBatchItem

SnapshotImpactLevel = Literal["none", "minor", "substantial"]

SUBSTANTIAL_TX_COUNT = 10
SUBSTANTIAL_NEW_ASSETS = 3
SUBSTANTIAL_OLD_TRADES_DAYS = 365
SUBSTANTIAL_OLD_TRADES_MIN_COUNT = 3
HISTORY_LOOKBACK_DAYS = 7


def _parse_trade_date(raw: Any) -> Optional[date]:
    if raw is None:
        return None
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, str):
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None
    return None


def assess_import_snapshot_impact(items: List[ImportBatchItem]) -> Dict[str, Any]:
    """
    Decide whether snapshot rebuild should be offered or auto-started after import.

    Returns keys stored on the import batch summary:
    - snapshot_impact: none | minor | substantial
    - snapshot_rebuild_recommended
    - snapshot_rebuild_auto
    - snapshot_rebuild_from_date (ISO date, earliest affected trade)
    - snapshot_imported_count
    """
    imported = [
        item
        for item in items
        if item.action in {"asset_created", "transaction_added"} and item.transaction_id
    ]
    if not imported:
        return {
            "snapshot_impact": "none",
            "snapshot_rebuild_recommended": False,
            "snapshot_rebuild_auto": False,
            "snapshot_rebuild_from_date": None,
            "snapshot_imported_count": 0,
        }

    today = date.today()
    trade_dates: List[date] = []
    new_assets = 0
    for item in imported:
        if item.asset_created:
            new_assets += 1
        preview = item.preview_json or {}
        parsed = _parse_trade_date(preview.get("trade_date"))
        if parsed is not None:
            trade_dates.append(parsed)

    count = len(imported)
    earliest = min(trade_dates) if trade_dates else today
    days_in_past = max((today - earliest).days, 0)
    current_month_start = today.replace(day=1)
    affects_history = any(
        trade_date < current_month_start or (today - trade_date).days > HISTORY_LOOKBACK_DAYS
        for trade_date in trade_dates
    ) if trade_dates else count > 0

    substantial = (
        count >= SUBSTANTIAL_TX_COUNT
        or new_assets >= SUBSTANTIAL_NEW_ASSETS
        or (
            days_in_past >= SUBSTANTIAL_OLD_TRADES_DAYS
            and count >= SUBSTANTIAL_OLD_TRADES_MIN_COUNT
        )
        or (days_in_past >= 180 and count >= 5)
    )

    if not affects_history:
        level: SnapshotImpactLevel = "none"
        recommended = False
        auto = False
    elif substantial:
        level = "substantial"
        recommended = True
        auto = True
    else:
        level = "minor"
        recommended = True
        auto = False

    return {
        "snapshot_impact": level,
        "snapshot_rebuild_recommended": recommended,
        "snapshot_rebuild_auto": auto,
        "snapshot_rebuild_from_date": earliest.isoformat() if trade_dates else None,
        "snapshot_imported_count": count,
    }
