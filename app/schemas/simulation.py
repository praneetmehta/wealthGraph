from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class SimulationBenchmarkInfo(BaseModel):
    id: str
    label: str
    symbol: str
    color: str


class SimulationEventPoint(BaseModel):
    timestamp: str
    event_type: Literal["buy", "sell", "mixed"]
    asset_id: int
    asset_name: str
    module_type: str
    notional: float
    buy_notional: float = 0.0
    sell_notional: float = 0.0
    trade_count: int = 1
    portfolio_value: float
    benchmark_value: float
    benchmark_buy_amount: Optional[float] = None


class SimulationSeriesPoint(BaseModel):
    timestamp: str
    portfolio_value: float
    benchmark_value: float


class SimulationSummary(BaseModel):
    portfolio_final: float
    benchmark_final: float
    portfolio_return_pct: float
    benchmark_return_pct: float
    alpha_pct: float
    total_buys: float
    event_count: int


class SimulationResponse(BaseModel):
    currency: str
    benchmark: SimulationBenchmarkInfo
    method: str = Field(
        description="buy_only_hold — benchmark accumulates on portfolio buys; sells are not mirrored",
    )
    scope: str = Field(description="market modules included in replay")
    events: List[SimulationEventPoint]
    series: List[SimulationSeriesPoint]
    summary: SimulationSummary
