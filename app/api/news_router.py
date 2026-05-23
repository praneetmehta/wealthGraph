from typing import Optional
import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from jose import JWTError, jwt
from sqlmodel import Session, select

from app.auth.security import get_current_active_user
from app.constants.news_categories import NEWS_CATEGORY_BY_ID
from app.db.config import settings
from app.db.session import engine, get_session
from app.models.models import User
from app.schemas.news import NewsActionableInsightsResponse, NewsFeedResponse, NewsOverviewResponse
from app.services.display_currency import resolve_display_currency
from app.services.news_insights_service import NewsInsightsService
from app.services.news_service import NewsService

router = APIRouter(prefix="/news", tags=["news"])
logger = logging.getLogger(__name__)


def _require_user_id(user: User) -> int:
    if user.id is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="User ID not available")
    return user.id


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


def _news_insights_service(
    session: Session,
    user_id: int,
    display_currency: Optional[str],
    *,
    model: Optional[str] = None,
) -> NewsInsightsService:
    target = resolve_display_currency(session, user_id, display_currency)
    return NewsInsightsService(session=session, target_currency=target, ollama_model=model)


@router.get("/overview", response_model=NewsOverviewResponse)
async def get_news_overview(
    _current_user: User = Depends(get_current_active_user),
) -> NewsOverviewResponse:
    """List available news categories for the Newsroom."""
    return NewsService().get_overview()


@router.get("/feed", response_model=NewsFeedResponse)
async def get_news_feed(
    category: Optional[str] = Query(None, description="Category id, e.g. stocks, crypto"),
    refresh: bool = Query(False, description="Bypass cache and fetch fresh headlines"),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> NewsFeedResponse:
    """Return cached headlines for an asset-class news category."""
    if category is not None and category not in NEWS_CATEGORY_BY_ID:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown news category: {category}",
        )

    service = NewsService()
    user_id = _require_user_id(current_user)
    return await service.get_feed(
        category,
        user_id=user_id,
        session=session,
        force_refresh=refresh,
    )


@router.get("/insights", response_model=NewsActionableInsightsResponse)
async def get_news_insights(
    category: str = Query(..., description="News category id, e.g. stocks, crypto"),
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    refresh: bool = Query(False, description="Bypass cache and regenerate from the model"),
    cache_only: bool = Query(
        False,
        description="Return cached insights only; 404 when none exists",
    ),
    model: Optional[str] = Query(None, description="Ollama model id for insight generation"),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> NewsActionableInsightsResponse:
    """Portfolio-aware actionable items derived from news headlines."""
    if category not in NEWS_CATEGORY_BY_ID:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown news category: {category}",
        )

    user_id = _require_user_id(current_user)
    service = _news_insights_service(session, user_id, display_currency, model=model)
    try:
        return await service.get_insights(
            user_id,
            category,
            refresh=refresh,
            cache_only=cache_only,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/insights/stream")
async def stream_news_insights(
    request: Request,
    token: str = Query(...),
    category: str = Query(..., description="News category id"),
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    refresh: bool = Query(True, description="Bypass cache and regenerate from the model"),
    model: Optional[str] = Query(None, description="Ollama model id for insight generation"),
    session: Session = Depends(get_session),
):
    """SSE stream for newsroom insight generation with incremental progress."""
    if category not in NEWS_CATEGORY_BY_ID:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown news category: {category}",
        )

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
                service = NewsInsightsService(
                    session=stream_session,
                    target_currency=target,
                    ollama_model=model,
                )
                try:
                    if refresh:
                        result = await service.materialize_insights(
                            user_id,
                            category,
                            on_progress=on_progress,
                        )
                        await queue.put({
                            "type": "complete",
                            "data": json.loads(result.model_dump_json()),
                        })
                        return

                    cached = service._peek_cache(user_id, category)
                    if cached is not None:
                        await queue.put({
                            "type": "progress",
                            "phase": "cached",
                            "progress": 100,
                            "message": "Loaded cached insights",
                            "estimated": False,
                        })
                        await queue.put({
                            "type": "complete",
                            "data": json.loads(cached.model_dump_json()),
                        })
                        return

                    await queue.put({
                        "type": "error",
                        "message": "No cached insights — generate manually from Newsroom.",
                    })
                except Exception as exc:
                    logger.exception("News insights stream failed")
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
