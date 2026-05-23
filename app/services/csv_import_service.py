"""CSV portfolio import: column profiling, mapping inference, preview, and commit."""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple

ProgressFn = Callable[[dict], None]

from sqlmodel import Session, select

from app.models.models import Asset, CorporateAction, ImportBatchItem, Transaction
from app.schemas.csv_import import (
    ColumnMappingSuggestion,
    ColumnProfile,
    CsvImportAnalyzeResponse,
    CsvImportCommitResponse,
    CsvImportPreviewResponse,
    CsvImportPreviewRow,
    ImportField,
)
from app.services.import_batch_service import (
    batch_items_to_response,
    create_import_batch,
    record_batch_item,
)
from app.constants.asset_taxonomy import is_quantity_module
from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES
from app.services.position_math import apply_quantity_sell, normalize_sell_quantity, position_sell_tolerance
from app.services.registry import registry
from app.services.transaction_fx import build_transaction_row
from app.services.transaction_import_hash import (
    compute_transaction_import_hash,
    get_user_import_hashes,
)
from app.services.csv_import_field_mappers import (
    DATE_FORMATS,
    find_security_name_in_row,
    map_transaction_type,
)
from app.models.models import User

MAX_IMPORT_ROWS = 1000
SAMPLE_VALUES_LIMIT = 8

# Supported modules for CSV import (quantity-based holdings).
IMPORTABLE_MODULES = frozenset(
    {"stock", "etf", "crypto", "mutual_fund", "commodities"}
)

MUTUAL_FUND_NAME_RE = re.compile(
    r"\b(fund|scheme|idcw|nav|folio|elss|sip|ulip)\b",
    re.I,
)

COLUMN_NAME_HINTS: Dict[ImportField, Tuple[str, ...]] = {
    "ticker": (
        "ticker", "symbol", "sym", "stock symbol", "security symbol",
        "instrument", "isin", "cusip",
    ),
    "security_name": (
        "name", "company", "security name", "instrument name", "company name",
        "security description", "holding name", "asset name",
    ),
    "coin_id": ("coin", "coin id", "coin_id", "crypto", "cryptocurrency", "token"),
    "quantity": (
        "quantity", "qty", "shares", "units", "volume", "size",
        "number of shares", "holdings", "executed",
    ),
    "buy_price": (
        "price", "buy price", "cost", "cost basis", "unit price", "avg cost",
        "average cost", "purchase price", "price per share", "price per unit",
        "fill price", "execution price",
    ),
    "trade_date": (
        "date", "trade date", "transaction date", "purchase date", "investment date",
        "settlement date", "executed", "execution date", "filled", "time",
    ),
    "module_type": (
        "type", "asset type", "module", "category", "asset class", "class",
        "instrument type", "security type",
    ),
    "transaction_type": (
        "side", "action", "transaction type", "buy/sell", "direction", "order type",
        "txn type", "type of transaction", "event type", "event", "entry type",
        "ledger", "code", "subtype", "sub type",
        "transaction nature", "nature of transaction", "txn nature",
    ),
    "currency": ("currency", "ccy", "curr", "denomination"),
    "note": ("note", "notes", "memo", "description", "comment", "remarks", "reference", "order"),
}

MODULE_VALUE_ALIASES: Dict[str, str] = {
    "stock": "stock",
    "stocks": "stock",
    "equity": "stock",
    "equities": "stock",
    "share": "stock",
    "shares": "stock",
    "etf": "etf",
    "etfs": "etf",
    "exchange traded fund": "etf",
    "crypto": "crypto",
    "cryptocurrency": "crypto",
    "cryptocurrencies": "crypto",
    "coin": "crypto",
    "mutual fund": "mutual_fund",
    "mutual_fund": "mutual_fund",
    "mutualfund": "mutual_fund",
    "fund": "mutual_fund",
    "commodity": "commodities",
    "commodities": "commodities",
    "gold": "commodities",
    "silver": "commodities",
}

from app.services.yfinance_client import TICKER_RE
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
NUMERIC_RE = re.compile(r"^-?\d+(\.\d+)?$")


def parse_csv_content(content: bytes) -> Tuple[List[str], List[Dict[str, str]]]:
    """Parse CSV bytes into column headers and row dicts."""
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row")
    columns = [c.strip() for c in reader.fieldnames if c and c.strip()]
    rows: List[Dict[str, str]] = []
    for raw in reader:
        row = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
        if any(row.values()):
            rows.append(row)
        if len(rows) >= MAX_IMPORT_ROWS:
            break
    return columns, rows


def profile_columns(columns: List[str], rows: List[Dict[str, str]]) -> List[ColumnProfile]:
    """Build per-column profiles with sample unique values."""
    profiles: List[ColumnProfile] = []
    for col in columns:
        seen: List[str] = []
        seen_set: set[str] = set()
        non_empty = 0
        for row in rows:
            val = (row.get(col) or "").strip()
            if not val:
                continue
            non_empty += 1
            key = val.lower()
            if key not in seen_set and len(seen) < SAMPLE_VALUES_LIMIT:
                seen.append(val)
                seen_set.add(key)
        profiles.append(
            ColumnProfile(
                column=col,
                sample_values=seen,
                unique_count=len({(row.get(col) or "").strip().lower() for row in rows if (row.get(col) or "").strip()}),
                non_empty_count=non_empty,
            )
        )
    return profiles


def _normalize_header(name: str) -> str:
    return re.sub(r"[\s_\-]+", " ", name.strip().lower())


def _score_column_name(col: str, field: ImportField) -> float:
    normalized = _normalize_header(col)
    hints = COLUMN_NAME_HINTS.get(field, ())
    for hint in hints:
        if normalized == hint:
            return 0.95
        if hint in normalized or normalized in hint:
            return 0.85
    return 0.0


def _parse_ratio(values: List[str], predicate) -> float:
    if not values:
        return 0.0
    hits = sum(1 for v in values if predicate(v))
    return hits / len(values)


def _looks_like_date(value: str) -> bool:
    value = value.strip()
    if not value:
        return False
    for fmt in DATE_FORMATS:
        try:
            datetime.strptime(value[:19], fmt)
            return True
        except ValueError:
            continue
    return False


def _looks_like_ticker(value: str) -> bool:
    v = value.strip().upper()
    return bool(v) and bool(TICKER_RE.match(v)) and not v.isdigit()


def _looks_like_currency(value: str) -> bool:
    from app.services.currency_codes import is_valid_currency_code

    return is_valid_currency_code(value.strip().upper())


