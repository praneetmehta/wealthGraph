"""Per-field value mappers for broker CSV exports (Trade Republic, etc.)."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.schemas.csv_import import ImportField
from app.services.currency_codes import is_valid_currency_code

ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")

# Ledger / event codes that are NOT security identifiers
LEDGER_CASH_RE = re.compile(
    r"(cash_credit|cash_debit|cash_transfer|bank_transfer|fx_credit|fx_debit|"
    r"sepa_credit|sepa_debit|dividend_credit|interest_credit|interest_payment)",
    re.I,
)
LEDGER_FEE_RE = re.compile(
    r"(service_charge|platform_fee|commission|custody_fee|fx_fee|stamp_duty|"
    r"transaction_fee|regulatory_fee)",
    re.I,
)
LEDGER_TRADE_RE = re.compile(
    r"(asset_trade_buy|asset_trade_sell|trade_buy|trade_sell)",
    re.I,
)

DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%d/%m/%Y",
    "%m-%d-%Y",
    "%d-%m-%Y",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%SZ",
    # Human-readable formats (e.g. broker confirmation emails)
    "%d %b %Y",
    "%d %B %Y",
    "%b %d, %Y",
    "%B %d, %Y",
)

FIELD_MAPPER_LABELS: Dict[ImportField, str] = {
    "transaction_type": (
        "buy/sell side — Purchase, Redeem, SIP, SWP, Switch In/Out, subscription, etc."
    ),
    "ticker": "Ticker symbol",
    "security_name": "Company / security name",
    "coin_id": "Crypto coin id",
    "quantity": "Positive share/unit quantity",
    "buy_price": "Price per unit (or derived from total ÷ qty)",
    "currency": "3-letter currency code",
    "trade_date": "Date or datetime",
    "module_type": "Asset class",
    "note": "Notes / order reference",
}


DATEISH_RE = re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}")
NUMERIC_AMOUNT_RE = re.compile(r"^-?\d+(\.\d+)?$")
IGNORE_TICKER_TOKENS = frozenset({
    "TRADES", "TRADE", "BUY", "SELL", "CASH", "FEE", "USD", "EUR", "GBP",
    "STOCK", "CRYPTO", "EQUITY", "SHARES",
})
# Broker export buckets (Trade Republic "Category" / "Transaction Category" column values)
BROKER_EVENT_CATEGORY_TOKENS = frozenset({
    "trades", "trade", "cash", "fees", "fee", "interest", "dividend", "dividends",
    "transfer", "transfers", "refund", "tax", "savings", "other", "corporate action",
    "corporate_action", "securities", "security", "payments", "payment",
})


def is_likely_date_or_timestamp(value: str) -> bool:
    """True for date/datetime cell values that must not be treated as security names."""
    text = (value or "").strip()
    if not text:
        return False
    if DATEISH_RE.match(text):
        return True
    if map_trade_date(text) is not None:
        return True
    if map_trade_timestamp(text) is not None:
        return True
    return False


def is_likely_numeric_amount(value: str) -> bool:
    """True for plain numbers (prices, quantities) that must not be treated as tickers."""
    cleaned = (
        (value or "")
        .strip()
        .replace(",", "")
        .replace("$", "")
        .replace("€", "")
        .replace("£", "")
    )
    if not cleaned:
        return False
    return bool(NUMERIC_AMOUNT_RE.match(cleaned))


def is_likely_ticker_symbol(value: str) -> bool:
    """True for short exchange symbols, not ISINs, dates, or ledger words."""
    if not value or is_likely_isin(value) or is_likely_transaction_code(value):
        return False
    if is_likely_numeric_amount(value):
        return False
    if DATEISH_RE.match(value.strip()) or map_trade_date(value):
        return False
    from app.services.yfinance_client import TICKER_RE

    upper = value.strip().upper()
    if upper in IGNORE_TICKER_TOKENS:
        return False
    if not any(ch.isalpha() for ch in upper):
        return False
    return bool(TICKER_RE.match(upper)) and not upper.isdigit()


def _token(value: str) -> str:
    return re.sub(r"[\s_\-]+", " ", (value or "").strip().lower())


def _compact_token(value: str) -> str:
    return _token(value).replace(" ", "_")


# Normalized broker / registrar labels → buy | sell (Indian MF, global brokers, EU).
# Keys use _token() spacing; _compact_token() underscore forms are registered in _register_transaction_aliases().
TRANSACTION_TYPE_ALIASES: Dict[str, str] = {
    # --- Generic / equity brokers ---
    "buy": "buy",
    "b": "buy",
    "bought": "buy",
    "long": "buy",
    "acquired": "buy",
    "acquisition": "buy",
    "buy trade": "buy",
    "buy order": "buy",
    "market buy": "buy",
    "limit buy": "buy",
    "asset trade buy": "buy",
    "asset_trade_buy": "buy",
    "trade buy": "buy",
    "trade_buy": "buy",
    "buy trade": "buy",
    "buy_trade": "buy",
    "kauf": "buy",
    "achat": "buy",
    "sell": "sell",
    "s": "sell",
    "sold": "sell",
    "short": "sell",
    "disposal": "sell",
    "dispose": "sell",
    "divest": "sell",
    "divestment": "sell",
    "sell trade": "sell",
    "sell order": "sell",
    "market sell": "sell",
    "limit sell": "sell",
    "asset trade sell": "sell",
    "asset_trade_sell": "sell",
    "trade sell": "sell",
    "trade_sell": "sell",
    "sell trade": "sell",
    "sell_trade": "sell",
    "verkauf": "sell",
    "vente": "sell",
    # --- Indian mutual funds (CAMS / KFintech / MFCentral / broker exports) ---
    "purchase": "buy",
    "purch": "buy",
    "purchased": "buy",
    "fresh purchase": "buy",
    "new purchase": "buy",
    "additional purchase": "buy",
    "add purchase": "buy",
    "lump sum": "buy",
    "lumpsum": "buy",
    "subscription": "buy",
    "subscribe": "buy",
    "subscribed": "buy",
    "sub": "buy",
    "sip": "buy",
    "sys sip": "buy",
    "systematic investment": "buy",
    "systematic investment plan": "buy",
    "sys investment plan": "buy",
    "nfo": "buy",
    "nfo subscription": "buy",
    "nfo purchase": "buy",
    "allotment": "buy",
    "allot": "buy",
    "unit allotment": "buy",
    "units allotted": "buy",
    "bonus": "buy",
    "bonus units": "buy",
    "unit bonus": "buy",
    "reinvestment": "buy",
    "reinvest": "buy",
    "dividend reinvestment": "buy",
    "div reinvestment": "buy",
    "idcw reinvestment": "buy",
    "growth reinvestment": "buy",
    "switch in": "buy",
    "switchin": "buy",
    "switch-in": "buy",
    "switch_in": "buy",
    "stp in": "buy",
    "stp-in": "buy",
    "stp_in": "buy",
    "transfer in": "buy",
    "transferin": "buy",
    "transfer-in": "buy",
    "transfer_in": "buy",
    "inbound": "buy",
    "credit units": "buy",
    "redeem": "sell",
    "redeemed": "sell",
    "redemption": "sell",
    "redm": "sell",
    "partial redemption": "sell",
    "full redemption": "sell",
    "complete redemption": "sell",
    "withdrawal": "sell",
    "withdraw": "sell",
    "withdrawn": "sell",
    "swp": "sell",
    "systematic withdrawal": "sell",
    "systematic withdrawal plan": "sell",
    "sys withdrawal plan": "sell",
    "switch out": "sell",
    "switchout": "sell",
    "switch-out": "sell",
    "switch_out": "sell",
    "stp out": "sell",
    "stp-out": "sell",
    "stp_out": "sell",
    "transfer out": "sell",
    "transferout": "sell",
    "transfer-out": "sell",
    "transfer_out": "sell",
    "outbound": "sell",
    "debit units": "sell",
    # --- Common export abbreviations / mixed case (normalized via _token) ---
    "p": "buy",
    "r": "sell",
}


def _register_transaction_alias_variants(base: Dict[str, str]) -> Dict[str, str]:
    """Expand aliases with underscore forms and dedupe to a single side per key."""
    merged: Dict[str, str] = {}
    for key, side in base.items():
        for variant in {key, _token(key), _compact_token(key)}:
            if not variant:
                continue
            existing = merged.get(variant)
            if existing and existing != side:
                continue
            merged[variant] = side
    return merged


TRANSACTION_TYPE_LOOKUP: Dict[str, str] = _register_transaction_alias_variants(TRANSACTION_TYPE_ALIASES)

# Longer phrases first so "partial redemption" wins over "redemption".
TRANSACTION_TYPE_PHRASE_RULES: Tuple[Tuple[str, str], ...] = tuple(
    sorted(TRANSACTION_TYPE_LOOKUP.items(), key=lambda item: (-len(item[0]), item[0]))
)

TRANSACTION_SELL_RE = re.compile(
    r"(\bsell\b|sold|short(?!\s+term\b)|asset_trade_sell|trade_sell|sell_trade|"
    r"\bredeem\w*|redemption|withdraw\w*|swp\b|switch[\s_-]*out|transfer[\s_-]*out|"
    r"partial[\s_-]*redemption|full[\s_-]*redemption|systematic[\s_-]*withdrawal|"
    r"verkauf|vente|disposal|divest)",
    re.I,
)
TRANSACTION_BUY_RE = re.compile(
    r"(\bbuy\b|bought|long(?!\s+term\b)|asset_trade_buy|trade_buy|buy_trade|"
    r"\bpurchase\w*|subscription|subscribe|\bsip\b|switch[\s_-]*in|transfer[\s_-]*in|"
    r"fresh[\s_-]*purchase|additional[\s_-]*purchase|systematic[\s_-]*investment|"
    r"dividend[\s_-]*reinvest|reinvestment|allotment|bonus[\s_-]*units|\bnfo\b|"
    r"kauf|achat|acquired)",
    re.I,
)


def is_likely_isin(value: str) -> bool:
    return bool(ISIN_RE.match((value or "").strip().upper()))


def is_broker_event_category(value: str) -> bool:
    """True for broker ledger section labels like trades/cash, not company names."""
    key = _token(value)
    compact = key.replace(" ", "_")
    return key in BROKER_EVENT_CATEGORY_TOKENS or compact in BROKER_EVENT_CATEGORY_TOKENS


def is_broker_event_category_column(header: str, sample_values: List[str]) -> bool:
    """True when a column is the broker's event bucket (Category / Transaction Category)."""
    normalized = _token(header)
    if "category" not in normalized and "section" not in normalized:
        return False
    values = [v.strip() for v in sample_values if v.strip()]
    if not values:
        return False
    hits = sum(1 for v in values if is_broker_event_category(v))
    return hits >= max(1, len(values) // 2)


def is_likely_transaction_code(value: str) -> bool:
    text = _token(value)
    compact = _compact_token(value)
    if not text:
        return False
    # Long fund labels are not ledger codes (e.g. "HDFC Short Term Debt Fund …").
    if len(text.split()) >= 4 and "fund" in text:
        return False
    if LEDGER_CASH_RE.search(text.replace(" ", "_")):
        return True
    if LEDGER_FEE_RE.search(text.replace(" ", "_")):
        return True
    if LEDGER_TRADE_RE.search(text.replace(" ", "_")):
        return True
    if TRANSACTION_BUY_RE.search(text) or TRANSACTION_SELL_RE.search(text):
        return True
    if text in TRANSACTION_TYPE_LOOKUP or compact in TRANSACTION_TYPE_LOOKUP:
        return True
    if text in {"buy", "sell", "b", "s", "trade", "trades"}:
        return True
    if is_broker_event_category(value):
        return True
    return False


def is_likely_company_name(value: str) -> bool:
    text = (value or "").strip()
    if not text or is_likely_isin(text) or is_likely_transaction_code(text):
        return False
    if is_broker_event_category(text):
        return False
    if is_likely_date_or_timestamp(text):
        return False
    if " " in text and len(text) > 3:
        return True
    return len(text) > 5 and any(ch.isalpha() for ch in text) and not text.isupper()


def map_transaction_type(raw: str) -> Optional[str]:
    """Map broker phrasing to buy/sell."""
    if not raw or not str(raw).strip():
        return None
    text = _token(raw)
    compact = _compact_token(raw)
    if not text:
        return None

    exact = TRANSACTION_TYPE_LOOKUP.get(text) or TRANSACTION_TYPE_LOOKUP.get(compact)
    if exact:
        return exact

    for phrase, side in TRANSACTION_TYPE_PHRASE_RULES:
        if len(phrase) < 3:
            continue
        phrase_compact = phrase.replace(" ", "_")
        if phrase in text or phrase_compact in compact:
            return side

    if TRANSACTION_SELL_RE.search(text) or TRANSACTION_SELL_RE.search(compact):
        return "sell"
    if TRANSACTION_BUY_RE.search(text) or TRANSACTION_BUY_RE.search(compact):
        return "buy"
    return None


def classify_ledger_code(raw: str) -> Optional[str]:
    """
    Classify broker ledger codes.

    Returns: trade | cash | fee | dividend | None
    """
    if not raw:
        return None
    compact = _token(raw).replace(" ", "_")
    if LEDGER_CASH_RE.search(compact) or "cash credit" in _token(raw) or "cash debit" in _token(raw):
        return "cash"
    if LEDGER_FEE_RE.search(compact):
        return "fee"
    if "dividend" in compact:
        return "dividend"
    if LEDGER_TRADE_RE.search(compact):
        return "trade"
    if map_transaction_type(raw):
        return "trade"
    return None


def _parse_number(raw: str) -> Optional[float]:
    if not raw:
        return None
    cleaned = (
        str(raw).strip()
        .replace(",", "")
        .replace("$", "")
        .replace("€", "")
        .replace("£", "")
    )
    try:
        return float(cleaned)
    except ValueError:
        return None


def map_quantity(raw: str) -> Optional[float]:
    num = _parse_number(raw)
    if num is None or num <= 0:
        return None
    return num


def map_price(raw: str) -> Optional[float]:
    num = _parse_number(raw)
    if num is None:
        return None
    price = abs(num)
    if price <= 0:
        return None
    return price


def map_currency(raw: str) -> Optional[str]:
    text = (raw or "").strip().upper()
    if is_valid_currency_code(text):
        return text
    if text.startswith("$"):
        return "USD"
    if text.startswith("€"):
        return "EUR"
    if text.startswith("£"):
        return "GBP"
    return None


def map_trade_date(raw: str) -> Optional[date]:
    if not raw:
        return None
    value = str(raw).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value[:26], fmt).date()
        except ValueError:
            continue
    if len(value) >= 10:
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(value[:10], fmt).date()
            except ValueError:
                continue
    return None


