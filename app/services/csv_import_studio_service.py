"""Smart rule-based CSV import studio with row enrichment and bulk suggestions."""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

ProgressFn = Callable[[dict], None]

from sqlmodel import Session

from app.models.models import User
from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES
from app.services.currency_codes import is_valid_currency_code
from app.schemas.csv_import import (
    BulkActionSuggestion,
    CsvImportCommitResponse,
    CsvImportPreviewResponse,
    CsvImportStudioAnalyzeResponse,
    CsvImportStudioPreviewResponse,
    CsvImportStudioRequest,
    DetectionMethod,
    ImportField,
    ImportStudioRow,
    RowKind,
    StudioColumnMapping,
    StudioParsedFields,
    StudioRowOverride,
)
from app.services.csv_import_service import (
    IMPORTABLE_MODULES,
    COLUMN_NAME_HINTS,
    _cell,
    _emit_import_progress,
    _guess_module_from_security_name,
    _infer_module_from_row,
    _normalize_header,
    _normalize_module_type,
    _normalize_transaction_type,
    _parse_date,
    _parse_number,
    commit_preview_rows,
    infer_column_mapping,
    parse_csv_content,
    preview_structured_transactions,
    profile_columns,
)
from app.services.csv_import_field_mappers import (
    extract_field_from_row,
    find_isin_in_row,
    find_security_name_in_row,
    is_broker_event_category_column,
    is_likely_isin,
    is_likely_ticker_symbol,
    is_likely_transaction_code,
    resolve_trade_timestamp,
    row_ledger_kind,
    score_value_for_field,
)
from app.services.security_resolution import (
    needs_resolution,
    prefetch_studio_securities,
    resolve_from_cache,
    resolve_identifier_for_module,
    resolve_local,
)
from app.schemas.csv_import import AiImportTransaction

FEE_PATTERN = re.compile(
    r"\b(fee|fees|commission|charge|service\s*charge|platform\s*fee|stamp\s*duty|"
    r"admin\s*fee|custody|fx\s*fee|transaction\s*fee|regulatory)\b",
    re.I,
)
CASH_PATTERN = re.compile(
    r"\b(cash\s*(deposit|withdrawal|transfer)|deposit|withdrawal|bank\s*transfer|"
    r"wire\s*transfer|ach|top[\s-]?up|cash\s*movement)\b",
    re.I,
)
DIVIDEND_PATTERN = re.compile(r"\b(dividend|distribution|coupon\s*payment)\b", re.I)
TRADE_PATTERN = re.compile(r"\b(buy|sell|purchase|sold|trade|bought|long|short)\b", re.I)

SECURITY_NAME_HINTS = (
    "name", "company", "security name", "instrument name", "company name",
    "security description", "holding name", "asset name", "description",
)