def _looks_like_numeric(value: str) -> bool:
    cleaned = value.strip().replace(",", "").replace("$", "").replace("€", "").replace("£", "")
    return bool(NUMERIC_RE.match(cleaned))


def _score_values(field: ImportField, values: List[str]) -> float:
    from app.services.csv_import_field_mappers import score_value_for_field

    if not values:
        return 0.0
    if field in (
        "transaction_type", "ticker", "security_name", "coin_id",
        "quantity", "buy_price", "currency", "trade_date", "module_type", "note",
    ):
        hits = sum(1 for v in values if score_value_for_field(field, v) >= 0.85)
        return hits / len(values)
    return 0.0


def infer_column_mapping(profiles: List[ColumnProfile]) -> List[ColumnMappingSuggestion]:
    """Infer CSV column → import field mapping from headers and sample values."""
    suggestions: List[ColumnMappingSuggestion] = []
    assigned_fields: set[ImportField] = set()

    candidates: List[Tuple[float, ColumnProfile, ImportField, str]] = []
    for profile in profiles:
        for field in COLUMN_NAME_HINTS:
            name_score = _score_column_name(profile.column, field)
            value_score = _score_values(field, profile.sample_values)
            combined = max(name_score, value_score * 0.9)
            if name_score > 0 and value_score > 0:
                combined = min(0.99, (name_score * 0.6) + (value_score * 0.4))
            if combined >= 0.55:
                reason_parts = []
                if name_score > 0:
                    reason_parts.append("header match")
                if value_score > 0.5:
                    reason_parts.append("value pattern")
                candidates.append(
                    (combined, profile, field, " + ".join(reason_parts) or "pattern")
                )

    candidates.sort(key=lambda c: c[0], reverse=True)
    used_columns: set[str] = set()

    for score, profile, field, reason in candidates:
        if profile.column in used_columns or field in assigned_fields:
            continue
        used_columns.add(profile.column)
        assigned_fields.add(field)
        suggestions.append(
            ColumnMappingSuggestion(
                column=profile.column,
                field=field,
                confidence=round(score, 2),
                reason=reason,
            )
        )

    for profile in profiles:
        if profile.column not in used_columns:
            suggestions.append(
                ColumnMappingSuggestion(
                    column=profile.column,
                    field="skip",
                    confidence=0.0,
                    reason="unmapped",
                )
            )

    return suggestions


def analyze_csv(content: bytes) -> CsvImportAnalyzeResponse:
    """Parse CSV and return column profiles with suggested field mapping."""
    columns, rows = parse_csv_content(content)
    if not rows:
        raise ValueError("CSV contains no data rows")
    profiles = profile_columns(columns, rows)
    suggestions = infer_column_mapping(profiles)
    warnings: List[str] = []
    mapped_fields = {s.field for s in suggestions if s.field != "skip"}
    if "trade_date" not in mapped_fields:
        warnings.append(
            "No investment/trade date column detected. Rows without a date will use today's date."
        )
    if "ticker" not in mapped_fields and "coin_id" not in mapped_fields:
        warnings.append("No ticker or coin identifier column detected.")
    if "quantity" not in mapped_fields:
        warnings.append("No quantity column detected.")
    if "buy_price" not in mapped_fields:
        warnings.append("No price/cost column detected.")

    return CsvImportAnalyzeResponse(
        columns=columns,
        column_profiles=profiles,
        suggested_mapping=suggestions,
        rows=rows,
        row_count=len(rows),
        warnings=warnings,
    )



def _cell(row: Dict[str, str], mapping: Dict[str, ImportField], field: ImportField) -> str:
    for col, mapped in mapping.items():
        if mapped == field:
            return (row.get(col) or "").strip()
    return ""


def _parse_number(raw: str) -> Optional[float]:
    """Delegate to the single authoritative implementation in csv_import_field_mappers."""
    from app.services.csv_import_field_mappers import _parse_number as _fm_parse_number

    return _fm_parse_number(raw)


def _parse_date(raw: str) -> Optional[date]:
    """Parse a date cell using the canonical DATE_FORMATS list from field_mappers."""
    if not raw:
        return None
    value = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value[:26], fmt).date()
        except ValueError:
            continue
    return None


def _parse_trade_timing(
    raw: str,
    *,
    row: Optional[Dict[str, str]] = None,
    mapping: Optional[Dict[str, ImportField]] = None,
) -> tuple[Optional[date], Optional[datetime]]:
    """Extract calendar date and optional execution timestamp from a CSV cell."""
    from app.services.csv_import_field_mappers import (
        map_trade_date,
        map_trade_timestamp,
        resolve_trade_timestamp,
    )

    trade_timestamp = map_trade_timestamp(raw or "")
    trade_date = map_trade_date(raw or "") or _parse_date(raw or "")
    if trade_date is None and trade_timestamp is not None:
        trade_date = trade_timestamp.date()
    if trade_timestamp is None and row is not None and mapping is not None:
        trade_timestamp = resolve_trade_timestamp(
            row,
            mapping,
            trade_date,
            trade_date_raw=raw or "",
        )
    return trade_date, trade_timestamp


def _normalize_module_type(raw: str) -> Optional[str]:
    if not raw:
        return None
    key = _normalize_header(raw).replace(" ", "_")
    if key in IMPORTABLE_MODULES:
        return key
    return MODULE_VALUE_ALIASES.get(_normalize_header(raw))


def _normalize_transaction_type(raw: str) -> Optional[str]:
    return map_transaction_type(raw)


def _guess_module_from_security_name(name: str) -> Optional[str]:
    """Heuristic asset class from a security or fund name."""
    if MUTUAL_FUND_NAME_RE.search(name or ""):
        return "mutual_fund"
    return None


def _infer_module_from_row(
    row: Dict[str, str],
    mapping: Dict[str, ImportField],
    default_module_type: Optional[str],
) -> Optional[str]:
    explicit = _normalize_module_type(_cell(row, mapping, "module_type"))
    if explicit and explicit in IMPORTABLE_MODULES:
        return explicit
    coin = _cell(row, mapping, "coin_id").strip()
    if coin:
        return "crypto"
    for candidate in (
        _cell(row, mapping, "security_name"),
        find_security_name_in_row(row, mapping),
    ):
        if candidate:
            guessed = _guess_module_from_security_name(candidate)
            if guessed:
                return guessed
    if default_module_type and default_module_type in IMPORTABLE_MODULES:
        return default_module_type
    return None


