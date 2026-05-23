"""Stock split / reverse split application, auto-fetch, and undo."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException
from sqlmodel import Session, select

from app.constants.asset_taxonomy import is_quantity_module
from app.models.models import Asset, CorporateAction, Transaction, User
from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES
from app.schemas.corporate_action import (
    AutoSplitApplyResponse,
    CorporateActionResponse,
    SplitTransactionPreview,
    StockSplitPreviewResponse,
)
from app.services.yfinance_client import YFinanceClient, preferred_yahoo_ticker
from app.services.currency_codes import is_valid_currency_code

logger = logging.getLogger(__name__)


def _ratio_label(numerator: float, denominator: float) -> str:
    num = int(numerator) if numerator == int(numerator) else numerator
    den = int(denominator) if denominator == int(denominator) else denominator
    return f"{num}-for-{den}"


def _action_type_for_multiplier(multiplier: float) -> str:
    return "stock_split" if multiplier >= 1.0 else "reverse_split"


def _normalize_effective_at(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _split_multiplier(numerator: float, denominator: float) -> float:
    if numerator <= 0 or denominator <= 0:
        raise ValueError("Split ratio must be positive")
    return numerator / denominator


def _ticker_for_asset(asset: Asset) -> Optional[str]:
    if asset.module_type not in YFINANCE_MODULE_TYPES:
        return None
    meta = asset.asset_metadata or {}
    raw = str(meta.get("ticker") or asset.identifier_key or "").strip()
    if not raw:
        return None
    currency_hint = asset.currency if is_valid_currency_code(asset.currency) else None
    return preferred_yahoo_ticker(raw, currency=currency_hint)


def _tx_snapshot(tx: Transaction) -> Dict[str, Any]:
    return {
        "id": tx.id,
        "quantity": tx.quantity,
        "price_per_unit": tx.price_per_unit,
        "purchase_price": tx.purchase_price,
        "realised_pnl": tx.realised_pnl,
        "import_hash": tx.import_hash,
    }


def _apply_multiplier_to_tx(tx: Transaction, multiplier: float) -> None:
    tx.quantity = round(tx.quantity * multiplier, 8)
    tx.price_per_unit = round(tx.price_per_unit / multiplier, 8)
    if tx.purchase_price is not None:
        tx.purchase_price = round(tx.purchase_price / multiplier, 8)


def _restore_tx_from_snapshot(tx: Transaction, snapshot: Dict[str, Any]) -> None:
    tx.quantity = float(snapshot["quantity"])
    tx.price_per_unit = float(snapshot["price_per_unit"])
    tx.purchase_price = snapshot.get("purchase_price")
    tx.realised_pnl = snapshot.get("realised_pnl")
    tx.import_hash = snapshot.get("import_hash")


def _affected_transactions(
    session: Session,
    asset_id: int,
    effective_at: datetime,
) -> List[Transaction]:
    effective_at = _normalize_effective_at(effective_at)
    rows = session.exec(
        select(Transaction)
        .where(Transaction.asset_id == asset_id)
        .order_by(Transaction.timestamp)
    ).all()
    return [tx for tx in rows if _normalize_effective_at(tx.timestamp) < effective_at]


def preview_stock_split(
    session: Session,
    user_id: int,
    asset_id: int,
    *,
    effective_at: datetime,
    ratio_numerator: float,
    ratio_denominator: float = 1.0,
) -> StockSplitPreviewResponse:
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == user_id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not is_quantity_module(asset.module_type):
        raise HTTPException(status_code=400, detail="Splits apply to share-based assets only")

    multiplier = _split_multiplier(ratio_numerator, ratio_denominator)
    effective_at = _normalize_effective_at(effective_at)
    ticker = _ticker_for_asset(asset) or asset.friendly_name

    previews: List[SplitTransactionPreview] = []
    for tx in _affected_transactions(session, asset_id, effective_at):
        previews.append(
            SplitTransactionPreview(
                transaction_id=tx.id,
                timestamp=tx.timestamp,
                transaction_type=tx.transaction_type,
                quantity_before=tx.quantity,
                price_before=tx.price_per_unit,
                quantity_after=round(tx.quantity * multiplier, 8),
                price_after=round(tx.price_per_unit / multiplier, 8),
            )
        )

    return StockSplitPreviewResponse(
        asset_id=asset_id,
        ticker=ticker,
        action_type=_action_type_for_multiplier(multiplier),
        effective_at=effective_at,
        ratio_label=_ratio_label(ratio_numerator, ratio_denominator),
        multiplier=multiplier,
        affected_count=len(previews),
        transactions=previews,
    )


def apply_stock_split(
    session: Session,
    user_id: int,
    asset_id: int,
    *,
    effective_at: datetime,
    ratio_numerator: float,
    ratio_denominator: float = 1.0,
    source: str = "manual",
    external_id: Optional[str] = None,
    note: Optional[str] = None,
    skip_if_exists: bool = True,
) -> Optional[CorporateAction]:
    """Apply split to all transactions before effective_at. import_hash is preserved."""
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == user_id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not is_quantity_module(asset.module_type):
        raise HTTPException(status_code=400, detail="Splits apply to share-based assets only")

    effective_at = _normalize_effective_at(effective_at)
    multiplier = _split_multiplier(ratio_numerator, ratio_denominator)
    ticker = _ticker_for_asset(asset) or ""

    if external_id and skip_if_exists:
        existing = session.exec(
            select(CorporateAction).where(
                CorporateAction.external_id == external_id,
                CorporateAction.undone_at.is_(None),
            )
        ).first()
        if existing:
            return None

    affected = _affected_transactions(session, asset_id, effective_at)
    if not affected:
        return None

    undo_snapshots = [_tx_snapshot(tx) for tx in affected]
    for tx in affected:
        _apply_multiplier_to_tx(tx, multiplier)
        session.add(tx)

    from app.api.asset_router import _recompute_position

    remaining = session.exec(
        select(Transaction).where(Transaction.asset_id == asset_id)
    ).all()
    asset.asset_metadata = _recompute_position(
        asset.asset_metadata or {},
        remaining,
        asset.module_type,
    )
    session.add(asset)

    action = CorporateAction(
        user_id=user_id,
        asset_id=asset_id,
        action_type=_action_type_for_multiplier(multiplier),
        effective_at=effective_at,
        ratio_numerator=ratio_numerator,
        ratio_denominator=ratio_denominator,
        ticker=ticker,
        source=source,
        external_id=external_id,
        note=note,
        undo_json={"transactions": undo_snapshots},
    )
    session.add(action)
    session.flush()
    return action


def undo_corporate_action(session: Session, user: User, action_id: int) -> CorporateAction:
    action = session.exec(
        select(CorporateAction).where(
            CorporateAction.id == action_id,
            CorporateAction.user_id == user.id,
        )
    ).first()
    if not action:
        raise HTTPException(status_code=404, detail="Corporate action not found")
    if action.undone_at is not None:
        raise HTTPException(status_code=400, detail="Corporate action already undone")

    asset = session.get(Asset, action.asset_id)
    if not asset or asset.user_id != user.id:
        raise HTTPException(status_code=404, detail="Asset not found")

    for snapshot in action.undo_json.get("transactions", []):
        tx = session.get(Transaction, snapshot.get("id"))
        if tx and tx.asset_id == action.asset_id:
            _restore_tx_from_snapshot(tx, snapshot)
            session.add(tx)

    from app.api.asset_router import _recompute_position

    remaining = session.exec(
        select(Transaction).where(Transaction.asset_id == action.asset_id)
    ).all()
    asset.asset_metadata = _recompute_position(
        asset.asset_metadata or {},
        remaining,
        asset.module_type,
    )
    session.add(asset)

    action.undone_at = datetime.now(timezone.utc)
    session.add(action)
    session.flush()
    return action


def list_corporate_actions(
    session: Session,
    user_id: int,
    asset_id: Optional[int] = None,
) -> List[CorporateActionResponse]:
    stmt = select(CorporateAction).where(CorporateAction.user_id == user_id)
    if asset_id is not None:
        stmt = stmt.where(CorporateAction.asset_id == asset_id)
    stmt = stmt.order_by(CorporateAction.effective_at.desc())
    rows = session.exec(stmt).all()
    return [
        CorporateActionResponse(
            id=row.id,
            asset_id=row.asset_id,
            action_type=row.action_type,
            effective_at=row.effective_at,
            ratio_numerator=row.ratio_numerator,
            ratio_denominator=row.ratio_denominator,
            ratio_label=_ratio_label(row.ratio_numerator, row.ratio_denominator),
            ticker=row.ticker,
            source=row.source,
            note=row.note,
            created_at=row.created_at,
            undone_at=row.undone_at,
            affected_transactions=len(row.undo_json.get("transactions", [])),
        )
        for row in rows
        if row.id is not None
    ]


def _external_split_id(ticker: str, effective_at: datetime) -> str:
    day = _normalize_effective_at(effective_at).date().isoformat()
    return f"{ticker.upper()}:{day}"


def _action_to_response(action: CorporateAction) -> CorporateActionResponse:
    return CorporateActionResponse(
        id=action.id,
        asset_id=action.asset_id,
        action_type=action.action_type,
        effective_at=action.effective_at,
        ratio_numerator=action.ratio_numerator,
        ratio_denominator=action.ratio_denominator,
        ratio_label=_ratio_label(action.ratio_numerator, action.ratio_denominator),
        ticker=action.ticker,
        source=action.source,
        note=action.note,
        created_at=action.created_at,
        undone_at=action.undone_at,
        affected_transactions=len(action.undo_json.get("transactions", [])),
    )


async def apply_yahoo_splits_for_asset_up_to(
    session: Session,
    user_id: int,
    asset_id: int,
    as_of: datetime,
    *,
    source: str = "auto",
) -> List[CorporateAction]:
    """Apply Yahoo splits for one asset with effective date on or before ``as_of``."""
    asset = session.get(Asset, asset_id)
    if not asset or asset.user_id != user_id:
        return []
    if asset.module_type not in YFINANCE_MODULE_TYPES:
        return []
    ticker = _ticker_for_asset(asset)
    if not ticker:
        return []

    as_of = _normalize_effective_at(as_of)
    splits = await YFinanceClient.get_stock_splits(ticker)
    applied: List[CorporateAction] = []
    for effective_at, multiplier in splits:
        if _normalize_effective_at(effective_at) > as_of:
            continue
        if multiplier <= 0:
            continue
        numerator = multiplier
        denominator = 1.0
        external_id = _external_split_id(ticker, effective_at)
        if not _affected_transactions(session, asset_id, effective_at):
            continue
        action = apply_stock_split(
            session,
            user_id,
            asset_id,
            effective_at=effective_at,
            ratio_numerator=numerator,
            ratio_denominator=denominator,
            source=source,
            external_id=external_id,
            note=f"Auto-applied from Yahoo Finance ({_ratio_label(numerator, denominator)})",
            skip_if_exists=True,
        )
        if action is not None:
            applied.append(action)
    return applied


async def auto_apply_splits_for_user(
    session: Session,
    user_id: int,
    *,
    source: str = "auto",
) -> AutoSplitApplyResponse:
    """Fetch Yahoo splits for held tickers and apply any not yet recorded."""
    assets = session.exec(
        select(Asset).where(Asset.user_id == user_id)
    ).all()

    applied_actions: List[CorporateActionResponse] = []
    applied = 0
    skipped = 0
    as_of = datetime.now(timezone.utc)

    for asset in assets:
        if asset.id is None or asset.module_type not in YFINANCE_MODULE_TYPES:
            continue
        ticker = _ticker_for_asset(asset)
        if not ticker:
            continue

        actions = await apply_yahoo_splits_for_asset_up_to(
            session,
            user_id,
            asset.id,
            as_of,
            source=source,
        )
        if not actions:
            skipped += 1
            continue
        applied += len(actions)
        applied_actions.extend(_action_to_response(action) for action in actions)

    return AutoSplitApplyResponse(applied=applied, skipped=skipped, actions=applied_actions)


async def auto_apply_splits_for_asset_after_transaction(
    session: Session,
    user_id: int,
    asset_id: int,
    *,
    as_of: Optional[datetime] = None,
) -> int:
    """Apply Yahoo splits through ``as_of`` after a transaction is added or edited."""
    effective = _normalize_effective_at(as_of or datetime.now(timezone.utc))
    actions = await apply_yahoo_splits_for_asset_up_to(
        session,
        user_id,
        asset_id,
        effective,
        source="auto",
    )
    return len(actions)
