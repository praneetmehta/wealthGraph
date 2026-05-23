from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.schemas.ai_insights import AiDailyBriefItem, AiDailyBriefResponse
from app.services.ai_insights_cache import clear_all
from app.services.ai_insights_service import AiInsightsService
from app.services.ollama_client import get_ollama_status


@pytest.mark.asyncio
async def test_ollama_status_unavailable_on_connection_error():
    with patch("app.services.ollama_client.httpx.AsyncClient") as mock_client:
        instance = mock_client.return_value.__aenter__.return_value
        instance.get.side_effect = httpx.ConnectError("connection refused")
        available, message = await get_ollama_status()

    assert available is False
    assert message is not None


@pytest.mark.asyncio
async def test_ollama_status_requires_configured_model():
    with patch("app.services.ollama_client.httpx.AsyncClient") as mock_client:
        instance = mock_client.return_value.__aenter__.return_value
        response = MagicMock()
        response.raise_for_status = MagicMock()
        response.json.return_value = {"models": [{"name": "llama3.2:latest"}]}
        instance.get.return_value = response

        available, message = await get_ollama_status()

    assert available is False
    assert "qwen3.5:9b" in (message or "")


@pytest.mark.asyncio
async def test_diversification_empty_portfolio(session):
    user_id = 1
    service = AiInsightsService(session=session, target_currency="USD")

    with patch.object(service.analytics, "get_pnl", new=AsyncMock(return_value=type("PnL", (), {
        "assets": [],
    })())):
        result = await service.get_diversification_insight(user_id)

    assert result.insight.score == 0
    assert result.insight.source == "fallback"


def test_heuristic_diversification_insight_uses_rule_score():
    asset = type("Asset", (), {
        "current_value": 1000.0,
        "friendly_name": "AAPL",
        "module_type": "stock",
    })()
    insight = AiInsightsService._heuristic_diversification_insight(55, [asset])
    assert insight.score == 55
    assert insight.source == "fallback"
    assert insight.label == "Moderate spread"


@pytest.mark.asyncio
async def test_daily_brief_empty_portfolio(session):
    service = AiInsightsService(session=session, target_currency="USD")

    with patch.object(service.analytics, "get_pnl", new=AsyncMock(return_value=type("PnL", (), {
        "assets": [],
    })())):
        result = await service.materialize_daily_brief(1)

    assert result.source == "fallback"
    assert len(result.items) >= 3
    assert "Add your first assets" in result.headline


@pytest.mark.asyncio
async def test_daily_brief_fallback_when_concentrated(session):
    service = AiInsightsService(session=session, target_currency="USD")
    asset = type("Asset", (), {
        "current_value": 8000.0,
        "friendly_name": "AAPL",
        "module_type": "stock",
        "friendly_name": "AAPL",
    })()
    pnl = type("PnL", (), {
        "assets": [asset],
        "total_invested": 7000.0,
        "total_unrealised_gain": 1000.0,
        "total_realised_gain": 0.0,
        "total_gain": 1000.0,
        "investment_cost_basis": 7000.0,
        "investment_gain": 1000.0,
    })()
    summary = type("Summary", (), {
        "net_worth": 8000.0,
        "total_invested": 7000.0,
        "investment_cost_basis": 7000.0,
        "investment_gain": 1000.0,
        "total_unrealised_gain": 1000.0,
        "total_realised_gain": 0.0,
        "diversification_score": 25,
        "period_return_pct": 5.0,
        "max_drawdown_pct": 8.0,
        "volatility_pct": 3.0,
        "snapshot_count": 10,
    })()

    with patch.object(service.analytics, "get_pnl", new=AsyncMock(return_value=pnl)), patch.object(
        service.analytics, "get_summary", new=AsyncMock(return_value=summary)
    ), patch("app.services.ai_insights_service.get_ollama_status", new=AsyncMock(return_value=(False, "offline"))):
        result = await service.materialize_daily_brief(1)

    assert result.source == "fallback"
    assert any(item.kind == "trade" for item in result.items)
    assert any("AAPL" in item.title or "AAPL" in item.detail for item in result.items)


