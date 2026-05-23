from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


class AssetPnLItem(BaseModel):
    """Per-asset profit and loss breakdown."""

    asset_id: int
    module_type: str
    allocation_category: str
    friendly_name: str
    currency: str
    current_value: float
    invested_amount: float
    unrealised_gain: float
    realised_gain: float
    total_gain: float


class PnLResponse(BaseModel):
    """Aggregated P&L across all active positions."""

    currency: str
    assets: List[AssetPnLItem]
    total_current_value: float
    total_invested: float
    total_unrealised_gain: float
    total_realised_gain: float
    total_gain: float
    gross_assets: float
    total_liabilities: float
    investment_cost_basis: float
    investment_unrealised_gain: float
    investment_realised_gain: float
    investment_gain: float
    investment_return_pct: float


class AllocationSnapshot(BaseModel):
    """Category mix at a single snapshot point in time."""

    timestamp: datetime
    total_value: float
    gross_assets: float
    total_liabilities: float
    liability_ratio_pct: float
    categories: Dict[str, float]
    values: Dict[str, float]


class AllocationHistoryResponse(BaseModel):
    """Historical allocation series derived from snapshot details."""

    currency: str
    data: List[AllocationSnapshot]
    count: int


class CashFlowMonth(BaseModel):
    """Monthly capital flow bucket."""

    month: str
    invested: float
    realised: float
    realised_pnl: float
    net_flow: float
    net_worth: Optional[float] = None
    net_worth_change: Optional[float] = None
    market_change: Optional[float] = None


class CashFlowResponse(BaseModel):
    """Monthly capital flows plus portfolio growth context."""

    currency: str
    months: List[CashFlowMonth]
    months_window: int
    total_invested: float
    total_realised: float
    total_realised_pnl: float
    total_market_change: float
    current_net_worth: float
    current_total_liabilities: float
    current_investment_cost_basis: float
    current_investment_gain: float
    current_investment_unrealised_gain: float
    current_investment_realised_gain: float
    # Legacy totals (all asset classes); prefer current_investment_* for Wealth parity
    current_unrealised_gain: float
    current_realised_gain: float


class AnalyticsSummary(BaseModel):
    """Portfolio-level metrics for risk and performance widgets."""

    currency: str
    net_worth: float
    total_invested: float
    total_unrealised_gain: float
    total_realised_gain: float
    gross_assets: float
    total_liabilities: float
    investment_cost_basis: float
    investment_unrealised_gain: float
    investment_realised_gain: float
    investment_gain: float
    investment_return_pct: float
    period_return_pct: Optional[float] = None
    max_drawdown_pct: Optional[float] = None
    volatility_pct: Optional[float] = None
    diversification_score: int
    snapshot_count: int
