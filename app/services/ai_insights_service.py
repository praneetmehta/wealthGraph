"""AI-powered portfolio insights via local Ollama."""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from sqlmodel import Session, desc, select

from app.constants.ai_models import (
    DAILY_BRIEF_MODELS,
    MAX_DAILY_BRIEF_ATTEMPTS,
    MIN_DAILY_BRIEF_ITEMS,
    resolve_ollama_model,
)
from app.constants.asset_taxonomy import get_module_label
from app.db.config import settings
from app.models.models import Snapshot, UserProfile
from app.schemas.ai_insights import (
    AiDailyBriefItem,
    AiDailyBriefResponse,
    AiDiversificationInsight,
    AiDiversificationResponse,
    OllamaModelOption,
    OllamaModelsResponse,
    OllamaStatusResponse,
)
from app.services.ai_progress import estimate_stream_progress
from app.services.ai_insights_cache import (
    get_daily_brief_entry,
    is_entry_valid,
    set_daily_brief_entry,
)
from app.services.analytics_service import AnalyticsService
from app.services.ollama_client import (
    chat_json,
    chat_json_stream,
    get_ollama_status,
    list_ollama_models,
    model_is_available,
)

logger = logging.getLogger(__name__)

ProgressFn = Callable[[Dict[str, Any]], None]


