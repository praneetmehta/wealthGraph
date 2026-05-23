"""Generate portfolio-aware actionable insights from newsroom headlines."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from sqlmodel import Session, select

from app.constants.ai_models import resolve_ollama_model
from app.constants.news_categories import NEWS_CATEGORY_BY_ID, NewsCategorySpec
from app.constants.news_insights import (
    MAX_NEWS_INSIGHT_ATTEMPTS,
    MAX_NEWS_INSIGHT_ITEMS,
    MIN_NEWS_INSIGHT_ITEMS,
)
from app.db.config import settings
from app.schemas.ai_insights import AiDailyBriefItem
from app.schemas.news import NewsActionableInsightsResponse, NewsFeedResponse
from app.services.ai_insights_cache import (
    get_news_insights_entry,
    is_entry_valid,
    set_news_insights_entry,
)
from app.services.ai_insights_service import AiInsightsService
from app.services.ai_progress import estimate_stream_progress
from app.services.analytics_service import AnalyticsService
from app.services.news_service import NewsService
from app.services.ollama_client import chat_json, chat_json_stream, get_ollama_status

logger = logging.getLogger(__name__)

ProgressFn = Callable[[Dict[str, Any]], None]


class NewsInsightsService:
    """Combines news headlines with portfolio context for actionable AI insights."""

    def __init__(
        self,
        session: Session,
        target_currency: str,
        *,
        ollama_model: Optional[str] = None,
    ):
        self.session = session
        self.target_currency = target_currency.upper()
        self.ollama_model = resolve_ollama_model(ollama_model)
        self.analytics = AnalyticsService(session=session, target_currency=target_currency)
        self.news = NewsService()
        self._ai_helper = AiInsightsService(
            session=session,
            target_currency=target_currency,
            ollama_model=self.ollama_model,
        )

    def _peek_cache(self, user_id: int, category_id: str) -> Optional[NewsActionableInsightsResponse]:
        entry = get_news_insights_entry(user_id, self.target_currency, category_id)
        if entry and isinstance(entry.value, NewsActionableInsightsResponse):
            return entry.value
        return None

    async def get_insights(
        self,
        user_id: int,
        category_id: str,
        *,
        refresh: bool = False,
        cache_only: bool = False,
    ) -> NewsActionableInsightsResponse:
        if cache_only:
            cached = self._peek_cache(user_id, category_id)
            if cached is None:
                raise LookupError("No cached news insights")
            return cached

        if not refresh:
            valid = await self._get_valid_cached(user_id, category_id)
            if valid is not None:
                return valid

        return await self.materialize_insights(user_id, category_id)

    async def materialize_insights(
        self,
        user_id: int,
        category_id: str,
        *,
        on_progress: Optional[ProgressFn] = None,
        require_ai: bool = False,
    ) -> NewsActionableInsightsResponse:
        spec = self._require_category(category_id)

        def emit(phase: str, progress: int, message: str, *, estimated: bool = False) -> None:
            if on_progress:
                on_progress({
                    "type": "progress",
                    "phase": phase,
                    "progress": progress,
                    "message": message,
                    "estimated": estimated,
                })

        emit("preparing", 8, "Loading headlines and portfolio…")
        feed = await self.news.get_feed(category_id, user_id=user_id, session=self.session)
        pnl = await self.analytics.get_pnl(user_id)
        summary = await self.analytics.get_summary(user_id)
        fingerprint = self._insights_fingerprint(user_id, category_id, feed, pnl, summary)
        context = self._build_context(spec, feed, pnl, summary, user_id)

        emit("checking", 18, f"Checking local model ({self.ollama_model})…")
        available, status_message = await get_ollama_status(self.ollama_model)

        result: NewsActionableInsightsResponse
        if available:
            try:
                emit("generating", 28, "Connecting to local AI…")
                result = await self._generate_insights(context, spec.id, on_progress=on_progress)
            except Exception:
                logger.exception("News insights AI failed for model %s", self.ollama_model)
                emit("parsing", 85, "Model failed — using rule-based insights…")
                result = self._fallback_insights(context, spec)
        else:
            if require_ai:
                raise RuntimeError(
                    status_message or f"Model '{self.ollama_model}' is unavailable — run: ollama pull {self.ollama_model}"
                )
            emit("parsing", 85, "Local AI offline — using rule-based insights…")
            result = self._fallback_insights(context, spec)

        result.generated_at = datetime.now(timezone.utc).isoformat()
        emit("caching", 96, "Saving insights…")
        set_news_insights_entry(
            user_id,
            self.target_currency,
            category_id,
            result,
            fingerprint=fingerprint,
        )
        emit("complete", 100, "Ready")
        return result

    async def _get_valid_cached(
        self,
        user_id: int,
        category_id: str,
    ) -> Optional[NewsActionableInsightsResponse]:
        entry = get_news_insights_entry(user_id, self.target_currency, category_id)
        if not entry or not isinstance(entry.value, NewsActionableInsightsResponse):
            return None

        feed = await self.news.get_feed(category_id, user_id=user_id, session=self.session)
        pnl = await self.analytics.get_pnl(user_id)
        summary = await self.analytics.get_summary(user_id)
        fingerprint = self._insights_fingerprint(user_id, category_id, feed, pnl, summary)
        if not is_entry_valid(entry, snapshot_id=None, fingerprint=fingerprint):
            return None
        return entry.value

    @staticmethod
    def _require_category(category_id: str) -> NewsCategorySpec:
        spec = NEWS_CATEGORY_BY_ID.get(category_id)
        if spec is None:
            raise ValueError(f"Unknown news category: {category_id}")
        return spec

    def _insights_fingerprint(
        self,
        user_id: int,
        category_id: str,
        feed: NewsFeedResponse,
        pnl: Any,
        summary: Any,
    ) -> str:
        portfolio_fp = AiInsightsService._fingerprint_from_summary(pnl, summary)
        headline_fp = "|".join(article.id for article in feed.articles[:8])
        return f"{category_id}:{feed.fetched_at.isoformat()}:{portfolio_fp}:{headline_fp}"

    def _build_context(
        self,
        spec: NewsCategorySpec,
        feed: NewsFeedResponse,
        pnl: Any,
        summary: Any,
        user_id: int,
    ) -> Dict[str, Any]:
        module_types = set(spec.module_types)
        relevant_assets = [
            asset for asset in pnl.assets
            if asset.module_type in module_types and float(asset.current_value) != 0
        ]
        portfolio = self._ai_helper._build_portfolio_context(  # noqa: SLF001
            relevant_assets or [a for a in pnl.assets if float(a.current_value) > 0],
            summary.diversification_score,
            user_id,
        )

        headlines = [
            {
                "title": article.title,
                "source": article.source,
                "summary": article.summary,
                "published_at": article.published_at.isoformat() if article.published_at else None,
            }
            for article in feed.articles[:8]
        ]

        category_value = sum(
            max(0.0, float(asset.current_value))
            for asset in pnl.assets
            if asset.module_type in module_types
        )
        category_gain = sum(
            float(asset.total_gain)
            for asset in pnl.assets
            if asset.module_type in module_types
        )

        return {
            "category": {
                "id": spec.id,
                "label": spec.label,
                "description": spec.description,
            },
            "currency": self.target_currency,
            "headlines": headlines,
            "category_exposure": {
                "value": round(category_value, 2),
                "gain": round(category_gain, 2),
                "pct_of_net_worth": round(
                    category_value / float(summary.net_worth) * 100, 1
                ) if summary.net_worth else 0.0,
            },
            "net_worth": round(float(summary.net_worth), 2),
            "investment_cost_basis": round(float(summary.investment_cost_basis), 2),
            "investment_gain": round(float(summary.investment_gain), 2),
            "investment_return_pct": round(float(summary.investment_return_pct), 1),
            **portfolio,
        }

    async def _generate_insights(
        self,
        context: Dict[str, Any],
        category_id: str,
        *,
        on_progress: Optional[ProgressFn] = None,
    ) -> NewsActionableInsightsResponse:
        category_label = context.get("category", {}).get("label", category_id)
        holdings = context.get("top_holdings") or []
        holding_names = ", ".join(
            str(row.get("name", "")) for row in holdings[:3] if row.get("name")
        ) or "your holdings in this category"

        system_prompt = (
            "You are a personal wealth analyst connecting breaking news to a specific portfolio. "
            "Use ONLY the supplied headlines and portfolio data. "
            f"Category focus: {category_label}. "
            f"Prioritise holdings: {holding_names}. "
            "Each insight must cite a headline theme AND a portfolio fact (holding name, exposure %, gain/loss, or allocation). "
            "Return JSON only. Do NOT repeat or rename fields from the input snapshot. "
            "Required top-level keys: headline (one concrete sentence tying news to the portfolio), "
            f"items (array of {MIN_NEWS_INSIGHT_ITEMS} to {MAX_NEWS_INSIGHT_ITEMS} objects). "
            "Each item: kind (trade|tip|insight|action), title (max 8 words), "
            "detail (1-2 sentences referencing news + portfolio), priority (high|medium|low). "
            "Use distinct kinds. No generic filler. "
            'Example: {"headline":"SPY strength supports your largest ETF position",'
            '"items":[{"kind":"insight","title":"SPY rally aligns with holdings",'
            '"detail":"Headlines show SPY at record highs while SPY is 18% of your portfolio.",'
            '"priority":"high"}]}'
        )
        user_prompt = (
            "Generate actionable newsroom insights for this portfolio snapshot:\n"
            f"{json.dumps(context, default=str)}\n\n"
            f"Return a NEW JSON object with headline and at least {MIN_NEWS_INSIGHT_ITEMS} distinct items. "
            "Do not echo the input JSON structure."
        )

        messages: List[Dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        def on_content(text: str, _chunk_len: int) -> None:
            if not on_progress:
                return
            on_progress({
                "type": "progress",
                "phase": "generating",
                "progress": estimate_stream_progress(len(text)),
                "message": "Writing news insights…",
                "estimated": True,
                "chars": len(text),
                "approx_tokens": max(1, len(text) // 4),
            })

        headline = f"News insights for {category_label}"
        items: List[AiDailyBriefItem] = []
        parsed: Dict[str, Any] = {}

        for attempt in range(MAX_NEWS_INSIGHT_ATTEMPTS):
            try:
                if attempt == 0:
                    try:
                        parsed = await chat_json_stream(
                            messages,
                            model=self.ollama_model,
                            on_content=on_content,
                        )
                    except ValueError as exc:
                        logger.warning(
                            "News insights stream JSON parse failed for %s: %s",
                            self.ollama_model,
                            exc,
                        )
                        parsed = await chat_json(messages, model=self.ollama_model)
                else:
                    parsed = await chat_json(messages, model=self.ollama_model)
            except ValueError as exc:
                logger.warning(
                    "News insights JSON parse failed on attempt %d with %s: %s",
                    attempt + 1,
                    self.ollama_model,
                    exc,
                )
                if attempt + 1 >= MAX_NEWS_INSIGHT_ATTEMPTS:
                    raise
                messages.append({
                    "role": "user",
                    "content": (
                        "Return valid JSON only with top-level keys headline and items. "
                        "No markdown fences or commentary outside the JSON object."
                    ),
                })
                continue

            headline = str(parsed.get("headline", "")).strip() or headline
            _, raw_items = AiInsightsService.normalize_insights_payload(parsed, headline=headline)
            items = AiInsightsService._parse_brief_items(raw_items)
            if len(items) >= MIN_NEWS_INSIGHT_ITEMS:
                break

            logger.warning(
                "News insights returned %d items (need %d) on attempt %d with model %s",
                len(items),
                MIN_NEWS_INSIGHT_ITEMS,
                attempt + 1,
                self.ollama_model,
            )
            messages.append({"role": "assistant", "content": json.dumps(parsed)})
            messages.append({
                "role": "user",
                "content": (
                    f"You returned {len(items)} valid items but at least {MIN_NEWS_INSIGHT_ITEMS} "
                    "are required. Return a NEW JSON object with top-level keys headline and items only. "
                    "Each item MUST have non-empty title and detail fields."
                ),
            })

        if len(items) < MIN_NEWS_INSIGHT_ITEMS:
            raise ValueError(
                f"AI news insights returned {len(items)} items; need at least {MIN_NEWS_INSIGHT_ITEMS}"
            )

        return NewsActionableInsightsResponse(
            category_id=category_id,
            currency=self.target_currency,
            headline=headline,
            items=items[:MAX_NEWS_INSIGHT_ITEMS],
            model=self.ollama_model,
            source="ai",
        )

    def _fallback_insights(
        self,
        context: Dict[str, Any],
        spec: NewsCategorySpec,
    ) -> NewsActionableInsightsResponse:
        items: List[AiDailyBriefItem] = []
        headlines = context.get("headlines") or []
        holdings = context.get("top_holdings") or []
        exposure = context.get("category_exposure") or {}
        category_pct = float(exposure.get("pct_of_net_worth") or 0)
        category_gain = float(exposure.get("gain") or 0)

        if headlines and holdings:
            top = holdings[0]
            items.append(
                AiDailyBriefItem(
                    kind="trade",
                    title=f"Watch {top.get('name', spec.label)}",
                    detail=(
                        f"Headline: “{headlines[0]['title']}”. "
                        f"You hold {top.get('name')} at {top.get('pct', 0):.0f}% of gross assets — "
                        "review whether today's news changes your thesis."
                    ),
                    priority="high",
                )
            )

        if category_pct >= 25:
            items.append(
                AiDailyBriefItem(
                    kind="action",
                    title="Review category weight",
                    detail=(
                        f"{spec.label} is {category_pct:.0f}% of net worth. "
                        "Use today's headlines to decide if rebalancing is warranted."
                    ),
                    priority="medium",
                )
            )

        if category_gain != 0 and headlines:
            direction = "gains" if category_gain > 0 else "losses"
            items.append(
                AiDailyBriefItem(
                    kind="insight",
                    title=f"News vs {direction}",
                    detail=(
                        f"Category P&L is {category_gain:+,.0f} {self.target_currency}. "
                        f"Cross-check against: “{headlines[min(1, len(headlines) - 1)]['title']}”."
                    ),
                    priority="medium",
                )
            )

        if len(items) < MIN_NEWS_INSIGHT_ITEMS:
            items.append(
                AiDailyBriefItem(
                    kind="tip",
                    title="Build category exposure",
                    detail=(
                        f"No meaningful {spec.label} holdings yet. "
                        "Read today's headlines before adding positions in this class."
                    ),
                    priority="low",
                )
            )

        while len(items) < MIN_NEWS_INSIGHT_ITEMS:
            items.append(
                AiDailyBriefItem(
                    kind="tip",
                    title="Stay informed",
                    detail=f"Scan {spec.label} headlines weekly against your target allocation.",
                    priority="low",
                )
            )

        headline = (
            f"{spec.label} headlines meet a "
            f"{category_pct:.0f}% portfolio slice"
            if category_pct > 0
            else f"{spec.label} headlines — no dedicated holdings yet"
        )

        return NewsActionableInsightsResponse(
            category_id=spec.id,
            currency=self.target_currency,
            headline=headline,
            items=items[:MAX_NEWS_INSIGHT_ITEMS],
            model="heuristic",
            source="fallback",
        )
