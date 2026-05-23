"""Rebuild historical portfolio snapshots from transaction history."""

from __future__ import annotations

import calendar
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Dict, List, Literal, Optional, Tuple

ProgressFn = Callable[[dict], None]

from sqlmodel import Session, delete, select

from app.constants.asset_taxonomy import is_quantity_module
from app.db.config import settings
from app.models.models import Asset, Snapshot, SnapshotDetail, Transaction
from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES, valuation_metadata
from app.services.currency_conversion import CurrencyConversionService
from app.services.registry import registry
from app.services.yfinance_client import YFinanceClient

logger = logging.getLogger(__name__)

SnapshotInterval = Literal["monthly", "yearly"]


def _month_end_dates(start: date, end: date) -> List[datetime]:
    """Return UTC timestamps for each month-end between start and end."""
    if start > end:
        return []
    cursor = date(start.year, start.month, 1)
    points: List[datetime] = []
    while cursor <= end:
        last_day = calendar.monthrange(cursor.year, cursor.month)[1]
        month_end = date(cursor.year, cursor.month, last_day)
        if month_end >= start and month_end <= end:
            points.append(
                datetime.combine(month_end, datetime.max.time().replace(microsecond=0), tzinfo=timezone.utc)
            )
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return points


def _year_end_dates(start: date, end: date) -> List[datetime]:
    """Return UTC timestamps for each calendar year-end between start and end."""
    if start > end:
        return []
    points: List[datetime] = []
    for year in range(start.year, end.year + 1):
        year_end = date(year, 12, 31)
        if year_end >= start and year_end <= end:
            points.append(
                datetime.combine(year_end, datetime.max.time().replace(microsecond=0), tzinfo=timezone.utc)
            )
    return points


def _subtract_months(value: date, months: int) -> date:
    year = value.year
    month = value.month - months
    while month <= 0:
        month += 12
        year -= 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _resolve_backfill_start(
    *,
    interval: SnapshotInterval,
    span: int,
    from_date: Optional[date],
) -> date:
    if from_date is not None:
        return from_date
    today = date.today()
    if interval == "yearly":
        return date(today.year - span, 1, 1)
    return _subtract_months(today, span)


def _first_transaction_date(session: Session, user_id: int) -> Optional[date]:
    rows = session.exec(
        select(Transaction, Asset)
        .join(Asset, Transaction.asset_id == Asset.id)
        .where(Asset.user_id == user_id)
        .order_by(Transaction.timestamp)
    ).all()
    if not rows:
        return None
    first_tx = rows[0][0]
    ts = first_tx.timestamp
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.date()


def _holdings_at(
    assets: List[Asset],
    transactions_by_asset: Dict[int, List[Transaction]],
    as_of: datetime,
) -> Dict[int, Tuple[str, str, dict]]:
    """Replay transactions to get asset metadata state at ``as_of``."""
    holdings: Dict[int, Tuple[str, str, dict]] = {}
    as_of = as_of if as_of.tzinfo else as_of.replace(tzinfo=timezone.utc)

    for asset in assets:
        if asset.id is None:
            continue
        meta = dict(asset.asset_metadata or {})
        txs = [
            tx for tx in transactions_by_asset.get(asset.id, [])
            if (tx.timestamp if tx.timestamp.tzinfo else tx.timestamp.replace(tzinfo=timezone.utc)) <= as_of
        ]
        txs.sort(key=lambda t: t.timestamp)

        if is_quantity_module(asset.module_type):
            qty = 0.0
            avg_cost = 0.0
            for tx in txs:
                if tx.transaction_type == "buy":
                    new_qty = qty + tx.quantity
                    avg_cost = ((qty * avg_cost) + (tx.quantity * tx.price_per_unit)) / new_qty if new_qty else 0.0
                    qty = new_qty
                elif tx.transaction_type == "sell":
                    qty = max(0.0, qty - tx.quantity)
            meta["quantity"] = round(qty, 8)
            meta["buy_price"] = round(avg_cost, 8)
        else:
            from app.api.asset_router import get_value_field

            field = get_value_field(asset.module_type)
            if field:
                total = 0.0
                for tx in txs:
                    delta = tx.quantity * tx.price_per_unit
                    if tx.transaction_type == "buy":
                        total += delta
                    elif tx.transaction_type == "sell":
                        total -= delta
                meta[field] = round(max(0.0, total), 8)

        if meta.get("quantity", 0) or not is_quantity_module(asset.module_type):
            holdings[asset.id] = (asset.module_type, asset.currency, meta)

    return holdings