def _build_metadata(
    module_type: str,
    identifier: str,
    *,
    scheme_name: Optional[str] = None,
    currency: Optional[str] = None,
) -> Dict[str, Any]:
    meta: Dict[str, Any] = {}
    ident = str(identifier or "").strip()
    if module_type == "crypto":
        meta["coin_id"] = ident.lower()
    elif module_type == "mutual_fund":
        if ident.isdigit():
            meta["scheme_code"] = ident
        elif ident:
            meta["ticker"] = ident.upper()
        if scheme_name and scheme_name.strip():
            meta["scheme_name"] = scheme_name.strip()
    else:
        meta["ticker"] = ident.upper()
    if module_type in YFINANCE_MODULE_TYPES and currency:
        from app.services.yfinance_client import qualify_yfinance_metadata

        meta = qualify_yfinance_metadata(meta, currency)
    return meta


def _qualify_import_identifier(module_type: str, identifier: str, currency: str) -> str:
    """Normalize import identifiers so Yahoo tickers are stored with exchange suffix."""
    ident = str(identifier or "").strip()
    if not ident:
        return ident
    if module_type == "crypto":
        return ident.lower()
    if module_type in YFINANCE_MODULE_TYPES:
        from app.services.yfinance_client import qualify_yfinance_symbol

        return qualify_yfinance_symbol(ident, currency=currency) or ident.upper()
    if module_type == "mutual_fund" and ident.isdigit():
        return ident
    return ident.upper()


async def _resolve_import_friendly_name(
    module,
    module_type: str,
    metadata: dict,
    identifier: str,
    *,
    resolved_name: Optional[str] = None,
) -> str:
    ticker = str(metadata.get("ticker") or identifier or "").strip()

    if resolved_name and resolved_name.strip():
        cleaned = resolved_name.strip()
        # Preview already resolved a human name (company / scheme) — do not re-query.
        if module_type == "mutual_fund" or cleaned.upper() != ticker.upper():
            return cleaned

    if module_type in YFINANCE_MODULE_TYPES:
        from app.services.csv_import_field_mappers import is_likely_ticker_symbol

        if not is_likely_ticker_symbol(ticker):
            return identifier or ticker

    try:
        name = await module.get_display_name(metadata)
        cleaned = (name or identifier).strip()
        if cleaned:
            return cleaned
    except Exception:
        pass
    return identifier


def _import_native_currency(module_type: str, purchase_currency: str) -> Optional[str]:
    """Use CSV currency for market imports instead of hitting Yahoo Finance."""
    from app.services.currency_codes import is_valid_currency_code

    if not is_quantity_module(module_type) or module_type not in YFINANCE_MODULE_TYPES:
        return None
    code = (purchase_currency or "").strip().upper()
    if is_valid_currency_code(code):
        return code
    return None


def _resolve_identifier(module_type: str, row: Dict[str, str], mapping: Dict[str, ImportField]) -> str:
    if module_type == "crypto":
        return _cell(row, mapping, "coin_id").lower() or _cell(row, mapping, "ticker").lower()
    return _cell(row, mapping, "ticker").upper() or _cell(row, mapping, "coin_id").upper()


def _hash_for_preview_row(row: CsvImportPreviewRow) -> str:
    trade_date = row.trade_date or date.today()
    return compute_transaction_import_hash(
        module_type=row.module_type,
        identifier=row.identifier,
        transaction_type=row.transaction_type,
        quantity=row.quantity,
        price_per_unit=row.price_per_unit,
        currency=row.currency,
        trade_date=trade_date,
        trade_timestamp=row.trade_timestamp,
        note=row.note,
    )


def _summarize_preview(preview: List[CsvImportPreviewRow]) -> Dict[str, int]:
    summary = {
        "asset_created": 0,
        "transaction_added": 0,
        "duplicate_skipped": 0,
        "skipped": 0,
        "error": 0,
    }
    for row in preview:
        key = row.action if row.action in summary else "error"
        summary[key] += 1
    return summary


def _apply_dedup_to_preview(
    preview: List[CsvImportPreviewRow],
    existing_hashes: set[str],
) -> None:
    """Mark preview rows that match a transaction already stored in the portfolio.

    Identical rows within the same import are kept — brokers often split one order
    into multiple fills that share the same order id, price, and quantity.
    """
    for row in preview:
        if row.action not in ("asset_created", "transaction_added") or row.error:
            continue
        import_hash = _hash_for_preview_row(row)
        row.import_hash = import_hash
        if import_hash in existing_hashes:
            row.action = "duplicate_skipped"
            row.warning = (row.warning or "Already in portfolio from a prior import").strip()


def _row_trade_datetime(row: CsvImportPreviewRow) -> datetime:
    """Return a timezone-aware timestamp for chronological import ordering."""
    if row.trade_timestamp:
        ts = row.trade_timestamp
        if ts.tzinfo is None:
            return ts.replace(tzinfo=timezone.utc)
        return ts.astimezone(timezone.utc)
    trade_date = row.trade_date or date.today()
    return datetime.combine(trade_date, datetime.min.time(), tzinfo=timezone.utc)


def _infer_csv_row_order(rows: List[CsvImportPreviewRow]) -> Literal["oldest_first", "newest_first"]:
    """Detect whether row_number increases toward older or newer trades in the file."""
    if len(rows) < 2:
        return "oldest_first"
    ordered = sorted(rows, key=lambda r: r.row_number)
    first_dt = _row_trade_datetime(ordered[0])
    last_dt = _row_trade_datetime(ordered[-1])
    if first_dt != last_dt:
        return "newest_first" if first_dt > last_dt else "oldest_first"
    return "newest_first"


def _chronological_sort_key(
    row: CsvImportPreviewRow,
    *,
    file_order: Literal["oldest_first", "newest_first"],
) -> tuple[datetime, int]:
    """Sort key for processing trades oldest → newest.

    When the CSV only has dates (no execution time), same-day rows need a
    tie-breaker. Most broker exports list newest trades first, so higher
    row_number means older when ``file_order`` is ``newest_first``.
    """
    dt = _row_trade_datetime(row)
    row_tie = -row.row_number if file_order == "newest_first" else row.row_number
    return dt, row_tie


def _sort_preview_rows_chronologically(rows: List[CsvImportPreviewRow]) -> List[CsvImportPreviewRow]:
    """Return rows sorted for chronological simulation and commit."""
    if not rows:
        return []
    file_order = _infer_csv_row_order(rows)
    return sorted(
        rows,
        key=lambda row: _chronological_sort_key(row, file_order=file_order),
    )


