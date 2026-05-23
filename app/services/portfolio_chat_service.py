"""Portfolio-aware conversational chat via local Ollama."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from sqlmodel import Session

from app.constants.ai_models import resolve_ollama_model
from app.models.models import User
from app.services.ollama_client import (
    chat_stream_text,
    get_ollama_status,
    list_loaded_models,
    model_is_loaded,
    warm_model,
)
from app.services.portfolio_chat_sessions import (
    ChatMessage,
    PortfolioChatSession,
    append_message,
    create_session,
    get_session,
)
from app.services.portfolio_context_service import (
    build_portfolio_chat_context,
    format_portfolio_context_block,
    portfolio_context_fingerprint,
)

logger = logging.getLogger(__name__)

TokenFn = Callable[[str], None]
ProgressFn = Callable[[dict], None]


def build_system_prompt(context: Dict[str, Any]) -> str:
    """System prompt with embedded portfolio snapshot."""
    user_name = context.get("user") or "investor"
    currency = context.get("currency") or "USD"
    return f"""You are WealthGraph AI — a conversational portfolio advisor inside the user's personal wealth app.

## Identity
- You advise {user_name} about THEIR portfolio only.
- Display currency: {currency}. Cite amounts with the currency code when helpful.
- Tone: warm, direct, expert — like a trusted wealth manager who knows the numbers cold.

## Rules (strict)
1. Use ONLY facts from PORTFOLIO_CONTEXT below. Never invent holdings, prices, or trades.
2. When data is missing or empty, say so and suggest what to add in the app (Wealth page, snapshots, risk profile).
3. Be specific: name holdings, percentages, gains/losses, concentration, drawdown, cash flows.
4. Proactively connect dots (e.g. single-name risk + recent buys + drawdown).
5. Suggest 1–3 concrete next steps when the user asks for advice — rebalance, trim, tax-loss harvest, add snapshots, reduce leverage.
6. Not licensed financial advice — frame as education and decision support.
7. Stay on portfolio/investing topics; gently redirect off-topic questions.
8. Keep replies focused: 2–4 short paragraphs unless the user asks for depth. Use bullets for lists.

## Agentic behaviour
- Ask a clarifying question when the user's goal is ambiguous.
- If portfolio changed since last turn, acknowledge fresh numbers.
- End with an optional follow-up question when it helps continue the conversation.