def map_trade_timestamp(raw: str) -> Optional[datetime]:
    """Parse broker execution datetime when the CSV cell includes a time component."""
    if not raw:
        return None
    value = str(raw).strip()
    if not any(sep in value for sep in (" ", "T")):
        return None

    datetime_formats = (
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S",
        "%d-%m-%Y %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M:%S",
    )
    for fmt in datetime_formats:
        try:
            parsed = datetime.strptime(value[:26], fmt)
            return parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


TIME_OF_DAY_RE = re.compile(
    r"^(?P<h>\d{1,2}):(?P<m>\d{2})(?::(?P<s>\d{2}))?(?:\.(?P<f>\d+))?\s*(?P<ampm>[AP]M)?$",
    re.IGNORECASE,
)


def map_time_of_day(raw: str) -> Optional[tuple[int, int, int, int]]:
    """Parse a time-only cell (HH:MM or HH:MM:SS)."""
    val = str(raw or "").strip()
    if not val:
        return None
    match = TIME_OF_DAY_RE.match(val)
    if not match:
        return None
    hour = int(match.group("h"))
    minute = int(match.group("m"))
    second = int(match.group("s") or 0)
    micro = 0
    if match.group("f"):
        micro = int(match.group("f")[:6].ljust(6, "0"))
    ampm = (match.group("ampm") or "").upper()
    if ampm == "PM" and hour < 12:
        hour += 12
    elif ampm == "AM" and hour == 12:
        hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    return hour, minute, second, micro


