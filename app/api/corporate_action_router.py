"""Corporate action API routes (stock splits)."""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.auth.security import get_current_active_user
from app.db.session import get_session
from app.models.models import User
from app.schemas.corporate_action import (
    AutoSplitApplyResponse,
    CorporateActionResponse,
    StockSplitPreviewRequest,
    StockSplitPreviewResponse,
)
from app.services.corporate_action_service import (
    apply_stock_split,
    auto_apply_splits_for_user,
    list_corporate_actions,
    preview_stock_split,
    undo_corporate_action,
)
from app.services.historical_snapshot_service import rebuild_monthly_snapshots

router = APIRouter(prefix="/assets", tags=["corporate-actions"])


@router.get("/{asset_id}/splits", response_model=List[CorporateActionResponse])
async def list_asset_splits(
    asset_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """List applied stock splits for an asset."""
    return list_corporate_actions(session, current_user.id, asset_id=asset_id)


@router.post("/{asset_id}/splits/preview", response_model=StockSplitPreviewResponse)
async def preview_asset_split(
    asset_id: int,
    body: StockSplitPreviewRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Preview how a split would adjust historical transactions."""
    return preview_stock_split(
        session,
        current_user.id,
        asset_id,
        effective_at=body.effective_at,
        ratio_numerator=body.ratio_numerator,
        ratio_denominator=body.ratio_denominator,
    )


@router.post("/{asset_id}/splits/apply", response_model=CorporateActionResponse)
async def apply_asset_split(
    asset_id: int,
    body: StockSplitPreviewRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Apply a stock split or reverse split to all prior transactions."""
    action = apply_stock_split(
        session,
        current_user.id,
        asset_id,
        effective_at=body.effective_at,
        ratio_numerator=body.ratio_numerator,
        ratio_denominator=body.ratio_denominator,
        source="manual",
        note=body.note,
        skip_if_exists=False,
    )
    if action is None:
        raise HTTPException(status_code=400, detail="No transactions before the effective date")

    await rebuild_monthly_snapshots(
        session,
        current_user.id,
        from_date=body.effective_at.date(),
    )
    session.commit()
    session.refresh(action)

    items = list_corporate_actions(session, current_user.id, asset_id=asset_id)
    match = next((item for item in items if item.id == action.id), None)
    if match:
        return match
    raise HTTPException(status_code=500, detail="Split applied but response unavailable")


@router.post("/splits/{action_id}/undo", response_model=CorporateActionResponse)
async def undo_split(
    action_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Undo a previously applied stock split."""
    action = undo_corporate_action(session, current_user, action_id)
    await rebuild_monthly_snapshots(
        session,
        current_user.id,
        from_date=action.effective_at.date(),
    )
    session.commit()
    items = list_corporate_actions(session, current_user.id, asset_id=action.asset_id)
    match = next((item for item in items if item.id == action.id), None)
    if match:
        return match
    raise HTTPException(status_code=500, detail="Undo completed but response unavailable")


@router.post("/splits/auto-apply", response_model=AutoSplitApplyResponse)
async def auto_apply_splits(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Fetch Yahoo split history for held tickers and apply missing splits."""
    result = await auto_apply_splits_for_user(session, current_user.id, source="auto")
    if result.applied:
        earliest: Optional[date] = None
        for item in result.actions:
            day = item.effective_at.date()
            if earliest is None or day < earliest:
                earliest = day
        if earliest:
            await rebuild_monthly_snapshots(session, current_user.id, from_date=earliest)
    session.commit()
    return result
