"""News feed categories aligned with WealthGraph asset classes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class NewsCategorySpec:
    id: str
    label: str
    color: str
    description: str
    search_query: str
    module_types: Tuple[str, ...]
    media_rss_url: Optional[str] = None
    supplemental_rss_urls: Tuple[str, ...] = ()
    # Google News topic section (BUSINESS, TECHNOLOGY, …) to avoid general-news homograph noise.
    google_news_topic: Optional[str] = None
    # OR-group appended to holding queries so ticker searches stay in-domain.
    query_scope: Tuple[str, ...] = ()


NEWS_CATEGORIES: Tuple[NewsCategorySpec, ...] = (
    NewsCategorySpec(
        "stocks",
        "Stocks & ETFs",
        "#52c07a",
        "Equities, indices, and fund flows",
        "stock market OR S&P 500 OR equities",
        ("stock", "etf", "mutual_fund"),
        "https://feeds.marketwatch.com/marketwatch/topstories/",
        google_news_topic="BUSINESS",
        query_scope=("stock", "stocks", "market", "ETF", "shares", "trading", "equity", "Nasdaq", "NYSE"),
    ),
    NewsCategorySpec(
        "crypto",
        "Crypto",
        "#a87ec8",
        "Digital assets and blockchain markets",
        "cryptocurrency OR bitcoin OR ethereum",
        ("crypto",),
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        ("https://www.investing.com/rss/news_301.rss",),
        google_news_topic="TECHNOLOGY",
        query_scope=("crypto", "bitcoin", "blockchain", "ethereum", "token", "digital asset", "DeFi"),
    ),
    NewsCategorySpec(
        "commodities",
        "Commodities",
        "#d4af37",
        "News for your commodity holdings (ETFs, ETNs, futures)",
        "gold OR oil OR commodities market",
        ("commodities",),
        "https://oilprice.com/rss/main",
        google_news_topic="BUSINESS",
        query_scope=("commodities", "gold", "oil", "silver", "crude", "futures", "metal", "WTI", "gas"),
    ),
    NewsCategorySpec(
        "bonds",
        "Bonds & Rates",
        "#6db3f2",
        "Fixed income, treasuries, and yields",
        "bond market OR treasury yields OR interest rates",
        ("bonds",),
        "https://feeds.marketwatch.com/marketwatch/marketpulse/",
        google_news_topic="BUSINESS",
        query_scope=("bond", "treasury", "yield", "rates", "fixed income", "Fed", "interest rate"),
    ),
    NewsCategorySpec(
        "real_estate",
        "Real Estate",
        "#e8a838",
        "Housing, property, and mortgage trends",
        "real estate OR housing market OR mortgage rates",
        ("real_estate",),
        google_news_topic="BUSINESS",
        query_scope=("real estate", "housing", "mortgage", "property", "home prices", "rent"),
    ),
    NewsCategorySpec(
        "macro",
        "Macro & Cash",
        "#5bc0de",
        "Fed policy, inflation, and the broader economy",
        "federal reserve OR inflation OR economy",
        ("cash", "manual", "private", "retirement"),
        "https://feeds.marketwatch.com/marketwatch/economypolitics/",
        google_news_topic="BUSINESS",
        query_scope=("economy", "Fed", "inflation", "GDP", "central bank", "interest rate", "CPI"),
    ),
)

NEWS_CATEGORY_BY_ID: Dict[str, NewsCategorySpec] = {
    category.id: category for category in NEWS_CATEGORIES
}

DEFAULT_NEWS_CATEGORY_ID = "stocks"
