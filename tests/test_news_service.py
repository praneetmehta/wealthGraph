import pytest
from types import SimpleNamespace

from app.services.news_service import NewsService, clear_news_cache, _merge_articles, _parse_rss_items

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
  <channel>
    <title>Test Feed</title>
    <item>
      <title>Gold prices rise on inflation data</title>
      <link>https://example.com/gold-prices</link>
      <pubDate>Mon, 20 May 2026 12:00:00 GMT</pubDate>
      <source url="https://example.com">Example News</source>
      <description>Gold rallied after CPI surprised to the upside.</description>
      <media:content url="https://cdn.example.com/gold.jpg" medium="image" />
    </item>
    <item>
      <title>Bitcoin holds above key level</title>
      <link>https://example.com/btc-holds</link>
      <pubDate>Tue, 21 May 2026 08:30:00 GMT</pubDate>
      <source url="https://example.com">Crypto Daily</source>
    </item>
  </channel>
</rss>
"""


def test_parse_rss_items_extracts_headlines_and_thumbnails():
    articles = _parse_rss_items(SAMPLE_RSS, "commodities")
    assert len(articles) == 2
    assert articles[0].title == "Gold prices rise on inflation data"
    assert articles[0].thumbnail_url == "https://cdn.example.com/gold.jpg"
    assert articles[0].summary == "Gold rallied after CPI surprised to the upside."
    assert articles[0].source == "Example News"
    assert articles[0].published_at is not None


def test_merge_articles_prioritizes_thumbnails_and_dedupes_titles():
    primary = _parse_rss_items(SAMPLE_RSS, "commodities")
    supplemental = [
        primary[0].model_copy(update={"title": "Gold prices rise on inflation data"}),
        primary[1],
    ]
    merged = _merge_articles(primary, supplemental, limit=12)
    assert len(merged) == 2
    assert merged[0].thumbnail_url is not None


def test_news_service_overview_lists_categories():
    service = NewsService()
    overview = service.get_overview()
    assert len(overview.categories) >= 6
    assert any(category.id == "crypto" for category in overview.categories)
    assert overview.default_category_id == "stocks"


@pytest.mark.asyncio
async def test_get_feed_uses_cache(monkeypatch, session):
    clear_news_cache()
    service = NewsService()
    calls = {"count": 0}

    async def fake_fetch(spec, profiles):
        calls["count"] += 1
        return _parse_rss_items(SAMPLE_RSS, spec.id)

    async def fake_profiles(session, user_id, spec):
        profile = SimpleNamespace(label="GLD", asset_id=1, search_terms=("GLD", "gold"))
        return [profile], "gld"

    monkeypatch.setattr(service, "_fetch_personalized_category", fake_fetch)
    monkeypatch.setattr(service, "_load_holding_profiles", fake_profiles)

    first = await service.get_feed("crypto", user_id=1, session=session)
    second = await service.get_feed("crypto", user_id=1, session=session)

    assert len(first.articles) == 2
    assert first.personalized is True
    assert second.fetched_at == first.fetched_at
    assert calls["count"] == 1

    third = await service.get_feed("crypto", user_id=1, session=session, force_refresh=True)
    assert third.fetched_at >= first.fetched_at
    assert calls["count"] == 2


@pytest.mark.asyncio
async def test_get_feed_empty_without_holdings(session, monkeypatch):
    clear_news_cache()
    service = NewsService()

    async def fake_profiles(session, user_id, spec):
        return [], "none"

    monkeypatch.setattr(service, "_load_holding_profiles", fake_profiles)

    feed = await service.get_feed("commodities", user_id=1, session=session)
    assert feed.articles == []
    assert feed.holdings_queried == []