def resolve_trade_timestamp(
    row: Dict[str, str],
    mapping: Dict[str, ImportField],
    trade_date: Optional[date],
    *,
    trade_date_raw: str = "",
) -> Optional[datetime]:
    """Return execution timestamp from a datetime cell or date + separate time column."""
    ts = map_trade_timestamp(trade_date_raw or "")
    if ts is not None:
        return ts
    if trade_date is None:
        return None

    for col, raw in row.items():
        val = str(raw or "").strip()
        if not val:
            continue
        field = mapping.get(col, "skip")
        col_lower = col.lower().replace("_", " ")
        is_time_col = "time" in col_lower and field in ("skip", "note")
        if field not in ("skip", "note") and not is_time_col:
            continue
        tod = map_time_of_day(val)
        if tod is None:
            continue
        hour, minute, second, micro = tod
        return datetime(
            trade_date.year,
            trade_date.month,
            trade_date.day,
            hour,
            minute,
            second,
            micro,
            tzinfo=timezone.utc,
        )
    return None


def map_module_type(raw: str) -> Optional[str]:
    from app.services.csv_import_service import _normalize_module_type

    return _normalize_module_type(raw)


def score_value_for_field(field: ImportField, raw: str) -> float:
    """How well a cell value fits an import field (0–1)."""
    if not raw or not str(raw).strip():
        return 0.0
    val = str(raw).strip()

    if field == "transaction_type":
        return 1.0 if map_transaction_type(val) else 0.0

    if field == "ticker":
        if is_likely_ticker_symbol(val):
            return 0.95
        return 0.0

    if field == "security_name":
        return 1.0 if is_likely_company_name(val) else 0.0

    if field == "coin_id":
        t = val.lower()
        if " " in t or is_likely_transaction_code(t):
            return 0.0
        return 0.7 if t.isalpha() or "-" in t else 0.0

    if field == "quantity":
        num = _parse_number(val)
        if num is None or num <= 0:
            return 0.0
        if num < 0:
            return 0.1
        if 0 < num < 1_000_000:
            return 0.9 if num < 100_000 else 0.5
        return 0.0

    if field == "buy_price":
        num = map_price(val)
        if num is None:
            return 0.0
        return 0.85 if 0.0001 <= num <= 500_000 else 0.3

    if field == "currency":
        return 1.0 if map_currency(val) else 0.0

    if field == "trade_date":
        return 1.0 if map_trade_date(val) else 0.0

    if field == "module_type":
        return 1.0 if map_module_type(val) else 0.0

    if field == "note":
        return 0.6 if len(val) > 8 else 0.0

    return 0.0


