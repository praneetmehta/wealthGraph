from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


IMPORT_FIELD_OPTIONS = [
    "skip",
    "module_type",
    "transaction_type",
    "ticker",
    "security_name",
    "coin_id",
    "quantity",
    "buy_price",
    "currency",
    "trade_date",
    "note",
]

ImportField = Literal[
    "skip",
    "module_type",
    "transaction_type",
    "ticker",
    "security_name",
    "coin_id",
    "quantity",
    "buy_price",
    "currency",
    "trade_date",
    "note",
]


class ColumnProfile(BaseModel):
    """Column name plus sample unique values for mapping inference."""

    column: str
    sample_values: List[str] = Field(default_factory=list)
    unique_count: int = 0
    non_empty_count: int = 0


class ColumnMappingSuggestion(BaseModel):
    column: str
    field: ImportField
    confidence: float = 0.0
    reason: str = ""


class CsvImportAnalyzeResponse(BaseModel):
    columns: List[str]
    column_profiles: List[ColumnProfile]
    suggested_mapping: List[ColumnMappingSuggestion]
    rows: List[Dict[str, str]]
    row_count: int
    warnings: List[str] = Field(default_factory=list)


class CsvImportMappingRequest(BaseModel):
    mapping: Dict[str, ImportField]
    rows: List[Dict[str, str]]
    default_module_type: Optional[str] = None
    default_currency: Optional[str] = None


class CsvImportPreviewRow(BaseModel):
    row_number: int
    module_type: str
    transaction_type: str
    identifier: str
    friendly_name: str
    quantity: float
    price_per_unit: float
    currency: str
    trade_date: Optional[date] = None
    trade_timestamp: Optional[datetime] = None
    note: Optional[str] = None
    action: str  # asset_created | transaction_added | duplicate_skipped | skipped | error
    existing_asset_id: Optional[int] = None
    error: Optional[str] = None
    warning: Optional[str] = None
    import_hash: Optional[str] = None


class ImportBatchItemResponse(BaseModel):
    row_number: Optional[int] = None
    action: str
    asset_id: Optional[int] = None
    transaction_id: Optional[int] = None
    asset_created: bool = False
    identifier: str = ""
    friendly_name: str = ""
    module_type: str = ""
    transaction_type: str = ""
    quantity: float = 0.0
    price_per_unit: float = 0.0
    currency: str = ""
    trade_date: Optional[date] = None


class CsvImportCommitResponse(BaseModel):
    created_assets: int
    added_transactions: int
    total_transactions: int = 0
    skipped: int
    duplicates_skipped: int = 0
    errors: List[str] = Field(default_factory=list)
    preview: List[CsvImportPreviewRow] = Field(default_factory=list)
    batch_id: Optional[int] = None
    undone: bool = False
    recomputed_assets: int = 0
    applied_items: List[ImportBatchItemResponse] = Field(default_factory=list)
    snapshot_rebuild_scheduled: bool = False
    snapshot_rebuild_recommended: bool = False
    snapshot_rebuild_auto: bool = False
    snapshot_impact: Literal["none", "minor", "substantial"] = "none"


class ImportBatchFinalizeRequest(BaseModel):
    rebuild_snapshots: bool = False


class ImportBatchFinalizeResponse(BaseModel):
    snapshot_rebuild_scheduled: bool = False
    already_finalized: bool = False
    snapshot_impact: Literal["none", "minor", "substantial"] = "none"


class CsvImportPreviewResponse(BaseModel):
    preview: List[CsvImportPreviewRow]
    summary: Dict[str, int]
    errors: List[str] = Field(default_factory=list)


class AiImportTransaction(BaseModel):
    """Internal structured transaction used by the import studio commit path."""

    module_type: str
    transaction_type: str = "buy"
    identifier: str
    quantity: float
    price_per_unit: float
    currency: str
    trade_date: Optional[date] = None
    trade_timestamp: Optional[datetime] = None
    note: Optional[str] = None
    source_row: Optional[int] = None
    friendly_name: Optional[str] = None


DetectionMethod = Literal["rule", "pattern", "heuristic", "unmapped"]
RowKind = Literal["trade", "fee", "cash", "dividend", "unknown"]


class StudioColumnMapping(BaseModel):
    column: str
    field: ImportField
    confidence: float = 0.0
    reason: str = ""
    detection_method: DetectionMethod = "unmapped"
    rule_based: bool = False


class StudioParsedFields(BaseModel):
    module_type: Optional[str] = None
    transaction_type: Optional[str] = None
    identifier: Optional[str] = None
    identifier_display: Optional[str] = None
    identifier_source: Optional[str] = None  # ticker | resolved_name | coin_id | manual
    identifier_confidence: float = 0.0
    quantity: Optional[float] = None
    price_per_unit: Optional[float] = None
    currency: Optional[str] = None
    trade_date: Optional[date] = None
    trade_timestamp: Optional[datetime] = None
    note: Optional[str] = None
    issues: List[str] = Field(default_factory=list)
    field_rules: Dict[str, str] = Field(default_factory=dict)


class ImportStudioRow(BaseModel):
    row_number: int
    original: Dict[str, str]
    parsed: StudioParsedFields
    row_kind: RowKind = "unknown"
    included: bool = True
    exclude_reason: Optional[str] = None
    similar_group_id: Optional[str] = None
    fingerprint: Optional[str] = None


class BulkActionSuggestion(BaseModel):
    id: str
    label: str
    description: str
    action_type: str  # exclude_rows | hide_column | exclude_similar
    affected_row_numbers: List[int] = Field(default_factory=list)
    affected_columns: List[str] = Field(default_factory=list)
    anchor_row_number: Optional[int] = None


class CsvImportStudioAnalyzeResponse(BaseModel):
    columns: List[str]
    column_profiles: List[ColumnProfile]
    suggested_mapping: List[StudioColumnMapping]
    rows: List[ImportStudioRow]
    row_count: int
    default_currency: Optional[str] = None
    default_module_type: Optional[str] = None
    bulk_suggestions: List[BulkActionSuggestion] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class StudioRowOverride(BaseModel):
    included: Optional[bool] = None
    identifier: Optional[str] = None
    quantity: Optional[float] = None
    price_per_unit: Optional[float] = None
    currency: Optional[str] = None
    trade_date: Optional[date] = None
    module_type: Optional[str] = None
    transaction_type: Optional[str] = None
    note: Optional[str] = None


class CsvImportStudioRequest(BaseModel):
    mapping: Dict[str, ImportField]
    rows: List[Dict[str, str]]
    excluded_row_numbers: List[int] = Field(default_factory=list)
    hidden_columns: List[str] = Field(default_factory=list)
    row_overrides: Dict[str, StudioRowOverride] = Field(default_factory=dict)
    default_module_type: Optional[str] = None
    default_currency: Optional[str] = None
    default_trade_date: Optional[date] = None


class CsvImportStudioPreviewResponse(BaseModel):
    studio_rows: List[ImportStudioRow]
    bulk_suggestions: List[BulkActionSuggestion] = Field(default_factory=list)
    import_preview: CsvImportPreviewResponse
    warnings: List[str] = Field(default_factory=list)
