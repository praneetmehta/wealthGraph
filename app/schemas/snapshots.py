from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class SnapshotHistoryPoint(BaseModel):
    timestamp: datetime
    total_value: float


class SnapshotHistoryResponse(BaseModel):
    data: list[SnapshotHistoryPoint]
    count: int


class SnapshotBackfillRequest(BaseModel):
    """Rebuild historical snapshots from transaction history."""

    interval: Literal["monthly", "yearly"] = "monthly"
    span: int = Field(default=12, ge=1, le=120)


class SnapshotBackfillResponse(BaseModel):
    interval: Literal["monthly", "yearly"]
    span: int
    created: int


class SnapshotRebuildStatusResponse(BaseModel):
    """Progress for an in-flight or recently finished background snapshot rebuild."""

    status: Literal["idle", "running", "complete", "error"] = "idle"
    phase: str = ""
    progress: int = 0
    message: str = ""
    current: Optional[int] = None
    total: Optional[int] = None
    snapshots_created: int = 0
    error: Optional[str] = None
