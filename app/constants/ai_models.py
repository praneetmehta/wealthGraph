"""Selectable Ollama models for daily brief generation."""

from __future__ import annotations

from typing import Dict, Literal, Optional, TypedDict

from app.db.config import settings

DailyBriefModelTier = Literal["fastest", "balanced", "smartest"]

TIER_LABELS: Dict[DailyBriefModelTier, str] = {
    "fastest": "Fastest",
    "balanced": "Balanced",
    "smartest": "Smartest",
}


class DailyBriefModelSpec(TypedDict):
    label: str
    tier: DailyBriefModelTier


DAILY_BRIEF_MODELS: Dict[str, DailyBriefModelSpec] = {
    "phi4-mini-reasoning:3.8b": {"label": "Phi-4 Mini Reasoning 3.8B", "tier": "fastest"},
    "gemma4:e4b": {"label": "Gemma 4 E4B", "tier": "balanced"},
    "qwen3.5:9b": {"label": "Qwen 3.5 9B", "tier": "smartest"},
}

MIN_DAILY_BRIEF_ITEMS = 3
MAX_DAILY_BRIEF_ATTEMPTS = 2


def resolve_ollama_model(requested: Optional[str]) -> str:
    """Return a validated model id, falling back to the configured default."""
    if requested and requested in DAILY_BRIEF_MODELS:
        return requested
    if settings.OLLAMA_MODEL in DAILY_BRIEF_MODELS:
        return settings.OLLAMA_MODEL
    return next(iter(DAILY_BRIEF_MODELS))
