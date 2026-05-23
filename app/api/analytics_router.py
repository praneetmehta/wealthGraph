from typing import Optional
import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from jose import JWTError, jwt
from sqlmodel import Session, select

from app.auth.security import get_current_active_user
from app.db.config import settings
from app.db.session import engine, get_session
from app.models.models import User
from app.schemas.ai_insights import (
    AiDiversificationResponse,
    AiDailyBriefResponse,
    OllamaModelsResponse,
    OllamaStatusResponse,
)
from app.schemas.analytics import (
    AllocationHistoryResponse,
    AnalyticsSummary,
    CashFlowResponse,
    PnLResponse,
)
from app.schemas.simulation import SimulationResponse
from app.services.ai_insights_service import AiInsightsService
from app.services.analytics_service import AnalyticsService
from app.services.simulation_service import SimulationService
from app.services.display_currency import resolve_display_currency

router = APIRouter(prefix="/analytics", tags=["analytics"])
logger = logging.getLogger(__name__)


def _require_user_id(user: User) -> int:
    if user.id is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="User ID not available")
    return user.id


def _analytics_service(
    session: Session,
    user_id: int,
    display_currency: Optional[str],
) -> AnalyticsService:
    target = resolve_display_currency(session, user_id, display_currency)
    return AnalyticsService(session=session, target_currency=target)


@router.get("/pnl", response_model=PnLResponse)
async def get_portfolio_pnl(
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Return realised and unrealised gains broken down by asset."""
    user_id = _require_user_id(current_user)
    service = _analytics_service(session, user_id, display_currency)
    return await service.get_pnl(user_id)


@router.get("/allocation-history", response_model=AllocationHistoryResponse)
async def get_allocation_history(
    limit: int = 100,
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Return category allocation percentages across historical snapshots."""
    user_id = _require_user_id(current_user)
    service = _analytics_service(session, user_id, display_currency)
    return await service.get_allocation_history(user_id, limit=limit)


@router.get("/cashflow", response_model=CashFlowResponse)
async def get_cashflow(
    months: int = 12,
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Return monthly invested vs realised capital flows."""
    user_id = _require_user_id(current_user)
    service = _analytics_service(session, user_id, display_currency)
    return await service.get_cashflow(user_id, months=months)


@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Return portfolio summary metrics for analytics widgets."""
    user_id = _require_user_id(current_user)
    service = _analytics_service(session, user_id, display_currency)
    return await service.get_summary(user_id)


@router.get("/simulation", response_model=SimulationResponse)
async def get_simulation(
    benchmark: str = Query("sp500", pattern="^(sp500|btc|gold)$"),
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """
    Replay market buys/sells and compare to a passive benchmark.

    Benchmark uses buy-only hold: each portfolio buy adds the same notional to
    the benchmark; sells are not mirrored (models passive accumulate).
    """
    user_id = _require_user_id(current_user)
    target = resolve_display_currency(session, user_id, display_currency)
    service = SimulationService(session=session, target_currency=target)
    try:
        return await service.run(user_id, benchmark_id=benchmark)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _ai_insights_service(
    session: Session,
    user_id: int,
    display_currency: Optional[str],
    *,
    model: Optional[str] = None,
) -> AiInsightsService:
    target = resolve_display_currency(session, user_id, display_currency)
    return AiInsightsService(session=session, target_currency=target, ollama_model=model)


@router.get("/ai/models", response_model=OllamaModelsResponse)
async def list_ai_models(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """List selectable Ollama models for the daily brief and whether each is pulled locally."""
    user_id = _require_user_id(current_user)
    service = _ai_insights_service(session, user_id, display_currency=None)
    return await service.list_daily_brief_models()


@router.get("/ai/status", response_model=OllamaStatusResponse)
async def get_ai_status(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Check whether local Ollama inference is available for AI insights."""
    user_id = _require_user_id(current_user)
    service = _ai_insights_service(session, user_id, display_currency=None)
    return await service.get_status()


@router.get("/ai/diversification", response_model=AiDiversificationResponse)
async def get_ai_diversification(
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    refresh: bool = Query(False, description="Ignored — kept for API compatibility"),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Rule-based diversification score and commentary (no LLM)."""
    user_id = _require_user_id(current_user)
    service = _ai_insights_service(session, user_id, display_currency)
    return await service.get_diversification_insight(user_id, refresh=refresh)


@router.get("/ai/daily-brief", response_model=AiDailyBriefResponse)
async def get_ai_daily_brief(
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    refresh: bool = Query(False, description="Bypass cache and regenerate from the model"),
    cache_only: bool = Query(
        False,
        description="Return cached brief only; 404 when none exists (does not invoke the model)",
    ),
    model: Optional[str] = Query(None, description="Ollama model id for daily brief generation"),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Actionable trade suggestions, tips, and insights for the home screen."""
    user_id = _require_user_id(current_user)
    service = _ai_insights_service(session, user_id, display_currency, model=model)
    try:
        return await service.get_daily_brief(user_id, refresh=refresh, cache_only=cache_only)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def _user_id_from_sse_token(token: str, session: Session) -> int:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        username: str | None = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError as exc:
        raise credentials_exception from exc

    user = session.exec(select(User).where(User.username == username)).first()
    if user is None or user.id is None:
        raise credentials_exception
    return user.id


@router.get("/ai/daily-brief/stream")
async def stream_ai_daily_brief(
    request: Request,
    token: str = Query(...),
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    refresh: bool = Query(False, description="Bypass cache and regenerate from the model"),
    model: Optional[str] = Query(None, description="Ollama model id for daily brief generation"),
    session: Session = Depends(get_session),
):
    """
    SSE stream for daily brief generation with incremental (estimated) progress.

    Ollama streams tokens without a known total length, so progress during
    generation is estimated from output size — not an exact time remaining.
    """
    user_id = _user_id_from_sse_token(token, session)
    target = resolve_display_currency(session, user_id, display_currency)

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        def on_progress(event: dict) -> None:
            if event.get("phase") == "complete":
                return
            queue.put_nowait(event)

        async def run_generation() -> None:
            with Session(engine) as stream_session:
                service = AiInsightsService(
                    session=stream_session,
                    target_currency=target,
                    ollama_model=model,
                )
                try:
                    if refresh:
                        result = await service.materialize_daily_brief(
                            user_id,
                            on_progress=on_progress,
                            require_ai=True,
                        )
                        await queue.put({
                            "type": "complete",
                            "data": json.loads(result.model_dump_json()),
                        })
                        return

                    cached = service._peek_daily_brief_cache(user_id)
                    if cached is not None:
                        await queue.put({
                            "type": "progress",
                            "phase": "cached",
                            "progress": 100,
                            "message": "Loaded cached brief",
                            "estimated": False,
                        })
                        await queue.put({
                            "type": "complete",
                            "data": json.loads(cached.model_dump_json()),
                        })
                        return

                    await queue.put({
                        "type": "error",
                        "message": "No cached brief — generate manually from the home screen.",
                    })
                except Exception as exc:
                    logger.exception("Daily brief stream failed")
                    await queue.put({"type": "error", "message": str(exc)})

        task = asyncio.create_task(run_generation())

        try:
            while True:
                if await request.is_disconnected():
                    task.cancel()
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("type") in ("complete", "error"):
                        break
                except asyncio.TimeoutError:
                    if task.done() and queue.empty():
                        break
        finally:
            if not task.done():
                await task
            else:
                await task

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