class AiInsightsService:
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

    async def get_status(self, *, model: Optional[str] = None) -> OllamaStatusResponse:
        target = resolve_ollama_model(model) if model else self.ollama_model
        available, message = await get_ollama_status(target)
        return OllamaStatusResponse(
            available=available,
            model=target,
            base_url=settings.OLLAMA_BASE_URL,
            message=message,
        )

    async def list_daily_brief_models(self) -> OllamaModelsResponse:
        try:
            installed = await list_ollama_models()
        except Exception:
            installed = []

        models = [
            OllamaModelOption(
                id=model_id,
                label=spec["label"],
                tier=spec["tier"],
                available=model_is_available(installed, model_id),
            )
            for model_id, spec in DAILY_BRIEF_MODELS.items()
        ]
        return OllamaModelsResponse(default=resolve_ollama_model(None), models=models)

    async def get_diversification_insight(
        self,
        user_id: int,
        *,
        refresh: bool = False,
    ) -> AiDiversificationResponse:
        """Rule-based diversification insight (no local LLM)."""
        del refresh  # retained for API compatibility

        pnl = await self.analytics.get_pnl(user_id)
        asset_rows = [
            {"module_type": item.module_type, "current_value": item.current_value}
            for item in pnl.assets
        ]
        rule_score = AnalyticsService._diversification_score(asset_rows)

        if not pnl.assets:
            insight = AiDiversificationInsight(
                score=0,
                label="No holdings",
                summary="Add assets to receive a diversification assessment.",
                bullets=["Track multiple asset types to improve spread."],
                model="heuristic",
                rule_based_score=0,
                source="fallback",
            )
            return AiDiversificationResponse(currency=self.target_currency, insight=insight)

        insight = self._heuristic_diversification_insight(rule_score, pnl.assets)
        return AiDiversificationResponse(currency=self.target_currency, insight=insight)

    async def get_daily_brief(
        self,
        user_id: int,
        *,
        refresh: bool = False,
        cache_only: bool = False,
    ) -> AiDailyBriefResponse:
        """Return cached brief when still valid; regenerate only when refresh=True."""
        if cache_only:
            cached = self._peek_daily_brief_cache(user_id)
            if cached is None:
                raise LookupError("No cached daily brief")
            return cached

        if not refresh:
            cached = await self._get_valid_daily_brief(user_id)
            if cached is not None:
                return cached

        return await self.materialize_daily_brief(user_id)

    def _peek_daily_brief_cache(self, user_id: int) -> Optional[AiDailyBriefResponse]:
        """Instant in-memory cache read — no DB or model work."""
        entry = get_daily_brief_entry(user_id, self.target_currency)
        if entry and isinstance(entry.value, AiDailyBriefResponse):
            return entry.value
        return None

    async def get_cached_daily_brief(self, user_id: int) -> Optional[AiDailyBriefResponse]:
        """Return a valid cached brief without invoking the model."""
        return await self._get_valid_daily_brief(user_id)

    async def _get_valid_daily_brief(self, user_id: int) -> Optional[AiDailyBriefResponse]:
        """Return cached brief if it matches the latest snapshot and portfolio state."""
        entry = get_daily_brief_entry(user_id, self.target_currency)
        if not entry or not isinstance(entry.value, AiDailyBriefResponse):
            return None

        snapshot_id = self._latest_snapshot_id(user_id)
        fingerprint = await self._portfolio_fingerprint(user_id)
        if not is_entry_valid(entry, snapshot_id=snapshot_id, fingerprint=fingerprint):
            return None
        return entry.value

    async def materialize_daily_brief(
        self,
        user_id: int,
        *,
        expected_snapshot_id: Optional[int] = None,
        on_progress: Optional[ProgressFn] = None,
        require_ai: bool = False,
    ) -> AiDailyBriefResponse:
        """Build the daily brief, cache it, and attach snapshot metadata."""
        model = self.ollama_model

        def emit(phase: str, progress: int, message: str, **extra: Any) -> None:
            if not on_progress:
                return
            on_progress({
                "type": "progress",
                "phase": phase,
                "progress": progress,
                "message": message,
                "estimated": phase == "generating",
                **extra,
            })

        emit("preparing", 5, "Reading portfolio snapshot…")

        pnl = await self.analytics.get_pnl(user_id)
        snapshot_id = expected_snapshot_id or self._latest_snapshot_id(user_id)

        if not pnl.assets:
            emit("caching", 98, "Finalising brief…")
            result = self._empty_daily_brief()
            result.snapshot_id = snapshot_id
            result.generated_at = datetime.now(timezone.utc).isoformat()
            set_daily_brief_entry(
                user_id,
                self.target_currency,
                result,
                snapshot_id=snapshot_id,
                fingerprint="empty",
            )
            emit("complete", 100, "Ready")
            return result

        emit("preparing", 12, "Computing analytics…")
        summary = await self.analytics.get_summary(user_id)
        context = self._build_daily_brief_context(pnl, summary, user_id)
        fingerprint = self._fingerprint_from_summary(pnl, summary)

        available, status_message = await get_ollama_status(model)
        if available:
            emit("thinking", 18, f"Starting {model}…")
            try:
                result = await self._generate_daily_brief(context, on_progress=on_progress)
            except Exception as exc:
                logger.exception("AI daily brief failed for model %s", model)
                if require_ai:
                    raise RuntimeError(
                        f"{model} failed to generate a brief — {exc}"
                    ) from exc
                emit("parsing", 90, "Model failed — using rule-based brief…")
                result = self._fallback_daily_brief(context, pnl, summary)
        else:
            if require_ai:
                raise RuntimeError(
                    status_message or f"Model '{model}' is unavailable — run: ollama pull {model}"
                )
            emit("parsing", 85, "Local AI offline — using rule-based brief…")
            result = self._fallback_daily_brief(context, pnl, summary)

        emit("caching", 96, "Saving brief…")
        result.snapshot_id = snapshot_id
        result.generated_at = datetime.now(timezone.utc).isoformat()
        set_daily_brief_entry(
            user_id,
            self.target_currency,
            result,
            snapshot_id=snapshot_id,
            fingerprint=fingerprint,
        )
        emit("complete", 100, "Ready")
        return result

    def _latest_snapshot_id(self, user_id: int) -> Optional[int]:
        snapshot = self.session.exec(
            select(Snapshot)
            .where(Snapshot.user_id == user_id)
            .order_by(desc(Snapshot.timestamp))
            .limit(1)
        ).first()
        return snapshot.id if snapshot else None

    async def _portfolio_fingerprint(self, user_id: int) -> str:
        pnl = await self.analytics.get_pnl(user_id)
        if not pnl.assets:
            return "empty"
        summary = await self.analytics.get_summary(user_id)
        return self._fingerprint_from_summary(pnl, summary)

    @staticmethod
    def _fingerprint_from_summary(pnl: Any, summary: Any) -> str:
        return (
            f"{round(float(summary.net_worth), 2)}:"
            f"{round(float(summary.total_invested), 2)}:"
            f"{int(summary.diversification_score)}:"
            f"{len(pnl.assets)}:"
            f"{int(summary.snapshot_count)}"
        )

    def _build_daily_brief_context(
        self,
        pnl: Any,
        summary: Any,
        user_id: int,
    ) -> Dict[str, Any]:
        portfolio = self._build_portfolio_context(pnl.assets, summary.diversification_score, user_id)
        gain_pct = (
            round(pnl.investment_gain / pnl.investment_cost_basis * 100, 1)
            if pnl.investment_cost_basis > 0
            else 0.0
        )
        return {
            **portfolio,
            "net_worth": round(float(summary.net_worth), 2),
            "total_invested": round(float(summary.investment_cost_basis), 2),
            "investment_cost_basis": round(float(summary.investment_cost_basis), 2),
            "investment_gain": round(float(summary.investment_gain), 2),
            "investment_return_pct": gain_pct,
            "total_unrealised_gain": round(float(summary.total_unrealised_gain), 2),
            "total_realised_gain": round(float(summary.total_realised_gain), 2),
            "overall_gain_pct": gain_pct,
            "period_return_pct": summary.period_return_pct,
            "max_drawdown_pct": summary.max_drawdown_pct,
            "volatility_pct": summary.volatility_pct,
            "snapshot_count": summary.snapshot_count,
        }

    async def _generate_daily_brief(
        self,
        context: Dict[str, Any],
        *,
        on_progress: Optional[ProgressFn] = None,
    ) -> AiDailyBriefResponse:
        top_names = [
            str(row.get("name", ""))
            for row in (context.get("top_holdings") or [])[:3]
            if row.get("name")
        ]
        holdings_hint = ", ".join(top_names) if top_names else "your largest holdings"

        system_prompt = (
            "You are a personal wealth coach writing a daily portfolio brief. "
            "Use ONLY the provided portfolio data — no generic advice. "
            "Reference specific holdings, module allocation percentages, net worth, "
            "gains/losses, drawdown, or risk appetite when relevant. "
            f"Prioritise commentary on: {holdings_hint}. "
            "Return JSON only with keys: headline (one concrete sentence), "
            f"items (array of {MIN_DAILY_BRIEF_ITEMS} to 5 objects). "
            "Each item must include kind (trade|tip|insight|action), title (max 8 words), "
            "detail (1-2 sentences, data-specific), priority (high|medium|low). "
            "Every item needs non-empty title and detail. Use distinct kinds. "
            'Example shape: {"headline":"Trim NVDA after 42% run","items":[{"kind":"trade",'
            '"title":"Reduce NVDA weight","detail":"NVDA is 42% of assets; redeploy 5-10% '
            'into bonds or cash to cut single-name risk.","priority":"high"}]}'
        )
        user_prompt = (
            "Generate today's actionable brief for this portfolio snapshot:\n"
            f"{json.dumps(context, default=str)}\n\n"
            f"Return at least {MIN_DAILY_BRIEF_ITEMS} distinct, portfolio-specific items. "
            "Do not repeat the same idea. No filler like 'review analytics' or "
            "'confirm target allocation' unless tied to a number in the data."
        )

        messages: List[Dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        def on_content(text: str, _chunk_len: int) -> None:
            if not on_progress:
                return
            approx_tokens = max(1, len(text) // 4)
            on_progress({
                "type": "progress",
                "phase": "generating",
                "progress": estimate_stream_progress(len(text)),
                "message": "Writing suggestions…",
                "estimated": True,
                "chars": len(text),
                "approx_tokens": approx_tokens,
            })

        headline = "Your portfolio brief for today."
        items: List[AiDailyBriefItem] = []
        parsed: Dict[str, Any] = {}

        for attempt in range(MAX_DAILY_BRIEF_ATTEMPTS):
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
                            "Daily brief stream JSON parse failed for %s: %s",
                            self.ollama_model,
                            exc,
                        )
                        parsed = await chat_json(messages, model=self.ollama_model)
                else:
                    if on_progress:
                        on_progress({
                            "type": "progress",
                            "phase": "generating",
                            "progress": 88,
                            "message": "Retrying for more suggestions…",
                            "estimated": False,
                        })
                    parsed = await chat_json(messages, model=self.ollama_model)
            except ValueError as exc:
                logger.warning(
                    "Daily brief JSON parse failed on attempt %d with %s: %s",
                    attempt + 1,
                    self.ollama_model,
                    exc,
                )
                if attempt + 1 >= MAX_DAILY_BRIEF_ATTEMPTS:
                    raise
                messages.append({
                    "role": "user",
                    "content": (
                        "Return valid JSON only with top-level keys headline and items. "
                        "No markdown fences or commentary outside the JSON object."
                    ),
                })
                continue

            if on_progress and attempt == 0:
                on_progress({
                    "type": "progress",
                    "phase": "parsing",
                    "progress": 94,
                    "message": "Parsing model response…",
                    "estimated": False,
                })

            headline = str(parsed.get("headline", "")).strip() or headline
            headline, raw_items = self.normalize_insights_payload(parsed, headline=headline)
            items = self._parse_brief_items(raw_items)
            if len(items) >= MIN_DAILY_BRIEF_ITEMS:
                break

            logger.warning(
                "Daily brief returned %d items (need %d) on attempt %d with model %s",
                len(items),
                MIN_DAILY_BRIEF_ITEMS,
                attempt + 1,
                self.ollama_model,
            )
            messages.append({"role": "assistant", "content": json.dumps(parsed)})
            messages.append({
                "role": "user",
                "content": (
                    f"You returned {len(items)} valid items but at least {MIN_DAILY_BRIEF_ITEMS} "
                    "are required. Return a new JSON object with headline and 3-5 distinct items. "
                    "Each item MUST have non-empty title and detail fields."
                ),
            })

        if len(items) < MIN_DAILY_BRIEF_ITEMS:
            raise ValueError(
                f"AI daily brief returned {len(items)} items; need at least {MIN_DAILY_BRIEF_ITEMS}"
            )

        return AiDailyBriefResponse(
            currency=self.target_currency,
            headline=headline,
            items=items[:5],
            model=self.ollama_model,
            source="ai",
        )

    @staticmethod
    def normalize_insights_payload(
        parsed: Dict[str, Any],
        *,
        headline: str = "",
    ) -> tuple[str, List[Any]]:
        """
        Coerce varied model JSON shapes into headline + items list.

        Reasoning models (e.g. Phi) often echo input keys or nest arrays under
        names like ``insights`` instead of the requested ``items`` field.
        """
        resolved_headline = headline.strip()
        for key in ("headline", "title", "summary"):
            value = parsed.get(key)
            if isinstance(value, str) and value.strip():
                resolved_headline = value.strip()
                break

        raw_items = parsed.get("items")
        if isinstance(raw_items, list):
            return resolved_headline, raw_items

        for key in ("insights", "newsInsights", "suggestions", "recommendations", "actions"):
            candidate = parsed.get(key)
            if isinstance(candidate, list):
                return resolved_headline, candidate
            if isinstance(candidate, dict):
                nested = candidate.get("items")
                if isinstance(nested, list):
                    return resolved_headline, nested

        # Ignore echoed portfolio/headline context keys from the user prompt.
        skip_keys = {
            "headline", "headlines", "title", "summary", "category", "currency",
            "top_holdings", "holdings", "net_worth", "investment_cost_basis",
            "investment_gain", "investment_return_pct", "category_exposure",
            "risk_appetite", "allocation", "modules", "diversification_score",
        }
        collected: List[Any] = []
        for key, value in parsed.items():
            if key in skip_keys:
                continue
            if isinstance(value, list):
                collected.extend(value)
            elif isinstance(value, dict):
                nested_items = value.get("items")
                if isinstance(nested_items, list):
                    collected.extend(nested_items)

        return resolved_headline, collected

    @staticmethod
    def _parse_brief_items(raw_items: List[Any]) -> List[AiDailyBriefItem]:
        allowed_kinds = {"trade", "tip", "insight", "action"}
        allowed_priority = {"high", "medium", "low"}
        numeric_priority = {1: "high", 2: "medium", 3: "low"}
        items: List[AiDailyBriefItem] = []

        for raw in raw_items:
            if not isinstance(raw, dict):
                continue
            kind = str(raw.get("kind", "tip")).strip().lower()
            if kind not in allowed_kinds:
                kind = "tip"
            title = str(raw.get("title", "")).strip()
            detail = str(
                raw.get("detail")
                or raw.get("description")
                or raw.get("body")
                or raw.get("text")
                or ""
            ).strip()
            if not title or not detail:
                continue
            priority_raw = raw.get("priority", "medium")
            if isinstance(priority_raw, (int, float)):
                priority = numeric_priority.get(int(priority_raw), "medium")
            else:
                priority = str(priority_raw).strip().lower()
                if priority not in allowed_priority:
                    priority = "medium"
            items.append(
                AiDailyBriefItem(
                    kind=kind,  # type: ignore[arg-type]
                    title=title,
                    detail=detail,
                    priority=priority,  # type: ignore[arg-type]
                )
            )
        return items

    def _fallback_daily_brief(
        self,
        context: Dict[str, Any],
        pnl: Any,
        summary: Any,
    ) -> AiDailyBriefResponse:
        items: List[AiDailyBriefItem] = []
        gross = float(context.get("gross_assets") or 0)
        div_score = int(summary.diversification_score)
        top_holdings = context.get("top_holdings") or []

        if top_holdings:
            top = top_holdings[0]
            top_pct = float(top.get("pct") or 0)
            if top_pct >= 35:
                items.append(
                    AiDailyBriefItem(
                        kind="trade",
                        title=f"Trim {top['name']} concentration",
                        detail=(
                            f"{top['name']} is {top_pct:.0f}% of assets. "
                            "Consider redeploying into a different module to reduce single-name risk."
                        ),
                        priority="high",
                    )
                )

        if div_score < 45:
            items.append(
                AiDailyBriefItem(
                    kind="tip",
                    title="Broaden asset mix",
                    detail=(
                        f"Diversification score is {div_score}/100. "
                        "Add an uncorrelated asset type such as commodities, bonds, or cash."
                    ),
                    priority="high" if div_score < 30 else "medium",
                )
            )

        if summary.max_drawdown_pct is not None and summary.max_drawdown_pct > 15:
            items.append(
                AiDailyBriefItem(
                    kind="insight",
                    title="Drawdown worth watching",
                    detail=(
                        f"Snapshots show {summary.max_drawdown_pct:.1f}% max drawdown. "
                        "Review whether position sizes match your risk appetite."
                    ),
                    priority="medium",
                )
            )

        if pnl.total_unrealised_gain > 0 and gross > 0:
            unreal_pct = round(pnl.total_unrealised_gain / gross * 100, 1)
            items.append(
                AiDailyBriefItem(
                    kind="action",
                    title="Lock in partial gains",
                    detail=(
                        f"Unrealised gains are {unreal_pct:.1f}% of portfolio. "
                        "Consider trimming winners to rebalance toward your target allocation."
                    ),
                    priority="medium",
                )
            )
        elif pnl.total_unrealised_gain < 0:
            items.append(
                AiDailyBriefItem(
                    kind="insight",
                    title="Underwater positions",
                    detail=(
                        f"Portfolio is down {abs(round(pnl.total_unrealised_gain, 0)):,.0f} "
                        f"{self.target_currency} unrealised. "
                        "Review cost basis before tax-loss harvesting or averaging down."
                    ),
                    priority="medium",
                )
            )

        if summary.snapshot_count < 8:
            items.append(
                AiDailyBriefItem(
                    kind="action",
                    title="Build snapshot history",
                    detail=(
                        f"Only {summary.snapshot_count} snapshots saved. "
                        "Regular snapshots unlock volatility and drawdown insights."
                    ),
                    priority="low",
                )
            )

        if not items:
            items.append(
                AiDailyBriefItem(
                    kind="tip",
                    title="Portfolio looks balanced",
                    detail="No urgent flags from rule-based checks. Review analytics for deeper trends.",
                    priority="low",
                )
            )

        items = self._enrich_fallback_items(items, context, pnl, summary)

        headline = "Rule-based brief — local AI was not used."
        if gross > 0:
            headline = (
                f"Rule-based brief for {round(gross, 0):,.0f} {self.target_currency} "
                f"({len(items)} data-driven suggestions)."
            )

        return AiDailyBriefResponse(
            currency=self.target_currency,
            headline=headline,
            items=items[:5],
            model=self.ollama_model,
            source="fallback",
        )

    def _enrich_fallback_items(
        self,
        items: List[AiDailyBriefItem],
        context: Dict[str, Any],
        pnl: Any,
        summary: Any,
    ) -> List[AiDailyBriefItem]:
        """Add portfolio-specific items until we reach the minimum — no generic filler."""
        enriched = list(items)
        top_holdings = context.get("top_holdings") or []
        allocation = context.get("allocation_by_module") or []

        def add(item: AiDailyBriefItem) -> None:
            if len(enriched) >= MIN_DAILY_BRIEF_ITEMS:
                return
            if any(existing.title == item.title for existing in enriched):
                return
            enriched.append(item)

        if len(top_holdings) > 1:
            second = top_holdings[1]
            add(
                AiDailyBriefItem(
                    kind="tip",
                    title=f"Review {second['name']} sizing",
                    detail=(
                        f"{second['name']} is {float(second.get('pct', 0)):.0f}% of assets. "
                        "Check whether its weight still matches your target allocation."
                    ),
                    priority="medium",
                )
            )

        if allocation:
            top_module = allocation[0]
            add(
                AiDailyBriefItem(
                    kind="insight",
                    title=f"{top_module['label']} dominates mix",
                    detail=(
                        f"{top_module['label']} is {float(top_module.get('pct', 0)):.0f}% of the portfolio. "
                        "Consider whether that module concentration fits your risk profile."
                    ),
                    priority="medium",
                )
            )

        if summary.period_return_pct is not None:
            add(
                AiDailyBriefItem(
                    kind="insight",
                    title="Recent period return",
                    detail=(
                        f"Period return is {summary.period_return_pct:+.1f}%. "
                        "Compare this to your benchmark and risk budget in Analytics."
                    ),
                    priority="low",
                )
            )

        risk = context.get("risk_appetite_1_to_5")
        if risk is not None and summary.max_drawdown_pct is not None:
            add(
                AiDailyBriefItem(
                    kind="action",
                    title="Stress-test risk fit",
                    detail=(
                        f"Risk appetite is {risk}/5 while max drawdown is "
                        f"{summary.max_drawdown_pct:.1f}%. "
                        "Adjust position sizes if that mismatch feels uncomfortable."
                    ),
                    priority="medium",
                )
            )

        return enriched

    def _empty_daily_brief(self) -> AiDailyBriefResponse:
        return AiDailyBriefResponse(
            currency=self.target_currency,
            headline="Add your first assets to unlock personalised guidance.",
            items=[
                AiDailyBriefItem(
                    kind="action",
                    title="Track your holdings",
                    detail="Add stocks, crypto, cash, or property on the Wealth page to get trade ideas and tips.",
                    priority="high",
                ),
                AiDailyBriefItem(
                    kind="tip",
                    title="Set your risk profile",
                    detail="Complete onboarding preferences so suggestions align with your risk appetite.",
                    priority="medium",
                ),
                AiDailyBriefItem(
                    kind="insight",
                    title="Explore the dashboard",
                    detail="Once assets are tracked, Today will surface trade ideas and portfolio insights here.",
                    priority="low",
                ),
            ],
            model=self.ollama_model,
            source="fallback",
        )

    def _build_portfolio_context(
        self,
        assets: List[Any],
        rule_score: int,
        user_id: int,
    ) -> Dict[str, Any]:
        gross = sum(max(0.0, float(a.current_value)) for a in assets)
        by_module: Dict[str, float] = defaultdict(float)
        holdings: List[Dict[str, Any]] = []

        for asset in assets:
            value = float(asset.current_value)
            if value <= 0:
                continue
            by_module[asset.module_type] += value
            holdings.append({
                "name": asset.friendly_name,
                "module_type": asset.module_type,
                "value": round(value, 2),
                "pct": round(value / gross * 100, 1) if gross > 0 else 0.0,
            })

        holdings.sort(key=lambda row: row["value"], reverse=True)

        allocation = [
            {
                "module_type": module_type,
                "label": get_module_label(module_type),
                "value": round(value, 2),
                "pct": round(value / gross * 100, 1) if gross > 0 else 0.0,
            }
            for module_type, value in sorted(by_module.items(), key=lambda item: item[1], reverse=True)
        ]

        profile = self.session.exec(
            select(UserProfile).where(UserProfile.user_id == user_id)
        ).first()
        risk_appetite = None
        if profile and profile.preference_vector:
            risk_appetite = profile.preference_vector.get("risk_appetite")

        return {
            "currency": self.target_currency,
            "gross_assets": round(gross, 2),
            "allocation_by_module": allocation,
            "top_holdings": holdings[:8],
            "rule_based_diversification_score": rule_score,
            "risk_appetite_1_to_5": risk_appetite,
        }

    @staticmethod
    def _heuristic_diversification_insight(rule_score: int, assets: List[Any]) -> AiDiversificationInsight:
        gross = sum(max(0.0, float(a.current_value)) for a in assets)
        top = max(assets, key=lambda a: float(a.current_value))
        top_pct = round(float(top.current_value) / gross * 100, 1) if gross > 0 else 0.0
        module_types = {str(a.module_type) for a in assets if float(a.current_value) > 0}

        if rule_score >= 70:
            label = "Well diversified"
            summary = "Module mix is reasonably spread using the Herfindahl-based diversification score."
        elif rule_score >= 45:
            label = "Moderate spread"
            summary = "Allocation spread is moderate — concentration in top modules or holdings may be elevated."
        else:
            label = "Concentrated"
            summary = "Holdings are concentrated in few modules or positions relative to total assets."

        bullets = [
            f"Largest position: {top.friendly_name} ({top_pct}% of assets).",
        ]
        if len(module_types) <= 1:
            bullets.append("All value sits in one asset module — add another type to reduce concentration.")
        elif len(module_types) == 2:
            bullets.append("Only two asset modules represented — a third uncorrelated type would widen spread.")
        else:
            bullets.append(f"{len(module_types)} asset modules represented — review weights against your targets.")
        if top_pct >= 40:
            bullets.append(f"{top.friendly_name} dominates the book; trimming would lower single-name risk.")

        return AiDiversificationInsight(
            score=rule_score,
            label=label,
            summary=summary,
            bullets=bullets[:4],
            model="heuristic",
            rule_based_score=rule_score,
            source="fallback",
        )
