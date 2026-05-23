"""Fetch and cache news headlines tailored to portfolio holdings via RSS feeds."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET

import httpx
from sqlmodel import Session, select

from app.constants.news_categories import (
    DEFAULT_NEWS_CATEGORY_ID,
    NEWS_CATEGORIES,
    NEWS_CATEGORY_BY_ID,
    NewsCategorySpec,
)
from app.models.models import Asset
from app.schemas.news import NewsArticle, NewsCategory, NewsFeedResponse, NewsOverviewResponse
from app.services.analytics_service import AnalyticsService
from app.services.news_holdings import (
    HoldingNewsProfile,
    article_matches_profiles,
    build_category_scoped_query,
    build_google_query,
    build_holding_profiles,
    build_holding_google_query,
    holdings_fingerprint,
)

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 30 * 60
MAX_ARTICLES_PER_CATEGORY = 12
MAX_OG_ENRICH = 10
OG_FETCH_CONCURRENCY = 4
USER_AGENT = "Mozilla/5.0 (compatible; WealthGraph/1.0; +https://github.com/wealthgraph)"
MRSS_NS = {"media": "http://search.yahoo.com/mrss/"}
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif")

_feed_cache: Dict[str, Tuple[datetime, List[NewsArticle]]] = {}
_supplemental_cache: Dict[str, Tuple[datetime, List[NewsArticle]]] = {}
_thumbnail_cache: Dict[str, str] = {}

OG_IMAGE_PATTERNS = (
    re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', re.I),
    re.compile(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', re.I),
    re.compile(r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']', re.I),
)


def _category_schema(spec: NewsCategorySpec) -> NewsCategory:
    return NewsCategory(
        id=spec.id,
        label=spec.label,
        color=spec.color,
        description=spec.description,
    )


def _google_news_rss_url(query: str) -> str:
    encoded = quote_plus(query)
    return f"https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en"


def _google_news_topic_rss_url(topic: str) -> str:
    """Topic-scoped Google News feed (BUSINESS, TECHNOLOGY, …)."""
    return f"https://news.google.com/rss/headlines/section/topic/{topic}?hl=en-US&gl=US&ceid=US:en"


def _category_scope_terms(spec: NewsCategorySpec) -> Tuple[str, ...]:
    if spec.query_scope:
        return spec.query_scope
    return tuple(part.strip() for part in spec.search_query.split(" OR ") if part.strip())


def _scoped_holding_query(profile: HoldingNewsProfile, spec: NewsCategorySpec) -> str:
    holding_query = build_holding_google_query(profile)
    return build_category_scoped_query(holding_query, scope_terms=_category_scope_terms(spec))


def _scoped_broad_query(terms: Sequence[str], spec: NewsCategorySpec) -> str:
    holding_query = build_google_query(terms, max_terms=8)
    return build_category_scoped_query(holding_query, scope_terms=_category_scope_terms(spec))


def _strip_html(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_pub_date(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    try:
        parsed = parsedate_to_datetime(raw)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError, IndexError):
        return None


def _article_id(category_id: str, url: str, title: str) -> str:
    digest = hashlib.sha256(f"{category_id}|{url}|{title}".encode()).hexdigest()
    return digest[:16]


def _looks_like_image_url(url: str) -> bool:
    lowered = url.lower().split("?", 1)[0]
    return lowered.endswith(IMAGE_EXTENSIONS) or "/image" in lowered or "images." in lowered


def _extract_thumbnail(item: ET.Element) -> Optional[str]:
    thumbnail = item.find("media:thumbnail", MRSS_NS)
    if thumbnail is not None:
        url = (thumbnail.get("url") or "").strip()
        if url:
            return url

    for content in item.findall("media:content", MRSS_NS):
        url = (content.get("url") or "").strip()
        if not url:
            continue
        medium = (content.get("medium") or "").lower()
        if medium == "image" or _looks_like_image_url(url):
            return url

    enclosure = item.find("enclosure")
    if enclosure is not None:
        url = (enclosure.get("url") or "").strip()
        enc_type = (enclosure.get("type") or "").lower()
        if url and (enc_type.startswith("image/") or _looks_like_image_url(url)):
            return url

    description = item.find("description")
    if description is not None and description.text:
        match = re.search(r"""<img[^>]+src=['"]([^'"]+)['"]""", description.text, re.I)
        if match:
            return match.group(1).strip()

    return None


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _parse_rss_items(xml_text: str, category_id: str) -> List[NewsArticle]:
    root = ET.fromstring(xml_text)
    channel = root.find("channel")
    if channel is None:
        channel = root

    articles: List[NewsArticle] = []
    for item in channel.findall("item"):
        title_el = item.find("title")
        link_el = item.find("link")
        if title_el is None or link_el is None:
            continue

        title = _strip_html(title_el.text or "")
        url = (link_el.text or "").strip()
        if not title or not url:
            continue

        pub_el = item.find("pubDate")
        source_el = item.find("source")
        source = source_el.text.strip() if source_el is not None and source_el.text else None
        desc_el = item.find("description")
        summary_raw = desc_el.text if desc_el is not None and desc_el.text else None
        summary = _strip_html(summary_raw) if summary_raw else None
        if summary and len(summary) > 220:
            summary = f"{summary[:217].rstrip()}…"

        articles.append(
            NewsArticle(
                id=_article_id(category_id, url, title),
                title=title,
                url=url,
                source=source,
                summary=summary or None,
                thumbnail_url=_extract_thumbnail(item),
                published_at=_parse_pub_date(pub_el.text if pub_el is not None else None),
                category_id=category_id,
            )
        )

    return articles


def _dedupe_articles(rows: Sequence[NewsArticle], *, limit: int) -> List[NewsArticle]:
    seen_titles: set[str] = set()
    merged: List[NewsArticle] = []

    for row in rows:
        if len(merged) >= limit:
            break
        key = _normalize_title(row.title)
        if not key or key in seen_titles:
            continue
        seen_titles.add(key)
        merged.append(row)

    return merged


def _merge_articles(
    primary: List[NewsArticle],
    supplemental: List[NewsArticle],
    *,
    limit: int,
) -> List[NewsArticle]:
    """Prefer thumbnail-bearing supplemental rows, then dedupe against Google News."""
    with_thumbs = [row for row in supplemental if row.thumbnail_url]
    without_thumbs = [row for row in supplemental if not row.thumbnail_url]
    combined = with_thumbs + without_thumbs + primary
    return _dedupe_articles(combined, limit=limit)


def _filter_relevant(
    articles: Sequence[NewsArticle],
    profiles: Sequence[HoldingNewsProfile],
    *,
    limit: int,
) -> List[NewsArticle]:
    if not profiles:
        return list(articles[:limit])
    matched = [row for row in articles if article_matches_profiles(row, profiles)]
    return matched[:limit]


def _cache_key(user_id: int, category_id: str, fingerprint: str) -> str:
    return f"{user_id}:{category_id}:{fingerprint}"


def _extract_og_image(html: str) -> Optional[str]:
    snippet = html[:80_000]
    for pattern in OG_IMAGE_PATTERNS:
        match = pattern.search(snippet)
        if match:
            url = match.group(1).strip()
            if url and _looks_like_image_url(url):
                return url
            if url.startswith("http"):
                return url
    return None


async def _fetch_og_image(client: httpx.AsyncClient, url: str) -> Optional[str]:
    cached = _thumbnail_cache.get(url)
    if cached:
        return cached
    try:
        response = await client.get(url, headers={"User-Agent": USER_AGENT}, timeout=8.0)
        response.raise_for_status()
        image = _extract_og_image(response.text)
        if image:
            _thumbnail_cache[url] = image
        return image
    except Exception:
        return None


async def _enrich_thumbnails(
    client: httpx.AsyncClient,
    articles: List[NewsArticle],
) -> List[NewsArticle]:
    targets = [index for index, row in enumerate(articles) if not row.thumbnail_url][:MAX_OG_ENRICH]
    if not targets:
        return articles

    semaphore = asyncio.Semaphore(OG_FETCH_CONCURRENCY)
    updated = list(articles)

    async def enrich_index(index: int) -> None:
        article = updated[index]
        async with semaphore:
            image = await _fetch_og_image(client, article.url)
        if image:
            updated[index] = article.model_copy(update={"thumbnail_url": image})

    await asyncio.gather(*(enrich_index(index) for index in targets))
    return updated


class NewsService:
    """Aggregates RSS headlines grouped by asset class, tailored to user holdings."""

    def get_overview(self) -> NewsOverviewResponse:
        return NewsOverviewResponse(
            categories=[_category_schema(spec) for spec in NEWS_CATEGORIES],
            default_category_id=DEFAULT_NEWS_CATEGORY_ID,
        )

    async def get_feed(
        self,
        category_id: Optional[str] = None,
        *,
        user_id: Optional[int] = None,
        session: Optional[Session] = None,
        force_refresh: bool = False,
    ) -> NewsFeedResponse:
        spec = NEWS_CATEGORY_BY_ID.get(category_id or DEFAULT_NEWS_CATEGORY_ID)
        if spec is None:
            spec = NEWS_CATEGORY_BY_ID[DEFAULT_NEWS_CATEGORY_ID]

        if user_id is None or session is None:
            raise ValueError("user_id and session are required for personalized news feeds")

        profiles, fingerprint = await self._load_holding_profiles(session, user_id, spec)
        holdings_queried = [profile.label for profile in profiles]

        articles, fetched_at = await self._get_cached_or_fetch(
            spec,
            user_id=user_id,
            fingerprint=fingerprint,
            profiles=profiles,
            force_refresh=force_refresh,
        )

        return NewsFeedResponse(
            category=_category_schema(spec),
            articles=articles,
            fetched_at=fetched_at,
            cache_ttl_seconds=CACHE_TTL_SECONDS,
            personalized=True,
            holdings_queried=holdings_queried,
        )

    async def refresh_all(self) -> None:
        """Warm supplemental publisher feeds (not user-specific)."""
        for spec in NEWS_CATEGORIES:
            try:
                await self._refresh_supplemental(spec)
            except Exception:
                logger.exception("Failed to refresh supplemental news for %s", spec.id)

    async def _load_holding_profiles(
        self,
        session: Session,
        user_id: int,
        spec: NewsCategorySpec,
    ):
        analytics = AnalyticsService(session=session, target_currency="USD")
        pnl = await analytics.get_pnl(user_id)
        pnl_by_id = {row.asset_id: row for row in pnl.assets if row.asset_id is not None}
        assets = list(session.exec(select(Asset).where(Asset.user_id == user_id)).all())
        profiles = build_holding_profiles(
            assets,
            pnl_by_id,
            module_types=spec.module_types,
        )
        return profiles, holdings_fingerprint(profiles)

    async def _get_cached_or_fetch(
        self,
        spec: NewsCategorySpec,
        *,
        user_id: int,
        fingerprint: str,
        profiles: Sequence,
        force_refresh: bool,
    ) -> Tuple[List[NewsArticle], datetime]:
        now = datetime.now(timezone.utc)
        key = _cache_key(user_id, spec.id, fingerprint)
        cached = _feed_cache.get(key)
        if cached and not force_refresh:
            fetched_at, articles = cached
            age = (now - fetched_at).total_seconds()
            if age < CACHE_TTL_SECONDS:
                return articles, fetched_at

        articles = await self._fetch_personalized_category(spec, profiles)
        fetched_at = datetime.now(timezone.utc)
        _feed_cache[key] = (fetched_at, articles)
        return articles, fetched_at

    async def _refresh_supplemental(self, spec: NewsCategorySpec) -> None:
        headers = {"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml"}
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            articles = await self._load_supplemental_feeds(client, spec, headers)
        _supplemental_cache[spec.id] = (datetime.now(timezone.utc), articles)

    async def _load_supplemental_feeds(
        self,
        client: httpx.AsyncClient,
        spec: NewsCategorySpec,
        headers: dict,
    ) -> List[NewsArticle]:
        cached = _supplemental_cache.get(spec.id)
        if cached:
            fetched_at, articles = cached
            if (datetime.now(timezone.utc) - fetched_at).total_seconds() < CACHE_TTL_SECONDS:
                return articles

        feed_urls = []
        if spec.media_rss_url:
            feed_urls.append(spec.media_rss_url)
        feed_urls.extend(spec.supplemental_rss_urls)

        combined: List[NewsArticle] = []
        for feed_url in feed_urls:
            try:
                response = await client.get(feed_url, headers=headers)
                response.raise_for_status()
                combined.extend(_parse_rss_items(response.text, spec.id))
            except Exception:
                logger.exception("Supplemental news feed failed for %s (%s)", spec.id, feed_url)

        if spec.google_news_topic:
            try:
                response = await client.get(
                    _google_news_topic_rss_url(spec.google_news_topic),
                    headers=headers,
                )
                response.raise_for_status()
                combined.extend(_parse_rss_items(response.text, spec.id))
            except Exception:
                logger.exception(
                    "Google News topic feed failed for %s (%s)",
                    spec.id,
                    spec.google_news_topic,
                )

        _supplemental_cache[spec.id] = (datetime.now(timezone.utc), combined)
        return combined

    async def _fetch_personalized_category(self, spec: NewsCategorySpec, profiles: Sequence) -> List[NewsArticle]:
        if not profiles:
            return []

        terms = tuple(
            phrase
            for profile in profiles
            for phrase in profile.query_phrases
        )
        headers = {"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml"}

        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            google_articles: List[NewsArticle] = []
            scope = _category_scope_terms(spec)
            queries = [_scoped_holding_query(profile, spec) for profile in profiles[:4]]
            if not queries:
                queries = [build_category_scoped_query(build_google_query(terms), scope_terms=scope)]

            for query in queries:
                try:
                    response = await client.get(_google_news_rss_url(query), headers=headers)
                    response.raise_for_status()
                    google_articles.extend(_parse_rss_items(response.text, spec.id))
                except Exception:
                    logger.exception("Google News query failed for %s: %s", spec.id, query)

            supplemental = await self._load_supplemental_feeds(client, spec, headers)
            merged = _merge_articles(google_articles, supplemental, limit=MAX_ARTICLES_PER_CATEGORY * 2)
            filtered = _filter_relevant(merged, profiles, limit=MAX_ARTICLES_PER_CATEGORY)

            if len(filtered) < 4:
                broad_query = _scoped_broad_query(terms, spec)
                try:
                    response = await client.get(_google_news_rss_url(broad_query), headers=headers)
                    response.raise_for_status()
                    broad_rows = _parse_rss_items(response.text, spec.id)
                    merged = _merge_articles(broad_rows, filtered, limit=MAX_ARTICLES_PER_CATEGORY * 2)
                    filtered = _filter_relevant(merged, profiles, limit=MAX_ARTICLES_PER_CATEGORY)
                except Exception:
                    logger.exception("Broad Google News query failed for %s", spec.id)

            enriched = await _enrich_thumbnails(client, filtered)
            enriched.sort(key=lambda row: (row.thumbnail_url is None, row.published_at or datetime.min.replace(tzinfo=timezone.utc)))
            return enriched[:MAX_ARTICLES_PER_CATEGORY]

        return []


def clear_news_cache() -> None:
    """Test helper — reset in-memory cache."""
    _feed_cache.clear()
    _supplemental_cache.clear()
    _thumbnail_cache.clear()


def clear_user_news_cache(user_id: int) -> None:
    """Drop personalized news feed cache entries for one user."""
    prefix = f"{user_id}:"
    keys = [key for key in _feed_cache if key.startswith(prefix)]
    for key in keys:
        _feed_cache.pop(key, None)
