"""Portfolio AI chat routes."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from app.auth.security import get_current_active_user
from app.db.session import engine, get_session
from app.models.models import User
from app.schemas.portfolio_chat import (
    PortfolioChatMessageRequest,
    PortfolioChatOpenRequest,
    PortfolioChatSessionResponse,
    PortfolioChatWarmRequest,
    ChatMessageResponse,
    ChatModelStatusResponse,
)
from app.services.display_currency import resolve_display_currency
from app.services.portfolio_chat_service import PortfolioChatService
from app.services.portfolio_chat_sessions import get_session as get_chat_session
from app.services.portfolio_context_service import build_portfolio_chat_context
from app.services.ollama_client import (
    list_loaded_models,
    model_is_loaded,
    unload_model,
    warm_model,
)
from app.constants.ai_models import resolve_ollama_model

router = APIRouter(prefix="/chat", tags=["chat"])
logger = logging.getLogger(__name__)


def _require_user_id(user: User) -> int:
    if user.id is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="User ID not available")
    return user.id


def _chat_service(
    session: Session,
    user_id: int,
    display_currency: Optional[str],
    *,
    model: Optional[str] = None,
) -> PortfolioChatService:
    target = resolve_display_currency(session, user_id, display_currency)
    return PortfolioChatService(session=session, target_currency=target, ollama_model=model)


def _session_response(
    chat_session,
    *,
    model_available: bool,
    status_message: Optional[str],
    portfolio_summary: dict,
) -> PortfolioChatSessionResponse:
    public = PortfolioChatService.public_messages(chat_session)
    return PortfolioChatSessionResponse(
        session_id=chat_session.id,
        model=chat_session.model,
        currency=chat_session.currency,
        model_available=model_available,
        status_message=status_message,
        portfolio_summary=portfolio_summary,
        messages=[
            ChatMessageResponse(
                id=m.id,
                role=m.role,  # type: ignore[arg-type]
                content=m.content,
                created_at=m.created_at,
            )
            for m in public
        ],
    )


@router.post("/sessions", response_model=PortfolioChatSessionResponse)
async def open_chat_session(
    body: PortfolioChatOpenRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Open a portfolio chat session, warm the model, and return an opening message."""
    user_id = _require_user_id(current_user)
    service = _chat_service(session, user_id, body.display_currency, model=body.model)
    chat_session, status_message, available = await service.open_session(
        current_user, warm=body.warm
    )
    context = await build_portfolio_chat_context(
        session, user_id, chat_session.currency, username=current_user.username
    )
    summary = {
        "net_worth": context.get("net_worth"),
        "holdings_count": context.get("holdings_count"),
        "investment_return_pct": context.get("investment_return_pct"),
        "currency": context.get("currency"),
    }
    return _session_response(
        chat_session,
        model_available=available,
        status_message=status_message or None,
        portfolio_summary=summary,
    )