def _position_key(
    module_type: str,
    identifier: str,
    *,
    currency: str,
    scheme_name: Optional[str] = None,
) -> Optional[Tuple[str, str]]:
    """Canonical holdings key — same normalization for DB assets and import rows."""
    if module_type not in IMPORTABLE_MODULES or not is_quantity_module(module_type):
        return None
    module = registry.get_module(module_type)
    metadata = _build_metadata(
        module_type,
        identifier,
        scheme_name=scheme_name,
        currency=currency,
    )
    identifier_key = module.get_identifier_key(metadata)
    if identifier_key is None:
        return None
    return module_type, str(identifier_key)


def _position_key_from_asset(asset: Asset) -> Optional[Tuple[str, str]]:
    """Holdings key for an existing portfolio asset."""
    ticker = str((asset.asset_metadata or {}).get("ticker") or asset.identifier_key or "")
    return _position_key(asset.module_type, ticker, currency=asset.currency)


def _preview_position_key(row: CsvImportPreviewRow) -> Optional[Tuple[str, str]]:
    """Stable key for simulating holdings across import preview rows."""
    return _position_key(
        row.module_type,
        row.identifier,
        currency=row.currency,
        scheme_name=row.friendly_name,
    )


def _resolve_asset_id_for_import_row(
    session: Session,
    user_id: int,
    row: CsvImportPreviewRow,
) -> Optional[int]:
    """Resolve the portfolio asset id for a preview row, if one already exists."""
    if row.existing_asset_id:
        return row.existing_asset_id
    key = _preview_position_key(row)
    if key is None:
        return None
    module_type, identifier_key = key
    existing = session.exec(
        select(Asset).where(
            Asset.user_id == user_id,
            Asset.module_type == module_type,
            Asset.identifier_key == identifier_key,
        )
    ).first()
    return existing.id if existing else None


def _applied_split_external_ids(session: Session, user_id: int) -> set[str]:
    rows = session.exec(
        select(CorporateAction.external_id).where(
            CorporateAction.user_id == user_id,
            CorporateAction.undone_at.is_(None),
            CorporateAction.external_id.is_not(None),
        )
    ).all()
    return {external_id for external_id in rows if external_id}


def _portfolio_transaction_times(
    session: Session,
    user_id: int,
) -> Dict[Tuple[str, str], List[datetime]]:
    """Map position key to timestamps of existing portfolio transactions."""
    from app.services.corporate_action_service import _normalize_effective_at

    assets = session.exec(select(Asset).where(Asset.user_id == user_id)).all()
    if not assets:
        return {}
    asset_by_id = {asset.id: asset for asset in assets}
    tx_times: Dict[Tuple[str, str], List[datetime]] = defaultdict(list)
    rows = session.exec(
        select(Transaction).where(Transaction.asset_id.in_([asset.id for asset in assets]))
    ).all()
    for tx in rows:
        asset = asset_by_id.get(tx.asset_id)
        if asset is None:
            continue
        key = _position_key_from_asset(asset)
        if key is None:
            continue
        tx_times[key].append(_normalize_effective_at(tx.timestamp))
    return tx_times


def _has_transactions_before(
    transaction_timestamps: List[datetime],
    effective_at: datetime,
) -> bool:
    """True when at least one transaction predates the split (matches commit logic)."""
    from app.services.corporate_action_service import _normalize_effective_at

    split_at = _normalize_effective_at(effective_at)
    return any(_normalize_effective_at(ts) < split_at for ts in transaction_timestamps)


async def _apply_virtual_yahoo_splits(
    *,
    ticker: str,
    quantity: float,
    as_of: datetime,
    applied_external_ids: set[str],
    splits_cache: Dict[str, List[Tuple[datetime, float]]],
    currency: Optional[str] = None,
    transaction_timestamps: Optional[List[datetime]] = None,
) -> Tuple[float, List[str]]:
    """Adjust simulated quantity for Yahoo splits not yet recorded in the DB."""
    from app.services.corporate_action_service import _external_split_id, _normalize_effective_at
    from app.services.yfinance_client import YFinanceClient, preferred_yahoo_ticker

    yahoo_ticker = preferred_yahoo_ticker(ticker, currency=currency) or ticker
    if yahoo_ticker not in splits_cache:
        splits_cache[yahoo_ticker] = await YFinanceClient.get_stock_splits(
            yahoo_ticker,
            currency=currency,
        )

    as_of = _normalize_effective_at(as_of)
    tx_times = transaction_timestamps or []
    warnings: List[str] = []
    for effective_at, multiplier in splits_cache[yahoo_ticker]:
        if multiplier <= 0:
            continue
        effective_at = _normalize_effective_at(effective_at)
        if effective_at > as_of:
            continue
        if not _has_transactions_before(tx_times, effective_at):
            continue
        external_id = _external_split_id(yahoo_ticker, effective_at)
        if external_id in applied_external_ids:
            continue
        previous = quantity
        quantity = round(quantity * multiplier, 8)
        applied_external_ids.add(external_id)
        if quantity == previous:
            continue
        label = (
            f"{int(multiplier)}-for-1"
            if multiplier == int(multiplier)
            else f"{multiplier}-for-1"
        )
        warnings.append(f"Auto stock split ({label}) applied for {yahoo_ticker}")
    return quantity, warnings


