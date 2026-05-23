from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlmodel import Session

from app.db.session import get_session
from app.models.models import Snapshot, User
from app.services.snapshot_service import SnapshotService
from app.auth.security import get_current_active_user
from app.schemas.snapshots import (
    SnapshotBackfillRequest,
    SnapshotBackfillResponse,
    SnapshotHistoryResponse,
    SnapshotHistoryPoint,
    SnapshotRebuildStatusResponse,
)
from app.services.historical_snapshot_service import rebuild_historical_snapshots
from app.services.display_currency import resolve_display_currency
from app.services.ai_brief_jobs import generate_daily_brief_after_snapshot
from app.services.snapshot_rebuild_jobs import get_snapshot_rebuild_status

router = APIRouter(prefix="/snapshots", tags=["snapshots"])


@router.post("/", response_model=Snapshot, status_code=status.HTTP_201_CREATED)
async def trigger_snapshot(
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Manually triggers a new net worth snapshot for the authenticated user."""
    if current_user.id is None:
        raise HTTPException(status_code=500, detail="User ID not available")

    service = SnapshotService(session=session)

    try:
        new_snapshot = await service.create_snapshot(current_user.id)
        if new_snapshot.id is not None:
            background_tasks.add_task(
                generate_daily_brief_after_snapshot,
                current_user.id,
                new_snapshot.id,
            )
        return new_snapshot
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create snapshot: {str(e)}")


@router.get("/history", response_model=List[Snapshot])
async def get_snapshot_history(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
    limit: int = Query(100, ge=1, le=500),
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
):
    """Retrieves historical net worth snapshots for the authenticated user."""
    if current_user.id is None:
        raise HTTPException(status_code=500, detail="User ID not available")

    target = resolve_display_currency(session, current_user.id, display_currency)
    service = SnapshotService(session=session)
    return await service.get_history(current_user.id, limit=limit, display_currency=target)


@router.get("/chart", response_model=SnapshotHistoryResponse)
async def get_snapshot_chart(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
    limit: int = 100,
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
):
    """Retrieves chart-friendly historical net worth data for the authenticated user."""
    if current_user.id is None:
        raise HTTPException(status_code=500, detail="User ID not available")

    target = resolve_display_currency(session, current_user.id, display_currency)
    service = SnapshotService(session=session)
    history = await service.get_history(current_user.id, limit=limit, display_currency=target)
    data = [
        SnapshotHistoryPoint(timestamp=s.timestamp, total_value=s.total_value)
        for s in reversed(history)
    ]
    return SnapshotHistoryResponse(data=data, count=len(data))


@router.delete("/{snapshot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_snapshot(
    snapshot_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Delete a single net worth snapshot."""
    if current_user.id is None:
        raise HTTPException(status_code=500, detail="User ID not available")

    service = SnapshotService(session=session)
    try:
        service.delete_snapshot(current_user.id, snapshot_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return None


@router.post("/backfill", response_model=SnapshotBackfillResponse)
async def backfill_snapshots(
    body: SnapshotBackfillRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Rebuild historical snapshots at month-end or year-end intervals."""
    if current_user.id is None:
        raise HTTPException(status_code=500, detail="User ID not available")

    created = await rebuild_historical_snapshots(
        session,
        current_user.id,
        interval=body.interval,
        span=body.span,
    )
    session.commit()
    return SnapshotBackfillResponse(
        interval=body.interval,
        span=body.span,
        created=created,
    )


@router.get("/rebuild/status", response_model=SnapshotRebuildStatusResponse)
async def get_snapshot_rebuild_status_route(
    current_user: User = Depends(get_current_active_user),
):
    """Poll background snapshot rebuild progress (e.g. after CSV import)."""
    if current_user.id is None:
        raise HTTPException(status_code=500, detail="User ID not available")
    state = get_snapshot_rebuild_status(current_user.id)
    return SnapshotRebuildStatusResponse(
        status=state.status,  # type: ignore[arg-type]
        phase=state.phase,
        progress=state.progress,
        message=state.message,
        current=state.current,
        total=state.total,
        snapshots_created=state.snapshots_created,
        error=state.error,
    )