def infer_studio_column_mapping(profiles) -> List[StudioColumnMapping]:
    """Extend heuristic mapping with rule vs pattern detection metadata."""
    base = infer_column_mapping(profiles)
    suggestions: List[StudioColumnMapping] = []

    for item in base:
        col = item.column
        field = item.field
        normalized = _normalize_header(col)
        method: DetectionMethod = "unmapped"
        rule_based = False
        reason = item.reason

        if field == "skip":
            method = "unmapped"
        else:
            hints = COLUMN_NAME_HINTS.get(field, ())
            if field == "security_name":
                hints = SECURITY_NAME_HINTS
            for hint in hints:
                if normalized == hint:
                    method = "rule"
                    rule_based = True
                    reason = f"header matches '{hint}'"
                    break
                if hint in normalized or normalized in hint:
                    method = "rule"
                    rule_based = True
                    reason = f"header contains '{hint}'"
                    break

            if method == "unmapped" and item.confidence >= 0.55:
                profile = next((p for p in profiles if p.column == col), None)
                if profile and item.reason and "value pattern" in item.reason:
                    method = "pattern"
                    reason = item.reason
                else:
                    method = "heuristic"
                    reason = item.reason or "combined header/value score"

        suggestions.append(
            StudioColumnMapping(
                column=col,
                field=field,
                confidence=item.confidence,
                reason=reason,
                detection_method=method,
                rule_based=rule_based,
            )
        )

    # Demote ticker mapping when values are ledger codes or ISINs
    assigned_fields = {s.field for s in suggestions if s.field != "skip"}
    for sm in suggestions:
        profile = next((p for p in profiles if p.column == sm.column), None)
        if not profile or not profile.sample_values:
            continue
        values = profile.sample_values
        txn_hits = sum(1 for v in values if is_likely_transaction_code(v))
        isin_hits = sum(1 for v in values if is_likely_isin(v))

        if sm.field == "ticker" and txn_hits >= max(1, len(values) // 2):
            sm.field = "transaction_type" if "transaction_type" not in assigned_fields else "skip"
            sm.detection_method = "pattern"
            sm.reason = "values look like buy/sell or ledger codes, not tickers"
            sm.confidence = max(sm.confidence, 0.85)
            assigned_fields.add(sm.field)

        if sm.field == "ticker" and isin_hits >= max(1, len(values) // 2):
            sm.field = "skip"
            sm.detection_method = "pattern"
            sm.reason = "values look like ISINs — resolved from row scan"
            assigned_fields.discard("ticker")

    # Broker "Transaction Category" columns hold values like trades/cash — not names
    for sm in suggestions:
        profile = next((p for p in profiles if p.column == sm.column), None)
        if not profile:
            continue
        if is_broker_event_category_column(sm.column, profile.sample_values):
            if sm.field != "skip":
                assigned_fields.discard(sm.field)
            sm.field = "skip"
            sm.detection_method = "pattern"
            sm.reason = "broker event category (trades/cash/etc.), not a security field"
            sm.confidence = 0.95

    # Prefer explicit buy/sell column headers over generic "type" → asset class
    for sm in suggestions:
        normalized = _normalize_header(sm.column)
        if normalized in {"transaction type", "txn type", "order type", "side", "action"}:
            prev = next((s for s in suggestions if s.field == "transaction_type" and s.column != sm.column), None)
            if prev and prev.field == "transaction_type":
                prev.field = "skip"
                prev.reason = "unmapped"
                prev.confidence = 0.0
                prev.detection_method = "unmapped"
            sm.field = "transaction_type"
            sm.detection_method = "rule"
            sm.reason = "header is buy/sell column"
            sm.confidence = max(sm.confidence, 0.95)
            assigned_fields.add("transaction_type")

    # Promote security_name when ticker column has long text values
    for sm in suggestions:
        if sm.field != "ticker":
            continue
        profile = next((p for p in profiles if p.column == sm.column), None)
        if not profile:
            continue
        long_names = sum(1 for v in profile.sample_values if " " in v and len(v) > 6)
        if long_names >= max(1, len(profile.sample_values) // 2):
            sm.field = "security_name"
            sm.detection_method = "pattern"
            sm.reason = "values look like company names, not tickers"
            sm.confidence = max(sm.confidence, 0.8)

    assigned = {s.field for s in suggestions if s.field != "skip"}
    if "security_name" not in assigned and "ticker" not in assigned:
        company_hints = ("company", "security name", "instrument name", "holding name", "asset name")
        for sm in suggestions:
            if sm.field != "skip":
                continue
            normalized = _normalize_header(sm.column)
            if any(h in normalized for h in company_hints):
                sm.field = "security_name"
                sm.detection_method = "rule"
                sm.reason = f"header matches company/name column"
                sm.confidence = 0.9
                assigned.add("security_name")
                break
        if "security_name" not in assigned:
            for profile in profiles:
                long_names = sum(1 for v in profile.sample_values if " " in v and len(v) > 6)
                if long_names >= 2:
                    for sm in suggestions:
                        if sm.column == profile.column and sm.field == "skip":
                            sm.field = "security_name"
                            sm.detection_method = "pattern"
                            sm.reason = "column values resemble company names"
                            sm.confidence = 0.75
                            break

    return suggestions


def _mapping_dict(suggestions: List[StudioColumnMapping]) -> Dict[str, ImportField]:
    return {s.column: s.field for s in suggestions}


def _detect_row_kind(row: Dict[str, str], mapping: Dict[str, ImportField]) -> RowKind:
    """Rule-based row classification for fees, cash, trades."""
    ledger = row_ledger_kind(row)
    if ledger == "cash":
        return "cash"
    if ledger == "fee":
        return "fee"
    if ledger == "dividend":
        return "dividend"

    columns = list(row.keys())
    text_parts: List[str] = []
    tx_val, _ = extract_field_from_row(row, mapping, columns, "transaction_type")
    tx_type_raw = (str(tx_val) if tx_val else _cell(row, mapping, "transaction_type")).lower()
    note = _cell(row, mapping, "note").lower()
    module_raw = _cell(row, mapping, "module_type").lower()

    for col, field in mapping.items():
        if field in ("note", "transaction_type", "module_type", "security_name", "skip"):
            val = (row.get(col) or "").strip()
            if val:
                text_parts.append(val.lower())

    blob = " ".join([tx_type_raw, note, module_raw] + text_parts)

    qty_val, _ = extract_field_from_row(row, mapping, columns, "quantity")
    price_val, _ = extract_field_from_row(row, mapping, columns, "buy_price")
    has_qty = qty_val is not None or _parse_number(_cell(row, mapping, "quantity")) is not None
    has_price = price_val is not None or _parse_number(_cell(row, mapping, "buy_price")) is not None
    has_id = bool(
        _cell(row, mapping, "ticker")
        or _cell(row, mapping, "security_name")
        or _cell(row, mapping, "coin_id")
        or find_isin_in_row(row, mapping)
        or find_security_name_in_row(row, mapping)
    )

    if ledger == "trade":
        return "trade"
    if FEE_PATTERN.search(blob):
        return "fee"
    if CASH_PATTERN.search(blob) or "cash credit" in blob or "cash debit" in blob:
        return "cash"
    if DIVIDEND_PATTERN.search(blob) and not (has_qty and has_price and has_id):
        return "dividend"
    if TRADE_PATTERN.search(blob) or (has_qty and has_price and has_id):
        return "trade"
    if has_qty and has_price:
        return "trade"
    return "unknown"


def _row_fingerprint(row: Dict[str, str], mapping: Dict[str, ImportField]) -> str:
    """Stable fingerprint for similarity grouping."""
    parts: List[str] = []
    for col in sorted(row.keys()):
        field = mapping.get(col, "skip")
        val = (row.get(col) or "").strip().lower()
        if not val:
            continue
        if field in ("note", "transaction_type", "module_type", "skip"):
            parts.append(f"{col}:{val[:60]}")
        elif field == "skip" and len(val) < 80:
            parts.append(f"{col}:{val[:60]}")
    raw = "|".join(parts) or str(sorted(row.items()))
    return hashlib.md5(raw.encode()).hexdigest()[:12]


def _infer_default_currency(rows: List[Dict[str, str]], mapping: Dict[str, ImportField]) -> Optional[str]:
    """Infer portfolio default currency only from the mapped currency column."""
    if not any(field == "currency" for field in mapping.values()):
        return None
    counts: Counter[str] = Counter()
    for row in rows:
        raw = _cell(row, mapping, "currency").upper()
        if is_valid_currency_code(raw):
            counts[raw] += 1
    if counts:
        return counts.most_common(1)[0][0]
    return None


def _parse_currency(raw: str, default: Optional[str] = None) -> Optional[str]:
    text = (raw or "").strip().upper()
    if is_valid_currency_code(text):
        return text
    if text.startswith("$"):
        return "USD"
    if text.startswith("€"):
        return "EUR"
    if text.startswith("£"):
        return "GBP"
    default_code = (default or "").strip().upper()
    if is_valid_currency_code(default_code):
        return default_code
    return None


def _effective_default_currency(default_currency: Optional[str]) -> Optional[str]:
    code = (default_currency or "").strip().upper()
    if is_valid_currency_code(code):
        return code
    return None


def _effective_default_module_type(default_module_type: Optional[str]) -> Optional[str]:
    code = (default_module_type or "").strip().lower()
    if code in IMPORTABLE_MODULES:
        return code
    return None


def _effective_default_trade_date(default_trade_date: Optional[date]) -> Optional[date]:
    if isinstance(default_trade_date, date):
        return default_trade_date
    return None


def _infer_default_module_type(rows: List[Dict[str, str]], mapping: Dict[str, ImportField]) -> Optional[str]:
    """Infer a portfolio-wide asset class when the CSV has no explicit type column."""
    counts: Counter[str] = Counter()
    for row in rows:
        explicit = _normalize_module_type(_cell(row, mapping, "module_type"))
        if explicit and explicit in IMPORTABLE_MODULES:
            counts[explicit] += 1
            continue
        if _cell(row, mapping, "coin_id").strip():
            counts["crypto"] += 1
            continue
        for candidate in (
            _cell(row, mapping, "security_name"),
            find_security_name_in_row(row, mapping),
        ):
            if candidate:
                guessed = _guess_module_from_security_name(candidate)
                if guessed:
                    counts[guessed] += 1
                break
    if not counts:
        return None
    top, freq = counts.most_common(1)[0]
    if freq >= len(rows) * 0.5:
        return top
    return None


async def _parse_row_fields(
    row_number: int,
    row: Dict[str, str],
    mapping: Dict[str, ImportField],
    *,
    default_module_type: Optional[str] = None,
    default_currency: Optional[str] = None,
    default_trade_date: Optional[date] = None,
    row_kind: RowKind,
    resolve_external: bool = False,
) -> StudioParsedFields:
    issues: List[str] = []
    field_rules: Dict[str, str] = {}
    columns = list(row.keys())

    def pull(field: ImportField) -> Any:
        value, rule = extract_field_from_row(row, mapping, columns, field)
        if rule:
            field_rules[field] = rule
        return value

    module_raw = pull("module_type")
    module_type = (
        module_raw
        if isinstance(module_raw, str) and module_raw in IMPORTABLE_MODULES
        else _normalize_module_type(str(module_raw or ""))
    )
    if not module_type or module_type not in IMPORTABLE_MODULES:
        module_type = _infer_module_from_row(row, mapping, _effective_default_module_type(default_module_type))

    tx_type = pull("transaction_type")
    if not isinstance(tx_type, str):
        tx_type = _normalize_transaction_type(_cell(row, mapping, "transaction_type")) or "buy"

    coin_raw = pull("coin_id") or _cell(row, mapping, "coin_id")
    isin = find_isin_in_row(row, mapping)
    name_raw = pull("security_name") or find_security_name_in_row(row, mapping) or _cell(row, mapping, "security_name")
    ticker_cell = _cell(row, mapping, "ticker")
    ticker_raw = ticker_cell if is_likely_ticker_symbol(ticker_cell) else None
    if ticker_raw and ticker_cell:
        field_rules["ticker"] = field_rules.get("ticker") or f"{ticker_cell} → ticker {ticker_raw}"

    identifier = ""
    display = ""
    source = "raw"
    confidence = 0.0

    effective_module = module_type if module_type in IMPORTABLE_MODULES else "stock"

    async def resolve_value(value: str) -> Tuple[str, str, str, float]:
        cached = resolve_from_cache(value, module_type=effective_module)
        if cached:
            return cached
        if resolve_external:
            return await resolve_identifier_for_module(value, module_type=effective_module)
        return resolve_local(value, module_type=effective_module)

    if coin_raw:
        identifier = str(coin_raw).lower()
        display = str(coin_raw).title()
        source = "coin_id"
        confidence = 0.9
        module_type = "crypto"
    elif isin:
        identifier, display, source, confidence = await resolve_value(isin)
        if name_raw:
            display = str(name_raw)
        field_rules["identifier"] = field_rules.get("identifier") or (
            f"ISIN {isin} → {identifier}" if source == "resolved_isin" else f"ISIN {isin}"
        )
    elif name_raw:
        identifier, display, source, confidence = await resolve_value(str(name_raw))
        if source in ("resolved_name", "resolved_isin", "resolved_scheme"):
            field_rules["identifier"] = f"{name_raw} → {identifier}"
            if source in ("resolved_name", "resolved_scheme") and confidence < 0.7:
                issues.append(f"Low confidence name match ({int(confidence * 100)}%)")
        elif source in ("unresolved_name", "unresolved_scheme"):
            field_rules["identifier"] = f"{name_raw} (resolves at import)"
    elif ticker_raw:
        identifier, display, source, confidence = await resolve_value(str(ticker_raw))
        if source != "raw":
            field_rules["identifier"] = f"{ticker_raw} → {identifier}"

    qty = pull("quantity")
    if not isinstance(qty, (int, float)):
        qty = _parse_number(_cell(row, mapping, "quantity"))
    price = pull("buy_price")
    if not isinstance(price, (int, float)):
        price = _parse_number(_cell(row, mapping, "buy_price"))

    if qty is None or qty <= 0:
        issues.append("Missing or invalid quantity")
    if price is None or price <= 0:
        issues.append("Missing or invalid price")

    currency_val = pull("currency")
    currency_default = _effective_default_currency(default_currency)
    if isinstance(currency_val, str) and is_valid_currency_code(currency_val.strip().upper()):
        currency = currency_val.strip().upper()
    else:
        currency = _parse_currency(_cell(row, mapping, "currency"), currency_default)

    trade_date_raw = _cell(row, mapping, "trade_date")
    trade_date_val = pull("trade_date")
    if isinstance(trade_date_val, date):
        trade_date = trade_date_val
    else:
        trade_date = _parse_date(trade_date_raw)
    trade_timestamp = resolve_trade_timestamp(
        row,
        mapping,
        trade_date,
        trade_date_raw=trade_date_raw or "",
    )
    if trade_timestamp is not None and trade_date is None:
        trade_date = trade_timestamp.date()
    trade_date_default = _effective_default_trade_date(default_trade_date)
    if trade_date is None:
        trade_date = trade_date_default
        if trade_date is not None and trade_timestamp is None:
            trade_timestamp = resolve_trade_timestamp(
                row,
                mapping,
                trade_date,
                trade_date_raw=trade_date_raw or "",
            )
        if trade_date is not None and not trade_date_raw.strip():
            field_rules["trade_date"] = "default"
    if trade_date is None and row_kind == "trade":
        issues.append("Missing trade date")

    note_val = pull("note")
    note = (str(note_val) if note_val else _cell(row, mapping, "note")) or None
    if not _has_trade_identifier(
        StudioParsedFields(
            identifier=identifier or None,
            identifier_display=display or None,
            identifier_source=source,
        )
    ) and row_kind == "trade":
        issues.append("Missing ticker or security name")

    if row_kind in ("fee", "cash", "dividend"):
        issues.append(f"Classified as {row_kind} — review before importing")

    return StudioParsedFields(
        module_type=module_type,
        transaction_type=tx_type,
        identifier=identifier or None,
        identifier_display=display or None,
        identifier_source=source,
        identifier_confidence=confidence,
        quantity=float(qty) if isinstance(qty, (int, float)) else None,
        price_per_unit=float(price) if isinstance(price, (int, float)) else None,
        currency=currency,
        trade_date=trade_date,
        trade_timestamp=trade_timestamp,
        note=note,
        issues=issues,
        field_rules=field_rules,
    )


def _has_trade_identifier(parsed: StudioParsedFields) -> bool:
    """True when the row has enough identity to import (ticker, ISIN, or company name)."""
    if parsed.identifier and str(parsed.identifier).strip():
        return True
    display = (parsed.identifier_display or "").strip()
    return bool(display) and parsed.identifier_source in (
        "unresolved_name", "isin_pending", "unresolved_scheme",
    )


def _apply_override(parsed: StudioParsedFields, override: StudioRowOverride) -> StudioParsedFields:
    data = parsed.model_dump()
    for key, val in override.model_dump(exclude_none=True).items():
        if key != "included":
            data[key] = val
    if override.identifier and str(override.identifier).strip():
        ident = str(override.identifier).strip()
        module = data.get("module_type")
        if module == "mutual_fund" and ident.isdigit():
            data["identifier"] = ident
        else:
            data["identifier"] = ident.upper()
        data["identifier_source"] = "manual"
        data["identifier_confidence"] = 1.0
    return StudioParsedFields(**data)


def _validation_issues(parsed: StudioParsedFields, row_kind: RowKind) -> List[str]:
    """Rebuild row issues from the current parsed values (after user overrides)."""
    issues: List[str] = []
    for issue in parsed.issues:
        if issue.startswith("Low confidence"):
            issues.append(issue)

    if row_kind in ("fee", "cash", "dividend"):
        issues.append(f"Classified as {row_kind} — drop row or fix column mapping")
        return issues

    if row_kind == "unknown":
        issues.append("Unclassified row — not a trade")
        return issues

    if row_kind != "trade":
        return issues

    has_identity = _has_trade_identifier(parsed)
    has_ticker = bool(parsed.identifier and str(parsed.identifier).strip())
    if has_identity and not has_ticker:
        if parsed.identifier_source in ("unresolved_name", "isin_pending", "unresolved_scheme"):
            if parsed.module_type == "mutual_fund":
                issues.append("Unresolved scheme — lookup failed")
            else:
                issues.append("Unresolved ticker — lookup failed")
        else:
            issues.append("Missing ticker or security name")
    elif not has_identity:
        issues.append("Missing ticker or security name")
    if parsed.quantity is None or parsed.quantity <= 0:
        issues.append("Missing or invalid quantity")
    if parsed.price_per_unit is None or parsed.price_per_unit <= 0:
        issues.append("Missing or invalid price")
    if not parsed.trade_date:
        issues.append("Missing trade date")
    if not parsed.currency:
        issues.append("Missing currency")
    if not parsed.module_type or parsed.module_type not in IMPORTABLE_MODULES:
        issues.append("Missing asset type")
    return issues


def merge_import_preview_into_studio_rows(
    studio_rows: List[ImportStudioRow],
    import_preview: CsvImportPreviewResponse,
) -> List[ImportStudioRow]:
    """Copy import-preview errors/warnings onto studio rows so the editor shows them."""
    preview_by_row = {row.row_number: row for row in import_preview.preview}
    merged: List[ImportStudioRow] = []

    for row in studio_rows:
        preview_row = preview_by_row.get(row.row_number)
        if preview_row is None:
            merged.append(row)
            continue

        issues = list(row.parsed.issues)
        if preview_row.error:
            for part in preview_row.error.split(";"):
                part = part.strip()
                if part and part not in issues:
                    issues.insert(0, part)
        if preview_row.warning:
            for part in preview_row.warning.split(";"):
                part = part.strip()
                if part and part not in issues:
                    issues.append(part)
        if preview_row.action == "duplicate_skipped":
            duplicate_msg = "Already in portfolio from a prior import"
            if duplicate_msg not in issues:
                issues.append(duplicate_msg)

        parsed_updates: Dict[str, Any] = {"issues": issues}
        if preview_row.identifier and preview_row.identifier.strip():
            parsed_updates["identifier"] = preview_row.identifier.strip()

        merged.append(
            row.model_copy(
                update={"parsed": row.parsed.model_copy(update=parsed_updates)}
            )
        )

    return merged


# Prefixes that are informational / soft warnings — they do NOT block import.
# Must stay in sync with isSoftPreviewIssue() in CsvImportStudio.tsx.
_SOFT_ISSUE_PREFIXES = (
    "Low confidence",
    "No Yahoo Finance price",
    "Ticker will be saved as",
    "Already in portfolio",
    "Auto stock split",
)


def _is_soft_issue(issue: str) -> bool:
    return any(issue.startswith(p) for p in _SOFT_ISSUE_PREFIXES)


def _row_has_blocking_issues(row: ImportStudioRow) -> bool:
    if not row.included:
        return False
    return any(not _is_soft_issue(issue) for issue in row.parsed.issues)


def _build_bulk_suggestions(
    studio_rows: List[ImportStudioRow],
    columns: List[str],
    mapping: Dict[str, ImportField],
    hidden_columns: Optional[Set[str]] = None,
) -> List[BulkActionSuggestion]:
    """Return a small set of high-value bulk actions (never one button per row)."""
    hidden_columns = hidden_columns or set()
    suggestions: List[BulkActionSuggestion] = []
    seen_ids: set[str] = set()
    max_total = 10
    min_similar_group = 4
    max_similar_groups = 3
    max_column_hides = 4

    def add(s: BulkActionSuggestion) -> None:
        if len(suggestions) >= max_total:
            return
        if s.id not in seen_ids and (s.affected_row_numbers or s.affected_columns):
            seen_ids.add(s.id)
            suggestions.append(s)

    # Fee / cash / dividend groups
    for kind in ("fee", "cash", "dividend"):
        rows = [r for r in studio_rows if r.row_kind == kind and r.included]
        if len(rows) >= 2:
            add(
                BulkActionSuggestion(
                    id=f"exclude_{kind}_rows",
                    label=f"Exclude {len(rows)} {kind} rows",
                    description=f"Rule-based: rows classified as {kind} transactions",
                    action_type="exclude_rows",
                    affected_row_numbers=[r.row_number for r in rows],
                )
            )

    # Similar groups (same fingerprint) — only large groups, largest first
    groups: Dict[str, List[ImportStudioRow]] = defaultdict(list)
    for row in studio_rows:
        if row.fingerprint:
            groups[row.fingerprint].append(row)

    similar_candidates: List[BulkActionSuggestion] = []
    for fp, members in groups.items():
        included = [m for m in members if m.included]
        if len(included) < min_similar_group:
            continue
        similar_candidates.append(
            BulkActionSuggestion(
                id=f"exclude_similar_{fp}",
                label=f"Exclude {len(included)} similar rows",
                description="Rows share the same fingerprint across description/type columns",
                action_type="exclude_rows",
                affected_row_numbers=[m.row_number for m in included],
            )
        )
    similar_candidates.sort(key=lambda s: len(s.affected_row_numbers), reverse=True)
    for candidate in similar_candidates[:max_similar_groups]:
        add(candidate)

    # Hide empty or unmapped columns (limit count)
    column_candidates: List[BulkActionSuggestion] = []
    for col in columns:
        if col in hidden_columns:
            continue
        field = mapping.get(col, "skip")
        empty = sum(1 for r in studio_rows if not (r.original.get(col) or "").strip())
        if empty >= max(1, len(studio_rows) * 0.95):
            column_candidates.append(
                BulkActionSuggestion(
                    id=f"hide_col_{col}",
                    label=f"Hide empty column “{col}”",
                    description=f"{empty}/{len(studio_rows)} rows empty",
                    action_type="hide_column",
                    affected_columns=[col],
                )
            )
        elif field == "skip" and empty >= len(studio_rows) * 0.5:
            column_candidates.append(
                BulkActionSuggestion(
                    id=f"hide_unmapped_{col}",
                    label=f"Hide unmapped column “{col}”",
                    description="Column is not mapped to any import field",
                    action_type="hide_column",
                    affected_columns=[col],
                )
            )
    column_candidates.sort(key=lambda s: len(s.affected_columns), reverse=True)
    for candidate in column_candidates[:max_column_hides]:
        add(candidate)

    return suggestions


_emit_progress = _emit_import_progress  # alias — single implementation in csv_import_service


async def build_studio_rows(
    rows: List[Dict[str, str]],
    mapping: Dict[str, ImportField],
    *,
    default_module_type: Optional[str] = None,
    default_currency: Optional[str] = None,
    default_trade_date: Optional[date] = None,
    excluded: Optional[Set[int]] = None,
    overrides: Optional[Dict[int, StudioRowOverride]] = None,
    resolve_external: bool = False,
    on_progress: Optional[ProgressFn] = None,
) -> List[ImportStudioRow]:
    excluded = excluded or set()
    overrides = overrides or {}
    studio_rows: List[ImportStudioRow] = []

    # Resolve unique securities via module-appropriate sources (AMFI or Yahoo).
    if resolve_external:
        default_mt = _effective_default_module_type(default_module_type)
        prefetch_items: List[Tuple[str, str]] = []
        seen_keys: set[Tuple[str, str]] = set()
        for row in rows:
            if _detect_row_kind(row, mapping) != "trade":
                continue
            module_type = _infer_module_from_row(row, mapping, default_mt) or default_mt or "stock"
            if module_type not in IMPORTABLE_MODULES:
                continue
            candidates: List[str] = []
            isin = find_isin_in_row(row, mapping)
            if isin:
                candidates.append(isin.strip())
            else:
                for field in ("ticker", "security_name"):
                    val = _cell(row, mapping, field)
                    if val and not is_likely_transaction_code(val) and not is_likely_isin(val):
                        candidates.append(val.strip())
                name = find_security_name_in_row(row, mapping)
                if name:
                    candidates.append(name.strip())
            for val in candidates:
                stripped = val.strip()
                if not needs_resolution(stripped, module_type=module_type):
                    continue
                key = (module_type, stripped)
                if key not in seen_keys:
                    seen_keys.add(key)
                    prefetch_items.append(key)
        if prefetch_items:
            _emit_progress(
                on_progress,
                phase="resolving",
                progress=18,
                message=f"Looking up {len(prefetch_items)} unique securities…",
                total=len(prefetch_items),
                current=0,
            )
            await prefetch_studio_securities(prefetch_items, on_progress=on_progress)
        elif on_progress:
            _emit_progress(
                on_progress,
                phase="resolving",
                progress=78,
                message="Identifiers already present — skipping lookup",
            )

    fingerprints: Dict[str, str] = {}
    for idx, row in enumerate(rows):
        fp = _row_fingerprint(row, mapping)
        if fp not in fingerprints:
            fingerprints[fp] = fp

    total_rows = len(rows)
    row_stride = max(1, total_rows // 12) if total_rows > 24 else total_rows + 1

    for idx, row in enumerate(rows):
        if on_progress and total_rows > 0 and idx % row_stride == 0:
            _emit_progress(
                on_progress,
                phase="rows",
                progress=80 + int(14 * idx / max(total_rows, 1)),
                message=f"Classifying row {idx + 1} of {total_rows}…",
                current=idx + 1,
                total=total_rows,
            )
        row_number = idx + 2
        row_kind = _detect_row_kind(row, mapping)
        parsed = await _parse_row_fields(
            row_number,
            row,
            mapping,
            default_module_type=default_module_type,
            default_currency=default_currency,
            default_trade_date=default_trade_date,
            row_kind=row_kind,
            resolve_external=resolve_external,
        )
        parsed = parsed.model_copy(update={"issues": _validation_issues(parsed, row_kind)})

        included = row_number not in excluded
        exclude_reason = None
        if row_kind in ("fee", "cash", "dividend") and included:
            exclude_reason = f"Auto-suggested exclude ({row_kind})"
            included = False

        if row_number in overrides:
            ov = overrides[row_number]
            if ov.included is not None:
                included = ov.included
            parsed = _apply_override(parsed, ov)

        parsed = parsed.model_copy(update={"issues": _validation_issues(parsed, row_kind)})

        fp = _row_fingerprint(row, mapping)
        studio_rows.append(
            ImportStudioRow(
                row_number=row_number,
                original=row,
                parsed=parsed,
                row_kind=row_kind,
                included=included,
                exclude_reason=exclude_reason,
                similar_group_id=fp,
                fingerprint=fp,
            )
        )

    return studio_rows


async def analyze_import_studio(
    content: bytes,
    *,
    on_progress: Optional[ProgressFn] = None,
) -> CsvImportStudioAnalyzeResponse:
    """Parse CSV and produce a full interactive studio state."""
    _emit_progress(on_progress, phase="parsing", progress=6, message="Reading CSV file…")
    columns, rows = parse_csv_content(content)
    if not rows:
        raise ValueError("CSV contains no data rows")

    _emit_progress(
        on_progress,
        phase="parsing",
        progress=12,
        message=f"Found {len(rows)} rows across {len(columns)} columns",
        total=len(rows),
    )

    _emit_progress(on_progress, phase="mapping", progress=16, message="Detecting column types…")
    profiles = profile_columns(columns, rows)
    suggested = infer_studio_column_mapping(profiles)
    mapping = _mapping_dict(suggested)
    default_currency = _infer_default_currency(rows, mapping)
    default_module_type = _infer_default_module_type(rows, mapping)
    _emit_progress(
        on_progress,
        phase="mapping",
        progress=20,
        message=f"Mapped {len([s for s in suggested if s.field != 'skip'])} columns",
    )

    studio_rows = await build_studio_rows(
        rows,
        mapping,
        default_module_type=default_module_type,
        default_currency=default_currency,
        resolve_external=True,
        on_progress=on_progress,
    )
    _emit_progress(on_progress, phase="finalizing", progress=96, message="Building suggestions…")
    bulk = _build_bulk_suggestions(studio_rows, columns, mapping)

    warnings: List[str] = []
    rule_based = [s for s in suggested if s.rule_based]
    if not rule_based:
        warnings.append("Few columns matched by name rules — review mappings carefully.")
    if not any(s.field in ("ticker", "security_name", "coin_id") for s in suggested):
        warnings.append("No ticker or security name column detected.")

    _emit_progress(
        on_progress,
        phase="finalizing",
        progress=100,
        message=f"Ready — {len(studio_rows)} rows parsed",
        total=len(studio_rows),
    )

    return CsvImportStudioAnalyzeResponse(
        columns=columns,
        column_profiles=profiles,
        suggested_mapping=suggested,
        rows=studio_rows,
        row_count=len(rows),
        default_currency=default_currency,
        default_module_type=default_module_type,
        bulk_suggestions=bulk,
        warnings=warnings,
    )


def _studio_row_to_transaction(row: ImportStudioRow) -> Optional[AiImportTransaction]:
    p = row.parsed
    if not row.included:
        return None
    if not p.module_type or p.module_type not in IMPORTABLE_MODULES:
        return None
    if not p.identifier or not p.quantity or not p.price_per_unit:
        return None
    if p.quantity <= 0 or p.price_per_unit <= 0:
        return None
    if not p.currency:
        return None
    if not p.trade_date:
        return None
    identifier = p.identifier
    if p.module_type in YFINANCE_MODULE_TYPES:
        from app.services.yfinance_client import qualify_yfinance_symbol

        identifier = qualify_yfinance_symbol(identifier, currency=p.currency) or identifier
    return AiImportTransaction(
        module_type=p.module_type,
        transaction_type=p.transaction_type or "buy",
        identifier=identifier,
        quantity=p.quantity,
        price_per_unit=p.price_per_unit,
        currency=p.currency,
        trade_date=p.trade_date,
        trade_timestamp=p.trade_timestamp,
        note=p.note,
        source_row=row.row_number,
        friendly_name=p.identifier_display,
    )


async def preview_import_studio(
    session: Session,
    user_id: int,
    body: CsvImportStudioRequest,
    *,
    resolve_external: bool = False,
) -> CsvImportStudioPreviewResponse:
    """Rebuild studio rows and import preview from user customizations.

    resolve_external=False (default): uses the resolution cache warmed during
    analyze_import_studio — fast, suitable for every user edit (currency change,
    mapping tweak, row toggle).  Pass True only when external resolution is known
    to be cold (e.g. a fresh commit path that skipped analyze).
    """
    mapping = body.mapping
    excluded = set(body.excluded_row_numbers)
    overrides: Dict[int, StudioRowOverride] = {
        int(k): v for k, v in (body.row_overrides or {}).items()
    }

    studio_rows = await build_studio_rows(
        body.rows,
        mapping,
        default_module_type=body.default_module_type,
        default_currency=body.default_currency,
        default_trade_date=body.default_trade_date,
        excluded=excluded,
        overrides=overrides,
        resolve_external=resolve_external,
    )

    hidden = set(body.hidden_columns)
    bulk = _build_bulk_suggestions(studio_rows, list(body.rows[0].keys()) if body.rows else [], mapping, hidden)

    transactions = []
    for row in studio_rows:
        tx = _studio_row_to_transaction(row)
        if tx:
            transactions.append(tx)

    import_preview = await preview_structured_transactions(session, user_id, transactions)
    studio_rows = merge_import_preview_into_studio_rows(studio_rows, import_preview)
    warnings: List[str] = []
    if not transactions:
        warnings.append("No rows selected for import — include rows with valid ticker, quantity, and price.")
    missing_currency = [
        r.row_number for r in studio_rows
        if r.included and r.row_kind == "trade" and not r.parsed.currency
    ]
    if missing_currency:
        warnings.append(
            f"{len(missing_currency)} included row(s) still need a currency — set a default for all in preview."
        )
    missing_module_type = [
        r.row_number for r in studio_rows
        if r.included and r.row_kind == "trade" and not r.parsed.module_type
    ]
    if missing_module_type:
        warnings.append(
            f"{len(missing_module_type)} included row(s) still need an asset type — choose stock, mutual fund, etc."
        )
    missing_trade_date = [
        r.row_number for r in studio_rows
        if r.included and r.row_kind == "trade" and not r.parsed.trade_date
    ]
    if missing_trade_date:
        warnings.append(
            f"{len(missing_trade_date)} included row(s) still need a trade date — set a default for all in preview."
        )

    yahoo_warning_rows = [
        r for r in import_preview.preview
        if r.warning and "Yahoo Finance" in r.warning
    ]
    if yahoo_warning_rows:
        warnings.append(
            f"{len(yahoo_warning_rows)} row(s) have no Yahoo Finance price — check Issues column or exclude those rows."
        )

    return CsvImportStudioPreviewResponse(
        studio_rows=studio_rows,
        bulk_suggestions=bulk,
        import_preview=import_preview,
        warnings=warnings,
    )


async def commit_import_studio(
    session: Session,
    user: User,
    body: CsvImportStudioRequest,
    *,
    on_progress: Optional[ProgressFn] = None,
) -> CsvImportCommitResponse:
    """Commit studio selections to the portfolio."""
    _emit_progress(on_progress, phase="validating", progress=5, message="Preparing import…")
    # resolve_external=False: security cache was warmed during analyze+preview; re-fetching
    # here would add ~seconds of latency for no benefit right before commit.
    preview_response = await preview_import_studio(session, user.id, body)
    importable_count = len([
        r for r in preview_response.import_preview.preview
        if r.action in ("asset_created", "transaction_added") and not r.error
    ])
    _emit_progress(
        on_progress,
        phase="validating",
        progress=20,
        message=f"Ready to import {importable_count} transaction(s)…",
        total=importable_count,
    )
    blocking = [r for r in preview_response.studio_rows if _row_has_blocking_issues(r)]
    if blocking:
        nums = ", ".join(str(r.row_number) for r in blocking[:8])
        extra = f" (+{len(blocking) - 8} more)" if len(blocking) > 8 else ""
        raise ValueError(
            f"{len(blocking)} included row(s) still have issues (rows {nums}{extra}). "
            "Fix them in the editor or drop them before importing."
        )
    return await commit_preview_rows(
        session,
        user,
        preview_response.import_preview,
        source="csv_studio",
        on_progress=on_progress,
        progress_base=22,
        progress_span=78,
    )
