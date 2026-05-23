"""Tests for newsroom actionable insights."""

import pytest
from datetime import datetime, timezone

from app.constants.news_categories import NEWS_CATEGORY_BY_ID
from app.schemas.news import NewsFeedResponse
from app.services.ai_insights_cache import clear_all
from app.services.ai_insights_service import AiInsightsService
from app.services.news_insights_service import NewsInsightsService
from app.services.news_service import _parse_rss_items

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Feed</title>
    <item>
      <title>Tech stocks rally on earnings beat</title>
      <link>https://example.com/tech-rally</link>
      <pubDate>Mon, 20 May 2026 12:00:00 GMT</pubDate>
      <source url="https://example.com">Market Wire</source>
      <description>Large-cap tech led gains after strong quarterly results.</description>
    </item>
  </channel>
</rss>
"""


@pytest.fixture(autouse=True)
def _clear_insights_cache():
    clear_all()
    yield
    clear_all()


def test_normalize_insights_payload_handles_phi_shapes():
    parsed = {
        "insights": [
            {
                "kind": "insight",
                "title": "SPY rally aligns",
                "detail": "Headlines show SPY strength while SPY is 18% of assets.",
                "priority": 1,
            },
            {
                "kind": "trade",
                "title": "Review SPY weight",
                "detail": "Category exposure is concentrated after the latest rally.",
                "priority": "high",
            },
            {
                "kind": "tip",
                "title": "Watch next CPI print",
                "detail": "Macro headlines may move SPY more than single-name news.",
                "priority": "medium",
            },
        ]
    }
    headline, raw_items = AiInsightsService.normalize_insights_payload(parsed)
    items = AiInsightsService._parse_brief_items(raw_items)
    assert len(raw_items) == 3
    assert len(items) == 3
    assert items[0].priority == "high"


def test_fallback_insights_returns_minimum_items(session):
    user_id = 1
    service = NewsInsightsService(session=session, target_currency="USD")
    spec = NEWS_CATEGORY_BY_ID["stocks"]
    articles = _parse_rss_items(SAMPLE_RSS, "stocks")
    feed = NewsFeedResponse(
        category=service.news.get_overview().categories[0],
        articles=articles,
        fetched_at=datetime.now(timezone.utc),
        cache_ttl_seconds=1800,
    )

    context = service._build_context(spec, feed, _empty_pnl(), _empty_summary(), user_id)
    result = service._fallback_insights(context, spec)

    assert result.source == "fallback"
    assert result.category_id == "stocks"
    assert len(result.items) >= 3
    assert result.headline


@pytest.mark.asyncio
async def test_materialize_insights_uses_fallback_when_ollama_offline(
    session,
    monkeypatch,
):
    user_id = 1
    service = NewsInsightsService(session=session, target_currency="USD")

    async def fake_feed(category_id, *, user_id=None, session=None, force_refresh=False):
        articles = _parse_rss_items(SAMPLE_RSS, category_id)
        spec = NEWS_CATEGORY_BY_ID[category_id]
        overview = service.news.get_overview()
        category = next(c for c in overview.categories if c.id == spec.id)
        return NewsFeedResponse(
            category=category,
            articles=articles,
            fetched_at=datetime.now(timezone.utc),
            cache_ttl_seconds=1800,
        )

    async def fake_pnl(user_id):
        return _empty_pnl()

    async def fake_summary(user_id):
        return _empty_summary()

    async def fake_status(_model):
        return False, "offline"

    monkeypatch.setattr(service.news, "get_feed", fake_feed)
    monkeypatch.setattr(service.analytics, "get_pnl", fake_pnl)
    monkeypatch.setattr(service.analytics, "get_summary", fake_summary)
    monkeypatch.setattr("app.services.news_insights_service.get_ollama_status", fake_status)

    result = await service.materialize_insights(user_id, "stocks")

    assert result.source == "fallback"
    assert len(result.items) >= 3
    cached = service._peek_cache(user_id, "stocks")
    assert cached is not None
    assert cached.source == "fallback"


@pytest.mark.asyncio
async def test_materialize_insights_falls_back_when_ai_returns_no_items(
    session,
    monkeypatch,
):
    user_id = 1
    service = NewsInsightsService(session=session, target_currency="USD")

    async def fake_feed(category_id, *, user_id=None, session=None, force_refresh=False):
        articles = _parse_rss_items(SAMPLE_RSS, category_id)
        spec = NEWS_CATEGORY_BY_ID[category_id]
        overview = service.news.get_overview()
        category = next(c for c in overview.categories if c.id == spec.id)
        return NewsFeedResponse(
            category=category,
            articles=articles,
            fetched_at=datetime.now(timezone.utc),
            cache_ttl_seconds=1800,
        )

    async def fake_pnl(user_id):
        return _empty_pnl()

    async def fake_summary(user_id):
        return _empty_summary()

    async def fake_status(_model):
        return True, None

    async def fake_generate(*_args, **_kwargs):
        raise ValueError("AI news insights returned 0 items; need at least 3")

    monkeypatch.setattr(service.news, "get_feed", fake_feed)
    monkeypatch.setattr(service.analytics, "get_pnl", fake_pnl)
    monkeypatch.setattr(service.analytics, "get_summary", fake_summary)
    monkeypatch.setattr("app.services.news_insights_service.get_ollama_status", fake_status)
    monkeypatch.setattr(service, "_generate_insights", fake_generate)

    result = await service.materialize_insights(user_id, "stocks", require_ai=True)

    assert result.source == "fallback"
    assert len(result.items) >= 3


def _empty_pnl():
    from types import SimpleNamespace

    return SimpleNamespace(assets=[])


def _empty_summary():
    from types import SimpleNamespace

    return SimpleNamespace(
        net_worth=100_000,
        total_invested=50_000,
        investment_cost_basis=50_000,
        investment_gain=5_000,
        investment_return_pct=10.0,
        diversification_score=50,
        snapshot_count=1,
    )
