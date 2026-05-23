"""Schemas for stock split / corporate action endpoints."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class SplitTransactionPreview(BaseModel):
    transaction_id: int
    timestamp: datetime
    transaction_type: str
    quantity_before: float
    price_before: float
    quantity_after: float
    price_after: float


class StockSplitPreviewRequest(BaseModel):
    effective_at: datetime
    ratio_numerator: float = Field(gt=0, description="Split numerator, e.g. 4 for 4-for-1")
    ratio_denominator: float = Field(default=1.0, gt=0, description="Split denominator, e.g. 1")
    note: Optional[str] = None


class StockSplitPreviewResponse(BaseModel):
    asset_id: int
    ticker: str
    action_type: str
    effective_at: datetime
    ratio_label: str
    multiplier: float
    affected_count: int
    transactions: List[SplitTransactionPreview]


class CorporateActionResponse(BaseModel):
    id: int
    asset_id: int
    action_type: str
    effective_at: datetime
    ratio_numerator: float
    ratio_denominator: float
    ratio_label: str
    ticker: str
    source: str
    note: Optional[str] = None
    created_at: datetime
    undone_at: Optional[datetime] = None
    affected_transactions: int = 0


class AutoSplitApplyResponse(BaseModel):
    applied: int
    skipped: int
    actions: List[CorporateActionResponse]
