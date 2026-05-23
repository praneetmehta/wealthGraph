from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator
from datetime import date, datetime


class AssetCreate(BaseModel):
    module_type: str
    currency: str = "USD"  # purchase currency from the form
    metadata: Dict[str, Any] = {}
    note: Optional[str] = None
    trade_date: Optional[date] = None


class AssetUpdate(BaseModel):
    """Partial asset update — display name and manual allocation category."""
    friendly_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    category: Optional[str] = None

    @model_validator(mode="after")
    def require_at_least_one_field(self):
        if self.friendly_name is None and self.category is None:
            raise ValueError("At least one of friendly_name or category must be provided")
        return self


class CashCurrentValueUpdate(BaseModel):
    """Set a cash account balance; deposit/withdraw is inferred from the delta."""
    balance: float = Field(ge=0)
    currency: str = "USD"
    note: Optional[str] = None
    trade_date: Optional[date] = None


class ManualCurrentValueUpdate(BaseModel):
    """Set the current value on a manual (Other) asset without changing cost basis."""
    value: float = Field(ge=0)
    currency: str = "USD"
    note: Optional[str] = None


class ResolveNameRequest(BaseModel):
    """Body for POST /assets/resolve-name — returns the auto-derived display name."""
    module_type: str
    metadata: Dict[str, Any] = {}


class ResolveNativeCurrencyRequest(BaseModel):
    module_type: str
    metadata: Dict[str, Any] = {}


class AssetValueResponse(BaseModel):
    asset_id: int
    module_type: str
    friendly_name: str
    currency: str  # native currency
    current_value: float  # in display currency when converted
    invested_amount: float
    gain: float
    gain_pct: float
    refresh_interval: int
    native_current_value: float
    native_invested_amount: float
    native_gain: float
    display_currency: str
    unit_price: float = 0.0


class AssetCreateResponse(BaseModel):
    """Wraps the created/updated Asset with an action tag for UI feedback."""
    asset: Dict[str, Any]
    action: str  # "asset_created" | "transaction_added"


class TransactionCreate(BaseModel):
    """Body for POST /assets/{asset_id}/transactions."""
    transaction_type: Literal["buy", "sell"] = "buy"
    quantity: float
    price_per_unit: float  # in purchase_currency
    currency: str = "USD"  # purchase currency from the form
    note: Optional[str] = None
    trade_date: Optional[date] = None


class TransactionUpdate(BaseModel):
    """Body for PATCH /assets/{asset_id}/transactions/{tx_id}."""
    transaction_type: Optional[Literal["buy", "sell"]] = None
    quantity: Optional[float] = None
    price_per_unit: Optional[float] = None
    currency: Optional[str] = None
    note: Optional[str] = None
    trade_date: Optional[date] = None


class SellRequest(BaseModel):
    """Deprecated alias — use TransactionCreate with transaction_type='sell'."""
    quantity: float
    price_per_unit: float
    currency: str = "USD"


class TransactionResponse(BaseModel):
    """Serialised view of a single Transaction row."""
    id: int
    asset_id: int
    transaction_type: str
    quantity: float
    price_per_unit: float
    currency: str
    purchase_currency: Optional[str] = None
    purchase_price: Optional[float] = None
    fx_rate: Optional[float] = None
    fx_date: Optional[date] = None
    timestamp: datetime
    realised_pnl: Optional[float] = None
    note: Optional[str] = None
    import_hash: Optional[str] = None


class CashCurrentValueResponse(BaseModel):
    asset: Dict[str, Any]
    transaction: TransactionResponse
    action: Literal["transaction_added"] = "transaction_added"


class CurrentValueUpdateResponse(BaseModel):
    asset: Dict[str, Any]
    transaction: Optional[TransactionResponse] = None
    action: Literal["transaction_added", "value_updated"] = "value_updated"


class BatchTransactionCreate(BaseModel):
    """Mass-create transactions in one request (skips duplicate import hashes)."""
    items: List[TransactionCreate] = Field(default_factory=list)
    asset_id: int


class BatchTransactionResultItem(BaseModel):
    index: int
    status: str  # created | duplicate_skipped | error
    transaction_id: Optional[int] = None
    error: Optional[str] = None
    import_hash: Optional[str] = None


class BatchTransactionResponse(BaseModel):
    created: int = 0
    duplicates_skipped: int = 0
    errors: List[str] = Field(default_factory=list)
    items: List[BatchTransactionResultItem] = Field(default_factory=list)
