"""Portfolio chat prompt and session tests."""

import pytest
from unittest.mock import AsyncMock, patch

from app.services.portfolio_chat_service import (
    PortfolioChatService,
    build_opening_user_prompt,
    build_system_prompt,
)


def test_system_prompt_includes_portfolio_facts():
    context = {
        "user": "Alex",
        "currency": "USD",
        "net_worth": 125000,
        "top_holdings": [{"name": "AAPL", "weight_pct": 22.0}],
        "holdings_count": 5,
    }
    prompt = build_system_prompt(context)
    assert "Alex" in prompt
    assert "125000" in prompt or "125,000" in prompt.replace(",", "")
    assert "PORTFOLIO_CONTEXT" in prompt
    assert "Never invent holdings" in prompt or "Never invent" in prompt


def test_opening_prompt_empty_portfolio():
    prompt = build_opening_user_prompt({"holdings_count": 0})
    assert "empty" in prompt.lower()


def test_opening_prompt_with_holdings():
    prompt = build_opening_user_prompt({
        "holdings_count": 3,
        "top_holdings": [{"name": "NVDA"}],
        "net_worth": 50000,
        "currency": "USD",
    })
    assert "NVDA" in prompt


@pytest.mark.asyncio
async def test_open_session_offline_fallback(session, monkeypatch):
    from app.models.models import User

    user = User(username="chat_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    monkeypatch.setattr(
        "app.services.portfolio_chat_service.get_ollama_status",
        AsyncMock(return_value=(False, "offline")),
    )

    service = PortfolioChatService(session=session, target_currency="USD")
    chat_session, msg, available = await service.open_session(user)
    assert available is False
    assert "offline" in msg.lower()
    public = PortfolioChatService.public_messages(chat_session)
    assert len(public) == 1
    assert public[0].role == "assistant"