@pytest.mark.asyncio
async def test_daily_brief_caches_ai_response_until_refresh(session):
    clear_all()
    service = AiInsightsService(session=session, target_currency="USD")
    cached = AiDailyBriefResponse(
        currency="USD",
        headline="Cached headline",
        items=[
            AiDailyBriefItem(kind="tip", title="Cached tip", detail="From cache.", priority="low"),
        ],
        model="qwen3.5:9b",
        source="ai",
        snapshot_id=5,
        generated_at="2024-01-01T00:00:00+00:00",
    )
    generate = AsyncMock(return_value=cached)
    asset = type("Asset", (), {
        "current_value": 1000.0,
        "friendly_name": "AAPL",
        "module_type": "stock",
    })()
    pnl = type("PnL", (), {
        "assets": [asset],
        "total_invested": 900.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "total_gain": 100.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
    })()
    summary = type("Summary", (), {
        "net_worth": 1000.0,
        "total_invested": 900.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "diversification_score": 55,
        "period_return_pct": 5.0,
        "max_drawdown_pct": 4.0,
        "volatility_pct": 2.0,
        "snapshot_count": 12,
    })()

    with patch.object(service.analytics, "get_pnl", new=AsyncMock(return_value=pnl)), patch.object(
        service.analytics, "get_summary", new=AsyncMock(return_value=summary)
    ), patch.object(service, "_latest_snapshot_id", return_value=5), patch(
        "app.services.ai_insights_service.get_ollama_status", new=AsyncMock(return_value=(True, None))
    ), patch.object(service, "_generate_daily_brief", new=generate):
        first = await service.materialize_daily_brief(1, expected_snapshot_id=5)
        second = await service.get_daily_brief(1)
        refreshed = await service.get_daily_brief(1, refresh=True)

    assert first.headline == "Cached headline"
    assert second.headline == "Cached headline"
    assert generate.call_count == 2
    assert refreshed.headline == "Cached headline"


@pytest.mark.asyncio
async def test_daily_brief_cache_only_is_instant_memory_read(session):
    clear_all()
    service = AiInsightsService(session=session, target_currency="USD")
    cached = AiDailyBriefResponse(
        currency="USD",
        headline="Cached headline",
        items=[
            AiDailyBriefItem(kind="tip", title="One", detail="First.", priority="low"),
            AiDailyBriefItem(kind="action", title="Two", detail="Second.", priority="low"),
            AiDailyBriefItem(kind="insight", title="Three", detail="Third.", priority="low"),
        ],
        model="qwen3.5:9b",
        source="ai",
    )
    fingerprint = AsyncMock(return_value="should-not-run")

    from app.services.ai_insights_cache import set_daily_brief_entry

    set_daily_brief_entry(
        1,
        "USD",
        cached,
        snapshot_id=1,
        fingerprint="fp",
    )

    with patch.object(service, "_portfolio_fingerprint", new=fingerprint):
        result = await service.get_daily_brief(1, cache_only=True)

    assert result.headline == "Cached headline"
    fingerprint.assert_not_called()


@pytest.mark.asyncio
async def test_daily_brief_cache_only_returns_404_when_missing(session):
    clear_all()
    service = AiInsightsService(session=session, target_currency="USD")

    with pytest.raises(LookupError, match="No cached daily brief"):
        await service.get_daily_brief(1, cache_only=True)


@pytest.mark.asyncio
async def test_daily_brief_cache_only_returns_cached_without_generating(session):
    clear_all()
    service = AiInsightsService(session=session, target_currency="USD")
    cached = AiDailyBriefResponse(
        currency="USD",
        headline="Cached headline",
        items=[
            AiDailyBriefItem(kind="tip", title="Cached tip", detail="From cache.", priority="low"),
            AiDailyBriefItem(kind="action", title="Two", detail="Second.", priority="low"),
            AiDailyBriefItem(kind="insight", title="Three", detail="Third.", priority="low"),
        ],
        model="qwen3.5:9b",
        source="ai",
        snapshot_id=5,
        generated_at="2024-01-01T00:00:00+00:00",
    )
    asset = type("Asset", (), {
        "current_value": 1000.0,
        "friendly_name": "AAPL",
        "module_type": "stock",
    })()
    pnl = type("PnL", (), {
        "assets": [asset],
        "total_invested": 900.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "total_gain": 100.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
    })()
    summary = type("Summary", (), {
        "net_worth": 1000.0,
        "total_invested": 900.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "diversification_score": 55,
        "period_return_pct": 5.0,
        "max_drawdown_pct": 4.0,
        "volatility_pct": 2.0,
        "snapshot_count": 12,
    })()
    generate = AsyncMock(return_value=cached)

    with patch.object(service.analytics, "get_pnl", new=AsyncMock(return_value=pnl)), patch.object(
        service.analytics, "get_summary", new=AsyncMock(return_value=summary)
    ), patch.object(service, "_latest_snapshot_id", return_value=5), patch(
        "app.services.ai_insights_service.get_ollama_status", new=AsyncMock(return_value=(True, None))
    ), patch.object(service, "_generate_daily_brief", new=generate):
        await service.materialize_daily_brief(1, expected_snapshot_id=5)
        generate.reset_mock()
        result = await service.get_daily_brief(1, cache_only=True)

    assert result.headline == "Cached headline"
    assert generate.call_count == 0