async def _validate_import_preview_with_splits(
    session: Session,
    user_id: int,
    preview: List[CsvImportPreviewRow],
) -> List[str]:
    """Chronologically simulate import with auto splits so sells validate correctly."""
    importable = [
        row for row in preview
        if row.action in ("asset_created", "transaction_added") and not row.error
    ]
    if not importable:
        return []

    positions: Dict[Tuple[str, str], float] = {}
    for asset in session.exec(select(Asset).where(Asset.user_id == user_id)).all():
        key = _position_key_from_asset(asset)
        if key is None:
            continue
        meta = asset.asset_metadata or {}
        positions[key] = float(meta.get("quantity") or 0.0)

    applied_external_ids = _applied_split_external_ids(session, user_id)
    splits_cache: Dict[str, List[Tuple[datetime, float]]] = {}
    split_warnings: List[str] = []
    validation_errors: List[str] = []
    rows_by_key: Dict[Tuple[str, str], List[CsvImportPreviewRow]] = defaultdict(list)
    tx_times_by_key: Dict[Tuple[str, str], List[datetime]] = _portfolio_transaction_times(
        session,
        user_id,
    )

    for row in _sort_preview_rows_chronologically(importable):
        key = _preview_position_key(row)
        if key is None:
            continue
        rows_by_key[key].append(row)

        module_type, identifier_key = key
        if module_type in YFINANCE_MODULE_TYPES:
            quantity, warnings = await _apply_virtual_yahoo_splits(
                ticker=identifier_key,
                quantity=positions.get(key, 0.0),
                as_of=_row_trade_datetime(row),
                applied_external_ids=applied_external_ids,
                splits_cache=splits_cache,
                currency=row.currency,
                transaction_timestamps=tx_times_by_key.get(key, []),
            )
            positions[key] = quantity
            if warnings:
                split_warnings.extend(warnings)
                row.warning = "; ".join(
                    filter(None, [row.warning, warnings[-1]])
                )

        qty = float(row.quantity)
        if row.transaction_type == "sell":
            # Intraday trades may sell before a later buy in the same import batch.
            positions[key] = round(positions.get(key, 0.0) - qty, 8)
        else:
            positions[key] = round(positions.get(key, 0.0) + qty, 8)
        tx_times_by_key.setdefault(key, []).append(_row_trade_datetime(row))

    for key, final_qty in positions.items():
        if final_qty >= -position_sell_tolerance(max(0.0, abs(final_qty))):
            continue
        short_by = round(-final_qty, 8)
        message = f"Net oversell for {key[1]}: short by {short_by} after all rows"
        for row in rows_by_key.get(key, []):
            if row.transaction_type != "sell" or row.action == "error":
                continue
            row.action = "error"
            row.error = "; ".join(filter(None, [row.error, message]))
            validation_errors.append(f"Row {row.row_number}: {message}")

    return validation_errors


def _append_preview_message(
    row: CsvImportPreviewRow,
    message: str,
    *,
    as_error: bool = False,
) -> None:
    if as_error:
        row.error = "; ".join(filter(None, [row.error, message]))
        row.action = "error"
    else:
        row.warning = "; ".join(filter(None, [row.warning, message]))


async def _annotate_import_preview_yahoo_issues(
    preview: List[CsvImportPreviewRow],
) -> List[str]:
    """Validate Yahoo symbols on import preview rows and surface issues on each row."""
    from app.services.yfinance_client import YFinanceClient, _resolve_yahoo_ticker

    errors: List[str] = []
    rows_by_symbol: Dict[str, List[CsvImportPreviewRow]] = {}
    quote_pairs: List[Tuple[str, Optional[str]]] = []

    for row in preview:
        if row.module_type not in YFINANCE_MODULE_TYPES:
            continue
        if row.action not in ("asset_created", "transaction_added") or row.error:
            continue

        raw = row.identifier.strip()
        symbol = _resolve_yahoo_ticker(raw, currency=row.currency)
        if not symbol:
            msg = f"Invalid ticker symbol: {raw}"
            _append_preview_message(row, msg, as_error=True)
            errors.append(f"Row {row.row_number}: {msg}")
            continue

        if symbol != raw.upper():
            row.identifier = symbol
            _append_preview_message(row, f"Ticker will be saved as {symbol}")

        quote_pairs.append((symbol, row.currency))
        rows_by_symbol.setdefault(symbol, []).append(row)

    if not quote_pairs:
        return errors

    unique_pairs = list(dict.fromkeys(quote_pairs))
    await YFinanceClient.prefetch_last_prices([], quotes=unique_pairs)

    for symbol, rows in rows_by_symbol.items():
        price = await YFinanceClient.get_last_price(symbol)
        if price > 0:
            continue
        msg = f"No Yahoo Finance price for {symbol} — verify ticker or exclude row"
        for row in rows:
            if row.action == "error":
                continue
            _append_preview_message(row, msg)

    return errors


async def _make_preview_row(
    session: Session,
    user_id: int,
    *,
    row_number: int,
    module_type: str,
    identifier: str,
    qty: float,
    price: float,
    currency: str,
    tx_type: str,
    trade_date: Optional[date],
    trade_timestamp: Optional[datetime],
    note: Optional[str],
    resolved_name: Optional[str] = None,
) -> Tuple[CsvImportPreviewRow, str]:
    """Core shared logic: build one preview row and return (row, action).

    Both ``build_preview_rows`` (raw CSV path) and ``preview_structured_transactions``
    (structured-transaction path) delegate here so the asset-lookup, friendly-name
    resolution, and dedup accounting are implemented exactly once.
    """
    from app.services.currency_codes import is_valid_currency_code

    if not is_valid_currency_code(currency):
        raise ValueError(f"Invalid currency: {currency!r}")

    warning = None
    if trade_date is None:
        trade_date = date.today()
        warning = "No trade date — using today"

    module = registry.get_module(module_type)
    metadata = dict(_build_metadata(module_type, identifier, currency=currency))
    metadata["quantity"] = qty
    metadata["buy_price"] = price

    friendly_name = await _resolve_import_friendly_name(
        module,
        module_type,
        metadata,
        identifier,
        resolved_name=resolved_name,
    )
    identifier_key = module.get_identifier_key(metadata)

    action = "asset_created"
    existing_asset_id = None
    if identifier_key is not None:
        stmt = select(Asset).where(
            Asset.user_id == user_id,
            Asset.module_type == module_type,
            Asset.identifier_key == identifier_key,
        )
        existing = session.exec(stmt).first()
        if existing:
            action = "transaction_added"
            existing_asset_id = existing.id

    row = CsvImportPreviewRow(
        row_number=row_number,
        module_type=module_type,
        transaction_type=tx_type,
        identifier=identifier,
        friendly_name=friendly_name,
        quantity=qty,
        price_per_unit=price,
        currency=currency,
        trade_date=trade_date,
        trade_timestamp=trade_timestamp,
        note=note,
        action=action,
        existing_asset_id=existing_asset_id,
        warning=warning,
    )
    return row, action


def _finalize_preview(
    preview: List[CsvImportPreviewRow],
    errors: List[str],
    summary: Dict[str, int],
    session: Session,
    user_id: int,
) -> Tuple[List[CsvImportPreviewRow], List[str], Dict[str, int]]:
    """Apply dedup + split validation after the per-row loop — shared by both preview paths."""
    existing_hashes = get_user_import_hashes(session, user_id)
    _apply_dedup_to_preview(preview, existing_hashes)
    return preview, errors, summary