@router.post("/sessions/stream")
async def open_chat_session_stream(
    body: PortfolioChatOpenRequest,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """SSE stream while opening a chat session (progress + opening message tokens)."""
    user_id = _require_user_id(current_user)

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        def on_progress(event: dict) -> None:
            if event.get("type") == "complete":
                return
            queue.put_nowait(event)

        def on_opening_token(piece: str) -> None:
            queue.put_nowait({"type": "opening_token", "content": piece})

        async def run_open() -> None:
            with Session(engine) as stream_session:
                service = _chat_service(
                    stream_session,
                    user_id,
                    body.display_currency,
                    model=body.model,
                )
                try:
                    chat_session, status_message, available = await service.open_session(
                        current_user,
                        on_progress=on_progress,
                        on_opening_token=on_opening_token,
                        warm=body.warm,
                    )
                    context = await build_portfolio_chat_context(
                        stream_session,
                        user_id,
                        chat_session.currency,
                        username=current_user.username,
                    )
                    summary = {
                        "net_worth": context.get("net_worth"),
                        "holdings_count": context.get("holdings_count"),
                        "investment_return_pct": context.get("investment_return_pct"),
                        "currency": context.get("currency"),
                    }
                    payload = _session_response(
                        chat_session,
                        model_available=available,
                        status_message=status_message or None,
                        portfolio_summary=summary,
                    )
                    await queue.put({
                        "type": "complete",
                        "data": json.loads(payload.model_dump_json()),
                    })
                except Exception as exc:
                    logger.exception("Chat session open stream failed")
                    await queue.put({"type": "error", "message": str(exc)})

        task = asyncio.create_task(run_open())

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
                task.cancel()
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


@router.get("/sessions/{session_id}", response_model=PortfolioChatSessionResponse)
async def get_chat_session_route(
    session_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Return an existing chat session and message history."""
    user_id = _require_user_id(current_user)
    chat_session = get_chat_session(session_id, user_id)
    if not chat_session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    context = await build_portfolio_chat_context(
        session, user_id, chat_session.currency, username=current_user.username
    )
    summary = {
        "net_worth": context.get("net_worth"),
        "holdings_count": context.get("holdings_count"),
        "investment_return_pct": context.get("investment_return_pct"),
        "currency": context.get("currency"),
    }
    return _session_response(
        chat_session,
        model_available=True,
        status_message=None,
        portfolio_summary=summary,
    )


@router.post("/sessions/{session_id}/messages/stream")
async def stream_chat_message(
    session_id: str,
    body: PortfolioChatMessageRequest,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Stream an assistant reply token-by-token (SSE)."""
    user_id = _require_user_id(current_user)
    chat_session = get_chat_session(session_id, user_id)
    if not chat_session:
        raise HTTPException(status_code=404, detail="Chat session not found")

    service = PortfolioChatService(
        session=session,
        target_currency=chat_session.currency,
        ollama_model=chat_session.model,
    )

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        def on_token(piece: str) -> None:
            queue.put_nowait({"type": "token", "content": piece})

        async def run_chat() -> None:
            with Session(engine) as stream_session:
                stream_service = PortfolioChatService(
                    session=stream_session,
                    target_currency=chat_session.currency,
                    ollama_model=chat_session.model,
                )
                try:
                    reply = await stream_service.stream_reply(
                        current_user,
                        session_id,
                        body.message,
                        on_token=on_token,
                    )
                    await queue.put({"type": "complete", "content": reply})
                except LookupError:
                    await queue.put({"type": "error", "message": "Chat session not found"})
                except ValueError as exc:
                    await queue.put({"type": "error", "message": str(exc)})
                except Exception as exc:
                    logger.exception("Chat stream failed")
                    await queue.put({"type": "error", "message": str(exc)})

        task = asyncio.create_task(run_chat())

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
                task.cancel()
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


@router.get("/model/status", response_model=ChatModelStatusResponse)
async def get_chat_model_status(
    model: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
):
    """Return whether the selected chat model is loaded in Ollama memory."""
    del current_user
    target = resolve_ollama_model(model)
    try:
        loaded_models = await list_loaded_models()
    except Exception as exc:
        logger.warning("Could not list loaded Ollama models: %s", exc)
        return ChatModelStatusResponse(model=target, loaded=False, loaded_models=[])
    return ChatModelStatusResponse(
        model=target,
        loaded=model_is_loaded(loaded_models, target),
        loaded_models=loaded_models,
    )


@router.post("/warm")
async def warm_chat_model(
    body: PortfolioChatWarmRequest,
    current_user: User = Depends(get_current_active_user),
):
    """Keep the chat model loaded in Ollama (extended keep-alive)."""
    del current_user
    target = resolve_ollama_model(body.model)
    try:
        await warm_model(model=target)
        return {"model": target, "status": "warm"}
    except Exception as exc:
        logger.warning("Chat model warm failed for %s: %s", target, exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/warm/stream")
async def warm_chat_model_stream(
    body: PortfolioChatWarmRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
):
    """SSE progress while loading the selected model into memory."""
    del current_user
    target = resolve_ollama_model(body.model)

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        async def run_warm() -> None:
            await queue.put({
                "type": "progress",
                "phase": "warming",
                "progress": 20,
                "message": f"Loading {target} into memory…",
                "model": target,
            })
            try:
                await warm_model(model=target)
                await queue.put({
                    "type": "complete",
                    "progress": 100,
                    "message": f"{target} is ready",
                    "model": target,
                })
            except Exception as exc:
                logger.warning("Chat warm stream failed for %s: %s", target, exc)
                await queue.put({"type": "error", "message": str(exc)})

        task = asyncio.create_task(run_warm())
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
                task.cancel()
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


@router.post("/unload")
async def unload_chat_model(
    body: PortfolioChatWarmRequest,
    current_user: User = Depends(get_current_active_user),
):
    """Unload the chat model from Ollama memory."""
    del current_user
    target = resolve_ollama_model(body.model)
    try:
        await unload_model(model=target)
        return {"model": target, "status": "unloaded"}
    except Exception as exc:
        logger.warning("Chat model unload failed for %s: %s", target, exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
