"""Tests for portfolio-aware news search term mapping."""

from types import SimpleNamespace

from app.constants.news_categories import NEWS_CATEGORY_BY_ID
from app.services.news_holdings import (
    article_matches_profile,
    article_matches_terms,
    build_category_scoped_query,
    build_google_query,
    build_holding_google_query,
    build_holding_profiles,
    build_holding_news_profile,
    extract_search_terms,
)
from app.services.news_service import _parse_rss_items, _scoped_holding_query

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <item>
      <title>Gold ETF GLD rises as inflation cools</title>
      <link>https://example.com/gld-rise</link>
      <description>SPDR Gold Shares climbed on softer CPI data.</description>
    </item>
    <item>
      <title>Tech stocks rally on earnings beat</title>
      <link>https://example.com/tech-rally</link>
      <description>Large-cap tech led gains.</description>
    </item>
  </channel>
</rss>
"""

SPY_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <item>
      <title>Russian spy ring dismantled in Europe</title>
      <link>https://example.com/russian-spy</link>
      <description>Authorities say the covert spy network operated for years.</description>
    </item>
    <item>
      <title>SPY ETF climbs to record as S&amp;P 500 rallies</title>
      <link>https://example.com/spy-etf</link>
      <description>The SPDR S&amp;P 500 ETF gained 1.2% as investors bought the index.</description>
    </item>
  </channel>
</rss>
"""

RUN_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <item>
      <title>Marathon runners prepare for city race</title>
      <link>https://example.com/marathon</link>
      <description>Thousands will run through downtown this weekend.</description>
    </item>
    <item>
      <title>RUN stock jumps after earnings beat</title>
      <link>https://example.com/run-stock</link>
      <description>Shares of Sunrun rose 8% in after-hours trading on Nasdaq.</description>
    </item>
  </channel>
</rss>
"""


def _asset(module_type: str, friendly_name: str, metadata: dict, asset_id: int = 1):
    return SimpleNamespace(
        id=asset_id,
        module_type=module_type,
        friendly_name=friendly_name,
        asset_metadata=metadata,
    )


def test_extract_search_terms_for_commodity_ticker():
    asset = _asset("commodities", "GLD", {"ticker": "GLD", "quantity": 10})
    terms = extract_search_terms(asset)
    assert "GLD" in terms
    assert "gold" in terms


def test_homograph_query_uses_contextual_phrases_not_bare_ticker():
    for ticker in ("SPY", "RUN", "CAN", "ALL"):
        asset = _asset("etf", ticker, {"ticker": ticker}, asset_id=1)
        profile = build_holding_news_profile(asset, current_value=1000.0)
        assert profile is not None
        query = build_holding_google_query(profile)
        assert f"{ticker} ETF" in query or f'"{ticker} ETF"' in query
        assert ticker not in query.split(" OR ")


def test_category_scoped_query_adds_business_scope():
    asset = _asset("etf", "SPY", {"ticker": "SPY"}, asset_id=1)
    profile = build_holding_news_profile(asset, current_value=1000.0)
    assert profile is not None
    query = _scoped_holding_query(profile, NEWS_CATEGORY_BY_ID["stocks"])
    assert "when:7d" in query
    assert "market" in query or "stock" in query
    assert "SPY ETF" in query or '"SPY ETF"' in query


def test_homograph_espionage_or_sports_articles_are_rejected():
    asset = _asset("etf", "SPY", {"ticker": "SPY"}, asset_id=1)
    profile = build_holding_news_profile(asset, current_value=1000.0)
    articles = _parse_rss_items(SPY_RSS, "stocks")

    assert profile is not None
    assert article_matches_profile(articles[0], profile) is False
    assert article_matches_profile(articles[1], profile) is True


def test_run_stock_article_requires_financial_context():
    asset = _asset("stock", "RUN", {"ticker": "RUN"}, asset_id=1)
    profile = build_holding_news_profile(asset, current_value=1000.0)
    articles = _parse_rss_items(RUN_RSS, "stocks")

    assert profile is not None
    assert article_matches_profile(articles[0], profile) is False
    assert article_matches_profile(articles[1], profile) is True


def test_build_holding_profiles_sorts_by_value():
    assets = [
        _asset("commodities", "SLV", {"ticker": "SLV"}, asset_id=1),
        _asset("commodities", "GLD", {"ticker": "GLD"}, asset_id=2),
    ]
    pnl_by_id = {
        1: SimpleNamespace(asset_id=1, current_value=1000.0),
        2: SimpleNamespace(asset_id=2, current_value=5000.0),
    }
    profiles = build_holding_profiles(assets, pnl_by_id, module_types=("commodities",))
    assert profiles[0].label == "GLD"
    assert "gold" in profiles[0].match_terms


def test_article_matches_terms_filters_unrelated_headlines():
    articles = _parse_rss_items(SAMPLE_RSS, "commodities")
    terms = ("GLD", "gold")
    matched = [row for row in articles if article_matches_terms(row, terms)]
    assert len(matched) == 1
    assert "GLD" in matched[0].title


def test_build_google_query_quotes_multi_word_terms():
    query = build_google_query(["GLD", "gold ETF"])
    assert '"gold ETF"' in query
    assert "GLD" in query


def test_build_category_scoped_query_wraps_scope_and_recency():
    query = build_category_scoped_query(
        '"SPY ETF" OR "S&P 500 ETF"',
        scope_terms=("stock", "market", "ETF"),
    )
    assert query.startswith("(")
    assert "stock" in query
    assert query.endswith("when:7d")