def apply_field_mapper(field: ImportField, raw: str) -> Tuple[Optional[Any], Optional[str]]:
    """
    Normalize a cell value for an import field.

    Returns (value, rule_label).
    """
    if not raw or not str(raw).strip():
        return None, None
    val = str(raw).strip()

    if field == "transaction_type":
        mapped = map_transaction_type(val)
        if mapped:
            return mapped, f"{val} → {mapped}"
        return None, None

    if field == "ticker":
        if is_likely_ticker_symbol(val):
            return val.strip().upper(), f"{val} → ticker {val.strip().upper()}"
        return None, None

    if field == "security_name":
        if is_likely_company_name(val):
            return val, f"{val} → security name"
        return None, None

    if field == "coin_id":
        if not is_likely_transaction_code(val):
            return val.lower(), f"{val} → coin"
        return None, None

    if field == "quantity":
        qty = map_quantity(val)
        if qty is not None:
            return qty, f"{val} → qty {qty}"
        return None, None

    if field == "buy_price":
        price = map_price(val)
        if price is not None:
            return price, f"{val} → price {price}"
        return None, None

    if field == "currency":
        ccy = map_currency(val)
        if ccy:
            return ccy, f"{val} → {ccy}"
        return None, None

    if field == "trade_date":
        d = map_trade_date(val)
        if d:
            return d, f"{val} → {d.isoformat()}"
        return None, None

    if field == "module_type":
        mt = map_module_type(val)
        if mt:
            return mt, f"{val} → {mt}"
        return None, None

    if field == "note":
        return val, None

    return None, None


