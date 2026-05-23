from sqlmodel import SQLModel, Field, Column, JSON
from sqlalchemy import UniqueConstraint
from datetime import date, datetime
from typing import Optional, Dict, Any, List

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    password_hash: str

class Asset(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("user_id", "module_type", "identifier_key", name="uq_asset_position"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    module_type: str
    friendly_name: str
    currency: str = Field(default="USD")
    identifier_key: Optional[str] = Field(default=None, index=True)
    # Use Column(JSON) to fix the SQLAlchemy type error for dict
    asset_metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))

class Snapshot(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    total_value: float
    currency: str = Field(default="USD")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class SnapshotDetail(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    snapshot_id: int = Field(foreign_key="snapshot.id")
    asset_id: int = Field(foreign_key="asset.id")
    recorded_value: float
    currency: str = Field(default="USD")


class Transaction(SQLModel, table=True):
    """Records every buy/sell event against an Asset position."""
    id: Optional[int] = Field(default=None, primary_key=True)
    asset_id: int = Field(foreign_key="asset.id", index=True)
    transaction_type: str                  # "buy" | "sell"
    quantity: float
    price_per_unit: float                  # always in native (asset) currency
    currency: str = Field(default="USD")   # native currency code
    purchase_currency: Optional[str] = Field(default=None)
    purchase_price: Optional[float] = Field(default=None)
    fx_rate: Optional[float] = Field(default=None)
    fx_date: Optional[date] = Field(default=None)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    realised_pnl: Optional[float] = Field(default=None)  # populated on sell only
    note: Optional[str] = Field(default=None)             # user-provided label for this transaction
    import_hash: Optional[str] = Field(default=None, index=True)


class ImportBatch(SQLModel, table=True):
    """Tracks one CSV (or batch) import for undo and audit."""
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    source: str = Field(default="csv")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    undone_at: Optional[datetime] = Field(default=None)
    summary_json: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))


class ImportBatchItem(SQLModel, table=True):
    """One row applied (or skipped) in an import batch."""
    id: Optional[int] = Field(default=None, primary_key=True)
    batch_id: int = Field(foreign_key="importbatch.id", index=True)
    row_number: Optional[int] = Field(default=None)
    action: str
    asset_id: Optional[int] = Field(default=None, foreign_key="asset.id")
    transaction_id: Optional[int] = Field(default=None, foreign_key="transaction.id")
    asset_created: bool = Field(default=False)
    preview_json: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))


class CorporateAction(SQLModel, table=True):
    """Stock split / reverse split applied to an asset position."""
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    asset_id: int = Field(foreign_key="asset.id", index=True)
    action_type: str  # stock_split | reverse_split
    effective_at: datetime
    ratio_numerator: float
    ratio_denominator: float = Field(default=1.0)
    ticker: str = Field(default="")
    source: str = Field(default="manual")  # manual | yfinance | auto
    external_id: Optional[str] = Field(default=None, index=True)
    note: Optional[str] = Field(default=None)
    undo_json: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    undone_at: Optional[datetime] = Field(default=None)


class UserProfile(SQLModel, table=True):
    """Stores the onboarding preference/behavioral vector for a user (1:1 with User)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True, index=True)
    onboarding_complete: bool = Field(default=False)
    display_currency: str = Field(default="EUR")
    display_currencies: List[str] = Field(
        default_factory=lambda: ["EUR", "INR", "USD"],
        sa_column=Column(JSON),
    )
    preference_vector: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    completed_at: Optional[datetime] = Field(default=None)