@pytest.mark.asyncio
async def test_daily_brief_retries_when_model_returns_too_few_items(session):
    service = AiInsightsService(session=session, target_currency="USD")
    context = {"gross_assets": 10000, "top_holdings": [], "risk_appetite_1_to_5": 3}
    one_item = {
        "headline": "One idea",
        "items": [
            {"kind": "tip", "title": "Only one", "detail": "Single suggestion.", "priority": "low"},
        ],
    }
    three_items = {
        "headline": "Three ideas",
        "items": [
            {"kind": "trade", "title": "Rebalance stocks", "detail": "Trim concentration.", "priority": "high"},
            {"kind": "tip", "title": "Add bonds", "detail": "Improve diversification.", "priority": "medium"},
            {"kind": "insight", "title": "Volatility watch", "detail": "Drawdown elevated.", "priority": "low"},
        ],
    }
    stream_mock = AsyncMock(return_value=one_item)
    retry_mock = AsyncMock(return_value=three_items)

    with patch("app.services.ai_insights_service.chat_json_stream", new=stream_mock), patch(
        "app.services.ai_insights_service.chat_json", new=retry_mock
    ):
        result = await service._generate_daily_brief(context)

    assert len(result.items) == 3
    assert result.headline == "Three ideas"
    assert stream_mock.call_count == 1
    assert retry_mock.call_count == 1


@pytest.mark.asyncio
async def test_list_daily_brief_models(session):
    service = AiInsightsService(session=session, target_currency="USD")

    with patch(
        "app.services.ai_insights_service.list_ollama_models",
        new=AsyncMock(return_value=["qwen3.5:9b", "gemma4:e4b", "phi4-mini-reasoning:3.8b"]),
    ):
        result = await service.list_daily_brief_models()

    assert len(result.models) == 3
    assert all(model.available for model in result.models)


@pytest.mark.asyncio
async def test_daily_brief_uses_selected_model(session):
    service = AiInsightsService(session=session, target_currency="USD", ollama_model="gemma4:e4b")
    assert service.ollama_model == "gemma4:e4b"


@pytest.mark.asyncio
async def test_daily_brief_refresh_overwrites_unified_cache(session):
    clear_all()
    qwen = AiInsightsService(session=session, target_currency="USD", ollama_model="qwen3.5:9b")
    gemma = AiInsightsService(session=session, target_currency="USD", ollama_model="gemma4:e4b")
    asset = type("Asset", (), {
        "current_value": 1000.0,
        "friendly_name": "AAPL",
        "module_type": "stock",
    })()
    pnl = type("PnL", (), {
        "assets": [asset],
        "total_invested": 900.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "total_gain": 100.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
    })()
    summary = type("Summary", (), {
        "net_worth": 1000.0,
        "total_invested": 900.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "diversification_score": 55,
        "period_return_pct": 5.0,
        "max_drawdown_pct": 4.0,
        "volatility_pct": 2.0,
        "snapshot_count": 12,
    })()
    qwen_brief = AiDailyBriefResponse(
        currency="USD",
        headline="Qwen brief",
        items=[
            AiDailyBriefItem(kind="tip", title="One", detail="First.", priority="low"),
            AiDailyBriefItem(kind="action", title="Two", detail="Second.", priority="low"),
            AiDailyBriefItem(kind="insight", title="Three", detail="Third.", priority="low"),
        ],
        model="qwen3.5:9b",
        source="ai",
    )
    gemma_brief = AiDailyBriefResponse(
        currency="USD",
        headline="Gemma brief",
        items=[
            AiDailyBriefItem(kind="trade", title="Four", detail="Fourth.", priority="high"),
            AiDailyBriefItem(kind="tip", title="Five", detail="Fifth.", priority="medium"),
            AiDailyBriefItem(kind="insight", title="Six", detail="Sixth.", priority="low"),
        ],
        model="gemma4:e4b",
        source="ai",
    )

    with patch.object(qwen.analytics, "get_pnl", new=AsyncMock(return_value=pnl)), patch.object(
        qwen.analytics, "get_summary", new=AsyncMock(return_value=summary)
    ), patch.object(gemma.analytics, "get_pnl", new=AsyncMock(return_value=pnl)), patch.object(
        gemma.analytics, "get_summary", new=AsyncMock(return_value=summary)
    ), patch.object(qwen, "_latest_snapshot_id", return_value=5), patch.object(
        gemma, "_latest_snapshot_id", return_value=5
    ), patch(
        "app.services.ai_insights_service.get_ollama_status", new=AsyncMock(return_value=(True, None))
    ), patch.object(qwen, "_generate_daily_brief", new=AsyncMock(return_value=qwen_brief)), patch.object(
        gemma, "_generate_daily_brief", new=AsyncMock(return_value=gemma_brief)
    ):
        await qwen.materialize_daily_brief(1, expected_snapshot_id=5)
        cached = await qwen.get_daily_brief(1, cache_only=True)
        assert cached.headline == "Qwen brief"
        await gemma.materialize_daily_brief(1, expected_snapshot_id=5)
        cached = await gemma.get_daily_brief(1, cache_only=True)
        assert cached.headline == "Gemma brief"
        assert cached.model == "gemma4:e4b"