async def build_preview_rows(
    session: Session,
    user_id: int,
    rows: List[Dict[str, str]],
    mapping: Dict[str, ImportField],
    default_module_type: Optional[str] = None,
    default_currency: Optional[str] = None,
) -> CsvImportPreviewResponse:
    """Transform mapped CSV rows into import preview entries."""
    from app.services.currency_codes import is_valid_currency_code

    preview: List[CsvImportPreviewRow] = []
    errors: List[str] = []
    summary: Dict[str, int] = {"asset_created": 0, "transaction_added": 0, "skipped": 0, "error": 0}

    for idx, row in enumerate(rows, start=1):
        try:
            module_type = _infer_module_from_row(row, mapping, default_module_type)
            if not module_type or module_type not in IMPORTABLE_MODULES:
                raise ValueError("Missing asset type — set a default before importing")

            identifier = _resolve_identifier(module_type, row, mapping)
            if not identifier:
                raise ValueError("Missing ticker or coin identifier")

            qty = _parse_number(_cell(row, mapping, "quantity"))
            price = _parse_number(_cell(row, mapping, "buy_price"))
            if qty is None or qty <= 0:
                raise ValueError("Invalid quantity")
            if price is None or price <= 0:
                raise ValueError("Invalid price")

            tx_type = _normalize_transaction_type(_cell(row, mapping, "transaction_type")) or "buy"

            currency_cell = _cell(row, mapping, "currency").strip().upper()
            if is_valid_currency_code(currency_cell):
                currency = currency_cell
            elif default_currency and is_valid_currency_code(default_currency.strip().upper()):
                currency = default_currency.strip().upper()
            else:
                raise ValueError("Missing currency")

            identifier = _qualify_import_identifier(module_type, identifier, currency)

            trade_date_raw = _cell(row, mapping, "trade_date")
            trade_date, trade_timestamp = _parse_trade_timing(
                trade_date_raw,
                row=row,
                mapping=mapping,
            )
            note = _cell(row, mapping, "note") or None

            preview_row, action = await _make_preview_row(
                session,
                user_id,
                row_number=idx,
                module_type=module_type,
                identifier=identifier,
                qty=qty,
                price=price,
                currency=currency,
                tx_type=tx_type,
                trade_date=trade_date,
                trade_timestamp=trade_timestamp,
                note=note,
            )
            preview.append(preview_row)
            summary[action] += 1
        except Exception as exc:
            preview.append(
                CsvImportPreviewRow(
                    row_number=idx,
                    module_type=default_module_type or "",
                    transaction_type="buy",
                    identifier="",
                    friendly_name="",
                    quantity=0.0,
                    price_per_unit=0.0,
                    currency=default_currency or "",
                    action="error",
                    error=str(exc),
                )
            )
            summary["error"] += 1
            errors.append(f"Row {idx}: {exc}")

    preview, errors, summary = _finalize_preview(preview, errors, summary, session, user_id)
    split_errors = await _validate_import_preview_with_splits(session, user_id, preview)
    errors.extend(split_errors)
    yahoo_errors = await _annotate_import_preview_yahoo_issues(preview)
    errors.extend(yahoo_errors)
    summary = _summarize_preview(preview)
    return CsvImportPreviewResponse(preview=preview, summary=summary, errors=errors)


def _apply_import_sell_metadata(
    module_type: str,
    metadata: dict,
    qty: float,
    price: float,
) -> Tuple[dict, Optional[float]]:
    """Apply a sell during CSV import, allowing intraday sell-before-buy."""
    if is_quantity_module(module_type):
        return apply_quantity_sell(metadata, qty, price, allow_short=True)
    from app.api.asset_router import _apply_position_change

    return _apply_position_change(module_type, metadata, "sell", qty, price)


async def _persist_row(
    session: Session,
    user_id: int,
    preview_row: CsvImportPreviewRow,
    *,
    import_hash: Optional[str] = None,
) -> Tuple[str, int, int]:
    """Create or update one asset from a validated preview row. Returns action, asset_id, tx_id."""
    from app.api.asset_router import (
        _apply_buy,
        _apply_native_price_to_metadata,
        _apply_position_change,
        _resolve_native_currency,
        _validate_asset_submission,
    )

    module = registry.get_module(preview_row.module_type)
    purchase_currency = preview_row.currency.strip().upper()
    metadata = _build_metadata(
        preview_row.module_type,
        preview_row.identifier,
        scheme_name=preview_row.friendly_name,
        currency=purchase_currency,
    )
    if preview_row.transaction_type == "buy":
        metadata["quantity"] = preview_row.quantity
        metadata["buy_price"] = preview_row.price_per_unit
    else:
        metadata["quantity"] = 0.0
        metadata["buy_price"] = 0.0

    _validate_asset_submission(module, metadata, preview_row.currency)
    identifier_key = module.get_identifier_key(metadata)

    if preview_row.transaction_type == "sell" and preview_row.existing_asset_id:
        asset = session.get(Asset, preview_row.existing_asset_id)
        if not asset:
            raise ValueError("Asset not found for sell")
        tx = await build_transaction_row(
            asset_id=asset.id,
            transaction_type="sell",
            quantity=preview_row.quantity,
            purchase_price=preview_row.price_per_unit,
            purchase_currency=purchase_currency,
            native_currency=asset.currency,
            note=preview_row.note,
            trade_date=preview_row.trade_date,
            transaction_timestamp=preview_row.trade_timestamp,
        )
        updated_meta, realised = _apply_import_sell_metadata(
            preview_row.module_type,
            asset.asset_metadata or {},
            preview_row.quantity,
            tx.price_per_unit,
        )
        tx.realised_pnl = realised
        if import_hash:
            tx.import_hash = import_hash
        asset.asset_metadata = updated_meta
        session.add(tx)
        session.add(asset)
        session.flush()
        return "transaction_added", asset.id, tx.id

    if identifier_key is not None:
        stmt = select(Asset).where(
            Asset.user_id == user_id,
            Asset.module_type == preview_row.module_type,
            Asset.identifier_key == identifier_key,
        )
        existing = session.exec(stmt).first()
        if existing:
            if preview_row.transaction_type == "buy":
                tx = await build_transaction_row(
                    asset_id=existing.id,
                    transaction_type=preview_row.transaction_type,
                    quantity=preview_row.quantity,
                    purchase_price=preview_row.price_per_unit,
                    purchase_currency=purchase_currency,
                    native_currency=existing.currency,
                    note=preview_row.note,
                    trade_date=preview_row.trade_date,
                    transaction_timestamp=preview_row.trade_timestamp,
                )
                existing.asset_metadata = _apply_buy(
                    existing.asset_metadata or {},
                    preview_row.quantity,
                    tx.price_per_unit,
                )
            else:
                tx = await build_transaction_row(
                    asset_id=existing.id,
                    transaction_type=preview_row.transaction_type,
                    quantity=preview_row.quantity,
                    purchase_price=preview_row.price_per_unit,
                    purchase_currency=purchase_currency,
                    native_currency=existing.currency,
                    note=preview_row.note,
                    trade_date=preview_row.trade_date,
                    transaction_timestamp=preview_row.trade_timestamp,
                )
                updated_meta, realised = _apply_import_sell_metadata(
                    preview_row.module_type,
                    existing.asset_metadata or {},
                    preview_row.quantity,
                    tx.price_per_unit,
                )
                tx.realised_pnl = realised
                existing.asset_metadata = updated_meta
            if import_hash:
                tx.import_hash = import_hash
            session.add(tx)
            session.add(existing)
            session.flush()
            return "transaction_added", existing.id, tx.id

    native_currency = _import_native_currency(preview_row.module_type, purchase_currency)
    if native_currency is None:
        native_currency = await _resolve_native_currency(
            module, preview_row.module_type, metadata, purchase_currency
        )
    tx_row = await build_transaction_row(
        asset_id=0,
        transaction_type=preview_row.transaction_type,
        quantity=preview_row.quantity,
        purchase_price=preview_row.price_per_unit,
        purchase_currency=purchase_currency,
        native_currency=native_currency,
        note=preview_row.note,
        trade_date=preview_row.trade_date,
        transaction_timestamp=preview_row.trade_timestamp,
    )
    if preview_row.transaction_type == "buy":
        metadata = _apply_native_price_to_metadata(
            preview_row.module_type, metadata, tx_row.price_per_unit
        )
    else:
        metadata, realised = _apply_import_sell_metadata(
            preview_row.module_type,
            metadata,
            preview_row.quantity,
            tx_row.price_per_unit,
        )
        tx_row.realised_pnl = realised
    display_name = preview_row.friendly_name or await _resolve_import_friendly_name(
        module,
        preview_row.module_type,
        metadata,
        preview_row.identifier,
    )
    new_asset = Asset(
        user_id=user_id,
        module_type=preview_row.module_type,
        friendly_name=display_name or preview_row.module_type.title(),
        currency=native_currency,
        identifier_key=identifier_key,
        asset_metadata=metadata,
    )
    session.add(new_asset)
    session.flush()
    tx_row.asset_id = new_asset.id
    if import_hash:
        tx_row.import_hash = import_hash
    session.add(tx_row)
    session.flush()
    return "asset_created", new_asset.id, tx_row.id


