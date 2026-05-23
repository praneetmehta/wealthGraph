from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class OllamaStatusResponse(BaseModel):
    available: bool
    model: str
    base_url: str
    message: Optional[str] = None


class OllamaModelOption(BaseModel):
    id: str
    label: str
    tier: str
    available: bool


class OllamaModelsResponse(BaseModel):
    default: str
    models: List[OllamaModelOption] = Field(default_factory=list)


class AiDiversificationInsight(BaseModel):
    score: int = Field(ge=0, le=100)
    label: str
    summary: str
    bullets: List[str] = Field(default_factory=list)
    model: str
    rule_based_score: int = Field(ge=0, le=100)
    source: str = Field(description="ai | fallback")


class AiDiversificationResponse(BaseModel):
    currency: str
    insight: AiDiversificationInsight


BriefItemKind = Literal["trade", "tip", "insight", "action"]
BriefItemPriority = Literal["high", "medium", "low"]


class AiDailyBriefItem(BaseModel):
    kind: BriefItemKind
    title: str
    detail: str
    priority: BriefItemPriority = "medium"


class AiDailyBriefResponse(BaseModel):
    currency: str
    headline: str
    items: List[AiDailyBriefItem] = Field(default_factory=list)
    model: str
    source: str = Field(description="ai | fallback")
    snapshot_id: Optional[int] = None
    generated_at: Optional[str] = None