@pytest.mark.asyncio
async def test_daily_brief_require_ai_raises_when_model_unavailable(session):
    service = AiInsightsService(session=session, target_currency="USD", ollama_model="gemma4:e4b")
    asset = type("Asset", (), {
        "current_value": 1000.0,
        "friendly_name": "AAPL",
        "module_type": "stock",
    })()
    pnl = type("PnL", (), {
        "assets": [asset],
        "total_invested": 900.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "total_gain": 100.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
    })()
    summary = type("Summary", (), {
        "net_worth": 1000.0,
        "total_invested": 900.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "diversification_score": 55,
        "period_return_pct": 5.0,
        "max_drawdown_pct": 4.0,
        "volatility_pct": 2.0,
        "snapshot_count": 12,
    })()

    with patch.object(service.analytics, "get_pnl", new=AsyncMock(return_value=pnl)), patch.object(
        service.analytics, "get_summary", new=AsyncMock(return_value=summary)
    ), patch(
        "app.services.ai_insights_service.get_ollama_status",
        new=AsyncMock(return_value=(False, "Model missing")),
    ):
        with pytest.raises(RuntimeError, match="Model missing"):
            await service.materialize_daily_brief(1, require_ai=True)


@pytest.mark.asyncio
async def test_daily_brief_invalidates_when_snapshot_changes(session):
    clear_all()
    service = AiInsightsService(session=session, target_currency="USD")
    asset = type("Asset", (), {
        "current_value": 1000.0,
        "friendly_name": "AAPL",
        "module_type": "stock",
    })()
    pnl = type("PnL", (), {
        "assets": [asset],
        "total_invested": 900.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "total_gain": 100.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
    })()
    summary = type("Summary", (), {
        "net_worth": 1000.0,
        "total_invested": 900.0,
        "investment_cost_basis": 900.0,
        "investment_gain": 100.0,
        "total_unrealised_gain": 100.0,
        "total_realised_gain": 0.0,
        "diversification_score": 55,
        "period_return_pct": 5.0,
        "max_drawdown_pct": 4.0,
        "volatility_pct": 2.0,
        "snapshot_count": 12,
    })()
    responses = [
        AiDailyBriefResponse(
            currency="USD",
            headline="Brief v1",
            items=[AiDailyBriefItem(kind="tip", title="One", detail="First.", priority="low")],
            model="qwen3.5:9b",
            source="ai",
        ),
        AiDailyBriefResponse(
            currency="USD",
            headline="Brief v2",
            items=[AiDailyBriefItem(kind="tip", title="Two", detail="Second.", priority="low")],
            model="qwen3.5:9b",
            source="ai",
        ),
    ]
    generate = AsyncMock(side_effect=responses)

    with patch.object(service.analytics, "get_pnl", new=AsyncMock(return_value=pnl)), patch.object(
        service.analytics, "get_summary", new=AsyncMock(return_value=summary)
    ), patch(
        "app.services.ai_insights_service.get_ollama_status", new=AsyncMock(return_value=(True, None))
    ), patch.object(service, "_generate_daily_brief", new=generate):
        with patch.object(service, "_latest_snapshot_id", return_value=5):
            first = await service.materialize_daily_brief(1, expected_snapshot_id=5)
        with patch.object(service, "_latest_snapshot_id", return_value=6):
            second = await service.get_daily_brief(1)

    assert first.headline == "Brief v1"
    assert second.headline == "Brief v2"
    assert generate.call_count == 2
