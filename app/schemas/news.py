from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.ai_insights import AiDailyBriefItem


class NewsCategory(BaseModel):
    id: str
    label: str
    color: str
    description: str


class NewsArticle(BaseModel):
    id: str
    title: str
    url: str
    source: Optional[str] = None
    summary: Optional[str] = None
    thumbnail_url: Optional[str] = None
    published_at: Optional[datetime] = None
    category_id: str


class NewsFeedResponse(BaseModel):
    category: NewsCategory
    articles: List[NewsArticle] = Field(default_factory=list)
    fetched_at: datetime
    cache_ttl_seconds: int
    personalized: bool = True
    holdings_queried: List[str] = Field(default_factory=list)


class NewsOverviewResponse(BaseModel):
    categories: List[NewsCategory]
    default_category_id: str


class NewsActionableInsightsResponse(BaseModel):
    """Portfolio-aware actionable items derived from news headlines."""

    category_id: str
    currency: str
    headline: str
    items: List[AiDailyBriefItem] = Field(default_factory=list)
    model: str
    source: str = Field(description="ai | fallback")
    generated_at: Optional[str] = None