async def _value_holdings(
    holdings: Dict[int, Tuple[str, str, dict]],
    as_of: datetime,
    target_currency: str,
    fx: CurrencyConversionService,
) -> List[Tuple[int, float, str]]:
    results: List[Tuple[int, float, str]] = []
    as_of_date = as_of.date()

    for asset_id, (module_type, currency, meta) in holdings.items():
        try:
            native_value: Optional[float] = None
            if module_type in YFINANCE_MODULE_TYPES:
                ticker = str(meta.get("ticker") or "").strip()
                if ticker and float(meta.get("quantity") or 0) > 0:
                    price = await YFinanceClient.get_historical_close(
                        ticker,
                        as_of_date,
                        currency=currency,
                    )
                    if price is not None:
                        native_value = price * float(meta.get("quantity") or 0)
            elif module_type == "mutual_fund":
                quantity = float(meta.get("quantity") or 0)
                if quantity > 0:
                    module = registry.get_module("mutual_fund")
                    nav = await module.get_historical_nav(meta, as_of_date)
                    if nav is not None:
                        native_value = nav * quantity
            elif module_type == "crypto":
                coin_id = str(meta.get("coin_id") or "").strip().lower()
                if coin_id and float(meta.get("quantity") or 0) > 0:
                    # Fall back to current price — historical crypto is out of scope for v1
                    module = registry.get_module("crypto")
                    unit = await module.get_unit_price(meta)
                    native_value = unit * float(meta.get("quantity") or 0)
            else:
                module = registry.get_module(module_type)
                native_value = await module.calculate_value(
                    valuation_metadata(meta, currency)
                )

            if native_value is None:
                continue
            converted = await fx.convert(native_value, currency, target_currency)
            results.append((asset_id, converted, target_currency))
        except Exception:
            logger.exception("Failed to value asset %s for snapshot at %s", asset_id, as_of)
    return results


def _emit_snapshot_progress(
    on_progress: Optional[ProgressFn],
    *,
    phase: str,
    progress: int,
    message: str,
    **extra: object,
) -> None:
    if not on_progress:
        return
    on_progress({
        "type": "progress",
        "phase": phase,
        "progress": progress,
        "message": message,
        **extra,
    })


async def rebuild_historical_snapshots(
    session: Session,
    user_id: int,
    *,
    interval: SnapshotInterval = "monthly",
    span: int = 12,
    from_date: Optional[date] = None,
    on_progress: Optional[ProgressFn] = None,
) -> int:
    """
    Create or replace historical snapshots derived from transaction history.

    ``interval`` controls month-end vs year-end points. ``span`` is the lookback
    window in months (monthly) or years (yearly) when ``from_date`` is omitted.

    Returns the number of snapshots written.
    """
    assets = list(session.exec(select(Asset).where(Asset.user_id == user_id)).all())
    if not assets:
        return 0

    all_txs = session.exec(
        select(Transaction)
        .join(Asset, Transaction.asset_id == Asset.id)
        .where(Asset.user_id == user_id)
    ).all()
    txs_by_asset: Dict[int, List[Transaction]] = {}
    for tx in all_txs:
        txs_by_asset.setdefault(tx.asset_id, []).append(tx)

    first_tx = from_date or _first_transaction_date(session, user_id) or date.today()
    start = max(first_tx, _resolve_backfill_start(interval=interval, span=span, from_date=from_date))
    end = date.today()

    if interval == "yearly":
        points = _year_end_dates(start, end)
    else:
        points = _month_end_dates(start, end)

    if not points:
        return 0

    cutoff = datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc)
    old_snapshots = session.exec(
        select(Snapshot).where(Snapshot.user_id == user_id, Snapshot.timestamp >= cutoff)
    ).all()
    for snap in old_snapshots:
        session.exec(delete(SnapshotDetail).where(SnapshotDetail.snapshot_id == snap.id))
        session.delete(snap)
    session.flush()

    fx = CurrencyConversionService()
    target = settings.DEFAULT_CURRENCY
    written = 0
    total_points = len(points)

    _emit_snapshot_progress(
        on_progress,
        phase="snapshots",
        progress=2,
        message=f"Building {total_points} historical snapshot(s)…",
        total=total_points,
        current=0,
    )

    for idx, as_of in enumerate(points, start=1):
        local_pct = 2 + int(96 * idx / max(total_points, 1))
        _emit_snapshot_progress(
            on_progress,
            phase="snapshots",
            progress=local_pct,
            message=f"Valuing portfolio at {as_of.date().isoformat()}… ({idx}/{total_points})",
            current=idx,
            total=total_points,
        )
        holdings = _holdings_at(assets, txs_by_asset, as_of)
        if not holdings:
            continue
        detail_values = await _value_holdings(holdings, as_of, target, fx)
        if not detail_values:
            continue

        total = sum(value for _, value, _ in detail_values)
        snapshot = Snapshot(
            user_id=user_id,
            total_value=total,
            currency=target,
            timestamp=as_of,
        )
        session.add(snapshot)
        session.flush()

        for asset_id, value, currency in detail_values:
            session.add(
                SnapshotDetail(
                    snapshot_id=snapshot.id,
                    asset_id=asset_id,
                    recorded_value=value,
                    currency=currency,
                )
            )
        written += 1

    session.flush()
    _emit_snapshot_progress(
        on_progress,
        phase="done",
        progress=100,
        message=f"Updated {written} snapshot{'s' if written != 1 else ''}",
        current=total_points,
        total=total_points,
    )
    return written


async def rebuild_monthly_snapshots(
    session: Session,
    user_id: int,
    *,
    from_date: Optional[date] = None,
    on_progress: Optional[ProgressFn] = None,
) -> int:
    """Create or replace month-end snapshots derived from transaction history."""
    if from_date is not None:
        return await rebuild_historical_snapshots(
            session,
            user_id,
            interval="monthly",
            span=120,
            from_date=from_date,
            on_progress=on_progress,
        )
    return await rebuild_historical_snapshots(
        session,
        user_id,
        interval="monthly",
        span=12,
        on_progress=on_progress,
    )