def extract_field_from_row(
    row: Dict[str, str],
    mapping: Dict[str, ImportField],
    columns: List[str],
    field: ImportField,
) -> Tuple[Optional[Any], Optional[str]]:
    """
    Read a field only from columns explicitly mapped to that import field.

    Skipped or unmapped columns are never scanned — user mapping is authoritative
    after the studio preview step.
    """
    rules: List[str] = []

    for col in columns:
        if mapping.get(col) != field:
            continue
        raw = (row.get(col) or "").strip()
        if not raw:
            continue
        value, rule = apply_field_mapper(field, raw)
        if value is not None:
            if rule:
                rules.append(f"{col}: {rule}")
            return value, "; ".join(rules) if rules else rule

    return None, None


def row_ledger_kind(row: Dict[str, str]) -> Optional[str]:
    """Inspect all cells for broker ledger classification."""
    for val in row.values():
        kind = classify_ledger_code(str(val or ""))
        if kind == "cash":
            return "cash"
        if kind == "fee":
            return "fee"
        if kind == "dividend":
            return "dividend"
    for val in row.values():
        if classify_ledger_code(str(val or "")) == "trade":
            return "trade"
    return None


def find_isin_in_row(
    row: Dict[str, str],
    mapping: Optional[Dict[str, ImportField]] = None,
) -> Optional[str]:
    """Return an ISIN found only in ticker/security_name mapped columns."""
    columns = list(row.keys())
    if mapping is not None:
        columns = [
            col for col in columns
            if mapping.get(col, "skip") in ("ticker", "security_name")
        ]
    for col in columns:
        text = (row.get(col) or "").strip().upper()
        if is_likely_isin(text):
            return text
    return None


def find_security_name_in_row(row: Dict[str, str], mapping: Dict[str, ImportField]) -> Optional[str]:
    value, _ = extract_field_from_row(row, mapping, list(row.keys()), "security_name")
    if isinstance(value, str):
        return value
    return None