async def preview_structured_transactions(
    session: Session,
    user_id: int,
    transactions: List[Any],
) -> CsvImportPreviewResponse:
    """Build import preview rows from structured transaction payloads (studio commit path)."""
    from app.services.currency_codes import is_valid_currency_code

    preview: List[CsvImportPreviewRow] = []
    errors: List[str] = []
    summary: Dict[str, int] = {"asset_created": 0, "transaction_added": 0, "skipped": 0, "error": 0}

    for idx, tx in enumerate(transactions, start=1):
        row_number = getattr(tx, "source_row", None) or idx
        try:
            module_type = _normalize_module_type(tx.module_type) or tx.module_type
            if module_type not in IMPORTABLE_MODULES:
                raise ValueError(f"Unsupported module type: {module_type}")

            identifier = tx.identifier.strip()
            if not identifier:
                raise ValueError("Missing ticker or coin identifier")

            qty = float(tx.quantity)
            price = float(tx.price_per_unit)
            if qty <= 0:
                raise ValueError("Invalid quantity")
            if price <= 0:
                raise ValueError("Invalid price")

            tx_type = _normalize_transaction_type(tx.transaction_type) or "buy"
            currency = (tx.currency or "").strip().upper()
            if not is_valid_currency_code(currency):
                raise ValueError(f"Invalid or missing currency: {tx.currency!r}")

            identifier = _qualify_import_identifier(module_type, identifier, currency)

            trade_date = tx.trade_date
            trade_timestamp = tx.trade_timestamp
            if trade_date is None and trade_timestamp is not None:
                trade_date = trade_timestamp.date()

            preview_row, action = await _make_preview_row(
                session,
                user_id,
                row_number=row_number,
                module_type=module_type,
                identifier=identifier,
                qty=qty,
                price=price,
                currency=currency,
                tx_type=tx_type,
                trade_date=trade_date,
                trade_timestamp=trade_timestamp,
                note=tx.note,
                resolved_name=getattr(tx, "friendly_name", None),
            )
            preview.append(preview_row)
            summary[action] += 1
        except Exception as exc:
            preview.append(
                CsvImportPreviewRow(
                    row_number=row_number,
                    module_type=getattr(tx, "module_type", "stock"),
                    transaction_type="buy",
                    identifier=getattr(tx, "identifier", ""),
                    friendly_name="",
                    quantity=0.0,
                    price_per_unit=0.0,
                    currency=getattr(tx, "currency", "USD"),
                    action="error",
                    error=str(exc),
                )
            )
            summary["error"] += 1
            errors.append(f"Row {row_number}: {exc}")

    preview, errors, summary = _finalize_preview(preview, errors, summary, session, user_id)
    split_errors = await _validate_import_preview_with_splits(session, user_id, preview)
    errors.extend(split_errors)
    yahoo_errors = await _annotate_import_preview_yahoo_issues(preview)
    errors.extend(yahoo_errors)
    summary = _summarize_preview(preview)
    return CsvImportPreviewResponse(preview=preview, summary=summary, errors=errors)


def _emit_import_progress(
    on_progress: Optional[ProgressFn],
    *,
    phase: str,
    progress: int,
    message: str,
    **extra: Any,
) -> None:
    if not on_progress:
        return
    on_progress({
        "type": "progress",
        "phase": phase,
        "progress": progress,
        "message": message,
        **extra,
    })


