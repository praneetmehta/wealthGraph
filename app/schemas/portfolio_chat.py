"""Schemas for portfolio AI chat."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ChatMessageResponse(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class PortfolioChatSessionResponse(BaseModel):
    session_id: str
    model: str
    currency: str
    model_available: bool
    status_message: Optional[str] = None
    messages: List[ChatMessageResponse] = Field(default_factory=list)
    portfolio_summary: dict = Field(default_factory=dict)


class PortfolioChatOpenRequest(BaseModel):
    display_currency: Optional[str] = Field(None, min_length=3, max_length=3)
    model: Optional[str] = None
    warm: bool = True


class PortfolioChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class PortfolioChatWarmRequest(BaseModel):
    model: Optional[str] = None


class ChatModelStatusResponse(BaseModel):
    model: str
    loaded: bool
    loaded_models: List[str] = Field(default_factory=list)