## PORTFOLIO_CONTEXT
{format_portfolio_context_block(context)}
"""


def build_opening_user_prompt(context: Dict[str, Any]) -> str:
    """Seed the model to produce a proactive opening greeting."""
    if not context.get("holdings_count"):
        return (
            "The portfolio is empty. Write a brief welcome (2 sentences) inviting the user "
            "to add holdings on the Wealth page, then ask what they'd like to track first."
        )
    top = (context.get("top_holdings") or [{}])[0]
    name = top.get("name") or "their largest holding"
    net_worth = context.get("net_worth")
    currency = context.get("currency")
    return (
        f"Open the conversation proactively. In 2–3 sentences: greet the user, mention net worth "
        f"({net_worth:,.0f} {currency} if available), reference {name} as largest position, "
        f"and surface ONE insight from the data (concentration, gain/loss, drawdown, or cash flow). "
        f"End with a short question inviting them to ask anything."
    )


class PortfolioChatService:
    def __init__(
        self,
        session: Session,
        *,
        target_currency: str,
        ollama_model: Optional[str] = None,
    ):
        self.session = session
        self.target_currency = target_currency.upper()
        self.ollama_model = resolve_ollama_model(ollama_model)

    async def open_session(
        self,
        user: User,
        *,
        on_progress: Optional[ProgressFn] = None,
        on_opening_token: Optional[TokenFn] = None,
        warm: bool = True,
    ) -> tuple[PortfolioChatSession, str, bool]:
        """
        Create a chat session, warm the model, and generate an opening assistant message.

        Returns (session, ollama_status_message, model_available).
        """
        if user.id is None:
            raise ValueError("User id required")

        def emit(phase: str, progress: int, message: str, **extra: object) -> None:
            if not on_progress:
                return
            on_progress({
                "type": "progress",
                "phase": phase,
                "progress": progress,
                "message": message,
                **extra,
            })

        emit("portfolio", 8, "Scanning holdings, gains, and cash flows…")
        context = await build_portfolio_chat_context(
            self.session,
            user.id,
            self.target_currency,
            username=user.username,
        )
        holdings_count = int(context.get("holdings_count") or 0)
        if holdings_count:
            top = (context.get("top_holdings") or [{}])[0]
            emit(
                "portfolio",
                18,
                f"Mapped {holdings_count} positions · largest: {top.get('name', '—')}",
                highlight=top.get("name"),
            )
        else:
            emit("portfolio", 18, "Portfolio is empty — ready to guide your first import")

        fingerprint = portfolio_context_fingerprint(context)
        chat_session = create_session(
            user_id=user.id,
            model=self.ollama_model,
            currency=self.target_currency,
            context_fingerprint=fingerprint,
        )

        system_prompt = build_system_prompt(context)
        append_message(chat_session, "system", system_prompt)

        emit("model", 28, f"Checking Ollama for {self.ollama_model}…", model=self.ollama_model)
        available, status_message = await get_ollama_status(self.ollama_model)
        if not available:
            fallback = (
                "I'm offline right now — start Ollama locally to chat about your portfolio. "
                f"{status_message or ''}".strip()
            )
            append_message(chat_session, "assistant", fallback)
            emit("complete", 100, status_message or "Model unavailable")
            return chat_session, status_message or "Ollama unavailable", False

        emit(
            "warming",
            42,
            f"Loading {self.ollama_model} into memory — first start can take up to a minute…",
            model=self.ollama_model,
        )
        if warm:
            try:
                await warm_model(model=self.ollama_model)
                emit("warming", 58, f"{self.ollama_model} is loaded and ready", model=self.ollama_model)
            except Exception as exc:
                logger.warning("Model warm-up failed for %s: %s", self.ollama_model, exc)
                emit(
                    "warming",
                    58,
                    "Warm-up skipped — load the model before chatting",
                    model=self.ollama_model,
                )
        else:
            emit("warming", 58, "Session ready — load the model when you want to chat", model=self.ollama_model)

        opening_prompt = build_opening_user_prompt(context)
        messages = self._ollama_messages(chat_session, extra_user=opening_prompt)
        emit("greeting", 68, "Drafting a personalized opening for your portfolio…")
        try:
            opening = await chat_stream_text(
                messages,
                model=self.ollama_model,
                on_token=on_opening_token,
            )
            opening = opening.strip() or "What would you like to explore in your portfolio today?"
        except Exception as exc:
            logger.exception("Opening chat message failed")
            opening = f"I couldn't reach the model just now ({exc}). Try sending a message in a moment."
            available = False

        append_message(chat_session, "assistant", opening)
        emit("complete", 100, "Chat is ready")
        return chat_session, status_message or "", available

    async def stream_reply(
        self,
        user: User,
        session_id: str,
        user_message: str,
        *,
        on_token: Optional[TokenFn] = None,
    ) -> str:
        """Append user message, refresh context if needed, stream assistant reply."""
        if user.id is None:
            raise ValueError("User id required")

        chat_session = get_session(session_id, user.id)
        if not chat_session:
            raise LookupError("Chat session not found")

        cleaned = user_message.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty")

        append_message(chat_session, "user", cleaned)

        context = await build_portfolio_chat_context(
            self.session,
            user.id,
            self.target_currency,
            username=user.username,
        )
        fingerprint = portfolio_context_fingerprint(context)
        if fingerprint != chat_session.context_fingerprint:
            chat_session.context_fingerprint = fingerprint
            conversation = [m for m in chat_session.messages if m.role in ("user", "assistant")]
            chat_session.messages = []
            append_message(chat_session, "system", build_system_prompt(context))
            append_message(
                chat_session,
                "system",
                "Note: portfolio data was refreshed — use the updated PORTFOLIO_CONTEXT above.",
            )
            chat_session.messages.extend(conversation)

        available, status_message = await get_ollama_status(self.ollama_model)
        if not available:
            reply = status_message or "Ollama is unavailable — run `ollama serve` and pull the model."
            append_message(chat_session, "assistant", reply)
            return reply

        try:
            loaded_models = await list_loaded_models()
            if not model_is_loaded(loaded_models, self.ollama_model):
                await warm_model(model=self.ollama_model)
        except Exception as exc:
            logger.warning("Could not warm chat model before reply: %s", exc)

        messages = self._ollama_messages(chat_session)
        reply = await chat_stream_text(
            messages,
            model=self.ollama_model,
            on_token=on_token,
        )
        reply = reply.strip() or "I didn't catch that — could you rephrase?"
        append_message(chat_session, "assistant", reply)
        return reply

    @staticmethod
    def _ollama_messages(
        chat_session: PortfolioChatSession,
        *,
        extra_user: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        rows: List[Dict[str, str]] = []
        for message in chat_session.messages:
            if message.role == "system":
                rows.append({"role": "system", "content": message.content})
        for message in chat_session.messages:
            if message.role in ("user", "assistant"):
                rows.append({"role": message.role, "content": message.content})
        if extra_user:
            rows.append({"role": "user", "content": extra_user})
        return rows

    @staticmethod
    def public_messages(session: PortfolioChatSession) -> List[ChatMessage]:
        return [m for m in session.messages if m.role in ("user", "assistant")]