async def commit_preview_rows(
    session: Session,
    user: User,
    preview_response: CsvImportPreviewResponse,
    *,
    source: str = "csv",
    on_progress: Optional[ProgressFn] = None,
    progress_base: int = 0,
    progress_span: int = 100,
) -> CsvImportCommitResponse:
    """Persist validated preview rows in one batch transaction with deduplication."""

    def pct(local: int) -> int:
        return min(100, progress_base + int(progress_span * local / 100))
    existing_hashes = get_user_import_hashes(session, user.id)

    valid_rows = [
        r for r in preview_response.preview
        if r.action in ("asset_created", "transaction_added") and not r.error
    ]
    valid_rows = _sort_preview_rows_chronologically(valid_rows)

    batch = create_import_batch(session, user_id=user.id, source=source)
    total = len(valid_rows)

    from app.services.corporate_action_service import (
        apply_yahoo_splits_for_asset_up_to,
        auto_apply_splits_for_user,
    )

    _emit_import_progress(
        on_progress,
        phase="importing",
        progress=pct(1),
        message="Applying stock splits on existing holdings…",
        total=total,
        current=0,
    )
    await auto_apply_splits_for_user(session, user.id, source="auto")

    _emit_import_progress(
        on_progress,
        phase="importing",
        progress=pct(2),
        message=f"Importing {total} transaction(s)…" if total else "Nothing to import",
        total=total,
        current=0,
    )

    created = 0
    added = 0
    skipped = 0
    duplicates_skipped = 0
    errors: List[str] = list(preview_response.errors)
    result_preview: List[CsvImportPreviewRow] = []

    for row in preview_response.preview:
        if row.action == "duplicate_skipped":
            duplicates_skipped += 1
            result_preview.append(row)
            continue
        if row.action == "error" or row.error:
            skipped += 1
            result_preview.append(row)
            continue
        if row.action not in ("asset_created", "transaction_added"):
            skipped += 1
            result_preview.append(row)

    for idx, row in enumerate(valid_rows, start=1):
        import_hash = row.import_hash or _hash_for_preview_row(row)
        label = row.friendly_name or row.identifier or f"Row {row.row_number}"
        local_progress = 2 + int(78 * idx / max(total, 1))
        if import_hash in existing_hashes:
            duplicates_skipped += 1
            result_preview.append(
                row.model_copy(
                    update={
                        "action": "duplicate_skipped",
                        "import_hash": import_hash,
                        "warning": "Already in portfolio from a prior import",
                    }
                )
            )
            _emit_import_progress(
                on_progress,
                phase="importing",
                progress=pct(local_progress),
                message=f"Skipped duplicate — {label}",
                current=idx,
                total=total,
                lookup_label=label,
                resolved_ticker=row.identifier or None,
            )
            continue
        _emit_import_progress(
            on_progress,
            phase="importing",
            progress=pct(max(2, local_progress - 2)),
            message=f"Importing {label}…",
            current=idx,
            total=total,
            lookup_label=label,
            resolved_ticker=row.identifier or None,
        )
        try:
            asset_id = _resolve_asset_id_for_import_row(session, user.id, row)
            if asset_id is not None:
                await apply_yahoo_splits_for_asset_up_to(
                    session,
                    user.id,
                    asset_id,
                    _row_trade_datetime(row),
                    source="auto",
                )
            action, asset_id, tx_id = await _persist_row(
                session, user.id, row, import_hash=import_hash
            )
            asset_created = action == "asset_created"
            if asset_created:
                created += 1
            else:
                added += 1
            committed = row.model_copy(update={"import_hash": import_hash})
            result_preview.append(committed)
            record_batch_item(
                session,
                batch_id=batch.id,
                row=committed,
                action=action,
                asset_id=asset_id,
                transaction_id=tx_id,
                asset_created=asset_created,
            )
            _emit_import_progress(
                on_progress,
                phase="importing",
                progress=pct(local_progress),
                message=f"Imported {label}",
                current=idx,
                total=total,
                lookup_label=label,
                resolved_ticker=row.identifier or None,
            )
        except Exception as exc:
            skipped += 1
            errors.append(f"Row {row.row_number}: {exc}")
            result_preview.append(
                row.model_copy(update={"action": "error", "error": str(exc)})
            )
            _emit_import_progress(
                on_progress,
                phase="importing",
                progress=pct(local_progress),
                message=f"Failed — {label}",
                current=idx,
                total=total,
                lookup_label=label,
                resolved_ticker=row.identifier or None,
            )

    _emit_import_progress(
        on_progress,
        phase="postprocess",
        progress=pct(82),
        message="Applying corporate actions…",
    )

    batch.summary_json = {
        "created_assets": created,
        "added_transactions": added,
        "duplicates_skipped": duplicates_skipped,
        "skipped": skipped,
        "errors": len(errors),
    }
    session.add(batch)
    session.flush()

    items = session.exec(
        select(ImportBatchItem).where(ImportBatchItem.batch_id == batch.id)
    ).all()

    auto_result = await auto_apply_splits_for_user(session, user.id, source="auto")

    from app.services.snapshot_import_impact import assess_import_snapshot_impact

    impact = assess_import_snapshot_impact(list(items))
    batch.summary_json = {
        **(batch.summary_json or {}),
        "auto_splits_applied": auto_result.applied,
        **impact,
    }
    session.add(batch)
    session.commit()

    total_imported = created + added

    _emit_import_progress(
        on_progress,
        phase="finalizing",
        progress=100,
        message=(
            f"Imported {total_imported} transaction(s)"
            + (
                " — sync portfolio history when ready"
                if impact.get("snapshot_rebuild_recommended")
                else ""
            )
        ),
    )

    return CsvImportCommitResponse(
        created_assets=created,
        added_transactions=added,
        total_transactions=total_imported,
        skipped=skipped,
        duplicates_skipped=duplicates_skipped,
        errors=errors,
        preview=result_preview,
        batch_id=batch.id,
        applied_items=batch_items_to_response(list(items)),
        snapshot_rebuild_scheduled=bool(impact.get("snapshot_rebuild_recommended")),
        snapshot_rebuild_recommended=bool(impact.get("snapshot_rebuild_recommended")),
        snapshot_rebuild_auto=bool(impact.get("snapshot_rebuild_auto")),
        snapshot_impact=impact.get("snapshot_impact") or "none",
    )


async def commit_import(
    session: Session,
    user: User,
    rows: List[Dict[str, str]],
    mapping: Dict[str, ImportField],
    default_module_type: Optional[str] = None,
    default_currency: Optional[str] = None,
) -> CsvImportCommitResponse:
    """Import validated CSV rows into the user's portfolio."""
    preview_response = await build_preview_rows(
        session,
        user.id,
        rows,
        mapping,
        default_module_type=default_module_type,
        default_currency=default_currency,
    )
    return await commit_preview_rows(session, user, preview_response)
