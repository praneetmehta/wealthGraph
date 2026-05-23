import pytest

from app.services.csv_import_studio_service import (
    _detect_row_kind,
    _infer_default_currency,
    infer_studio_column_mapping,
)
from app.services.csv_import_service import parse_csv_content, profile_columns


SAMPLE_CSV = (
    b"Date,Company,Shares,Price,Currency,Type\n"
    b"2024-01-15,Apple Inc,10,150.25,USD,Buy\n"
    b"2024-01-16,,,,USD,Service charge\n"
    b"2024-01-17,Cash withdrawal,,,USD,Withdrawal\n"
)


def test_infer_studio_mapping_detects_security_name_column():
    columns, rows = parse_csv_content(SAMPLE_CSV)
    profiles = profile_columns(columns, rows)
    mapping = infer_studio_column_mapping(profiles)
    by_col = {m.column: m for m in mapping}
    assert by_col["Company"].field == "security_name"
    assert by_col["Date"].field == "trade_date"
    assert by_col["Shares"].field == "quantity"
    assert by_col["Currency"].field == "currency"
    assert by_col["Currency"].rule_based is True


def test_detect_row_kind_classifies_fee_and_cash():
    columns, rows = parse_csv_content(SAMPLE_CSV)
    profiles = profile_columns(columns, rows)
    suggested = infer_studio_column_mapping(profiles)
    mapping = {s.column: s.field for s in suggested}

    assert _detect_row_kind(rows[0], mapping) == "trade"
    assert _detect_row_kind(rows[1], mapping) == "fee"
    assert _detect_row_kind(rows[2], mapping) == "cash"


def test_infer_default_currency():
    columns, rows = parse_csv_content(SAMPLE_CSV)
    profiles = profile_columns(columns, rows)
    suggested = infer_studio_column_mapping(profiles)
    mapping = {s.column: s.field for s in suggested}
    assert _infer_default_currency(rows, mapping) == "USD"


def test_infer_default_currency_returns_none_without_signals():
    rows = [{"Price": "150.25", "Shares": "10", "Company": "Apple Inc"}]
    mapping = {"Price": "buy_price", "Shares": "quantity", "Company": "security_name"}
    assert _infer_default_currency(rows, mapping) is None


@pytest.mark.asyncio
async def test_build_studio_rows_requires_default_currency_when_missing():
    from app.services.csv_import_studio_service import build_studio_rows

    rows = [{"Date": "2024-01-15", "Ticker": "AAPL", "Qty": "1", "Price": "100"}]
    mapping = {
        "Date": "trade_date",
        "Ticker": "ticker",
        "Qty": "quantity",
        "Price": "buy_price",
    }
    without_default = await build_studio_rows(rows, mapping, default_currency=None)
    assert without_default[0].parsed.currency is None
    assert "Missing currency" in without_default[0].parsed.issues

    with_default = await build_studio_rows(rows, mapping, default_currency="EUR")
    assert with_default[0].parsed.currency == "EUR"
    assert "Missing currency" not in with_default[0].parsed.issues


@pytest.mark.asyncio
async def test_build_studio_rows_requires_default_trade_date_when_missing():
    from datetime import date

    from app.services.csv_import_studio_service import build_studio_rows

    rows = [{"Ticker": "AAPL", "Qty": "1", "Price": "100", "Currency": "USD"}]
    mapping = {
        "Ticker": "ticker",
        "Qty": "quantity",
        "Price": "buy_price",
        "Currency": "currency",
    }
    without_default = await build_studio_rows(rows, mapping, default_module_type="stock")
    assert without_default[0].parsed.trade_date is None
    assert "Missing trade date" in without_default[0].parsed.issues

    with_default = await build_studio_rows(
        rows,
        mapping,
        default_module_type="stock",
        default_trade_date=date(2024, 6, 1),
    )
    assert with_default[0].parsed.trade_date == date(2024, 6, 1)
    assert "Missing trade date" not in with_default[0].parsed.issues


@pytest.mark.asyncio
async def test_build_studio_rows_requires_default_module_type_when_unidentified():
    from app.services.csv_import_studio_service import build_studio_rows

    rows = [{"Date": "2024-01-15", "Ticker": "AAPL", "Qty": "1", "Price": "100", "Currency": "USD"}]
    mapping = {
        "Date": "trade_date",
        "Ticker": "ticker",
        "Qty": "quantity",
        "Price": "buy_price",
        "Currency": "currency",
    }
    without_default = await build_studio_rows(rows, mapping, default_module_type=None)
    assert without_default[0].parsed.module_type is None
    assert "Missing asset type" in without_default[0].parsed.issues

    with_default = await build_studio_rows(rows, mapping, default_module_type="stock")
    assert with_default[0].parsed.module_type == "stock"
    assert "Missing asset type" not in with_default[0].parsed.issues


@pytest.mark.asyncio
async def test_build_studio_rows_infers_mutual_fund_from_security_name():
    from app.services.csv_import_studio_service import build_studio_rows

    rows = [{
        "Date": "2024-06-01",
        "Fund": "Motilal Oswal ELSS Tax Saver Fund Direct Growth",
        "Qty": "10",
        "Price": "25.5",
        "Currency": "INR",
    }]
    mapping = {
        "Date": "trade_date",
        "Fund": "security_name",
        "Qty": "quantity",
        "Price": "buy_price",
        "Currency": "currency",
    }
    studio_rows = await build_studio_rows(rows, mapping, default_module_type=None, resolve_external=False)
    assert studio_rows[0].parsed.module_type == "mutual_fund"
    assert "Missing asset type" not in studio_rows[0].parsed.issues


def test_guess_module_from_security_name():
    from app.services.csv_import_service import _guess_module_from_security_name

    assert _guess_module_from_security_name("Motilal Oswal ELSS Tax Saver Fund Direct Growth") == "mutual_fund"
    assert _guess_module_from_security_name("Apple Inc") is None


def test_infer_default_module_type_from_fund_names():
    from app.services.csv_import_studio_service import _infer_default_module_type

    rows = [
        {"Fund": "Motilal Oswal ELSS Tax Saver Fund Direct Growth", "Qty": "1"},
        {"Fund": "Edelweiss Recently Listed IPO Fund Direct Growth", "Qty": "2"},
    ]
    mapping = {"Fund": "security_name", "Qty": "quantity"}
    assert _infer_default_module_type(rows, mapping) == "mutual_fund"


def test_infer_default_module_type_returns_none_for_plain_tickers():
    from app.services.csv_import_studio_service import _infer_default_module_type

    rows = [{"Ticker": "AAPL", "Qty": "1"}, {"Ticker": "MSFT", "Qty": "2"}]
    mapping = {"Ticker": "ticker", "Qty": "quantity"}
    assert _infer_default_module_type(rows, mapping) is None


@pytest.mark.asyncio
async def test_row_override_identifier_applies_manual_ticker():
    from app.schemas.csv_import import StudioRowOverride
    from app.services.csv_import_studio_service import build_studio_rows

    rows = [{
        "Date": "2024-06-01",
        "Fund": "Motilal Oswal ELSS Tax Saver Fund Direct Growth",
        "Qty": "10",
        "Price": "25.5",
        "Currency": "INR",
    }]
    mapping = {
        "Date": "trade_date",
        "Fund": "security_name",
        "Qty": "quantity",
        "Price": "buy_price",
        "Currency": "currency",
    }
    overrides = {2: StudioRowOverride(identifier="133386")}
    studio_rows = await build_studio_rows(
        rows,
        mapping,
        default_module_type="mutual_fund",
        overrides=overrides,
        resolve_external=False,
    )
    assert studio_rows[0].parsed.identifier == "133386"
    assert studio_rows[0].parsed.identifier_source == "manual"
    assert "Unresolved scheme" not in " ".join(studio_rows[0].parsed.issues)


@pytest.mark.asyncio
async def test_unresolved_name_marks_row_not_import_ready():
    from app.services.csv_import_studio_service import build_studio_rows, _validation_issues

    rows = [{
        "Date": "2024-06-01",
        "Fund": "Some Unknown Fund Name XYZ",
        "Qty": "10",
        "Price": "25.5",
        "Currency": "INR",
    }]
    mapping = {
        "Date": "trade_date",
        "Fund": "security_name",
        "Qty": "quantity",
        "Price": "buy_price",
        "Currency": "currency",
    }
    studio_rows = await build_studio_rows(
        rows,
        mapping,
        default_module_type="mutual_fund",
        resolve_external=False,
    )
    parsed = studio_rows[0].parsed
    assert parsed.identifier in (None, "")
    issues = _validation_issues(parsed, studio_rows[0].row_kind)
    assert "Unresolved scheme — lookup failed" in issues


TRADE_REPUBLIC_CSV = (
    b"Timestamp,Category,Event,Code,Amount,Currency,ISIN,Company,Quantity,Unit Price,Note\n"
    b"2026-05-19 16:57:37.194000,trades,Sell Trade,ASSET_TRADE_SELL,-596.75,USD,US9168961038,Uranium Energy,50.0,11.935,Order Partial Id: abc-2\n"
    b"2026-05-19 16:57:37.228000,trades,Sell Trade,CASH_CREDIT,513.22,EUR,US9168961038,Uranium Energy,50.0,11.935,Order Partial Id: abc-2\n"
    b"2026-05-19 16:58:03.493000,trades,Buy Trade,ASSET_TRADE_BUY,1986.3,USD,US67066G1040,NVIDIA,9.0,220.7,Order Partial Id: xyz-1\n"
)


def _fake_yahoo_resolve(lookup: dict[str, tuple[str, str, str, float]]):
    async def fake_resolve(value, *, module_type):
        key = value.strip().upper()
        if key in lookup:
            return lookup[key]
        from app.services.security_resolution import resolve_local
        return resolve_local(value, module_type=module_type)

    return fake_resolve


def _patch_resolve(monkeypatch, fake_resolve):
    monkeypatch.setattr(
        "app.services.security_resolution.resolve_identifier_for_module",
        fake_resolve,
    )


ISIN_LOOKUP = {
    "US9168961038": ("UEC", "Uranium Energy Corp.", "resolved_isin", 0.92),
    "US67066G1040": ("NVDA", "NVIDIA Corporation", "resolved_isin", 0.95),
}

NAME_LOOKUP = {
    "APPLE INC": ("AAPL", "Apple Inc.", "resolved_name", 0.94),
    **ISIN_LOOKUP,
}


@pytest.mark.asyncio
async def test_trade_republic_rows_use_field_mappers(monkeypatch):
    from app.services.csv_import_studio_service import analyze_import_studio

    _patch_resolve(monkeypatch, _fake_yahoo_resolve(ISIN_LOOKUP))

    result = await analyze_import_studio(TRADE_REPUBLIC_CSV)

    trade_rows = [r for r in result.rows if r.row_kind == "trade"]
    cash_rows = [r for r in result.rows if r.row_kind == "cash"]
    assert len(trade_rows) == 2
    assert len(cash_rows) == 1
    assert cash_rows[0].included is False

    sell_row = next(r for r in trade_rows if r.parsed.transaction_type == "sell")
    buy_row = next(r for r in trade_rows if r.parsed.transaction_type == "buy")

    assert sell_row.parsed.identifier == "UEC"
    assert sell_row.parsed.identifier_display == "Uranium Energy"
    assert sell_row.parsed.quantity == 50.0
    assert sell_row.parsed.price_per_unit == 11.935
    assert "Missing or invalid quantity" not in sell_row.parsed.issues
    assert not any("Missing ticker" in i for i in sell_row.parsed.issues)

    assert buy_row.parsed.transaction_type == "buy"
    assert buy_row.parsed.identifier == "NVDA"
    assert buy_row.parsed.quantity == 9.0

    mapping = {s.column: s.field for s in result.suggested_mapping}
    assert mapping.get("Event") == "transaction_type" or mapping.get("Code") == "transaction_type"
    assert mapping.get("Company") == "security_name"


@pytest.mark.asyncio
async def test_trade_republic_commit_resolves_isins(monkeypatch):
    from app.services.csv_import_studio_service import build_studio_rows, _mapping_dict, infer_studio_column_mapping
    from app.services.csv_import_service import parse_csv_content, profile_columns

    async def fake_resolve(value, *, module_type):
        lookup = {
            "US9168961038": ("UEC", "Uranium Energy Corp.", "resolved_isin", 0.92),
            "US67066G1040": ("NVDA", "NVIDIA Corporation", "resolved_isin", 0.95),
        }
        key = value.strip().upper()
        if key in lookup:
            return lookup[key]
        from app.services.security_resolution import resolve_local
        return resolve_local(value, module_type=module_type)

    _patch_resolve(monkeypatch, fake_resolve)

    columns, rows = parse_csv_content(TRADE_REPUBLIC_CSV)
    mapping = _mapping_dict(infer_studio_column_mapping(profile_columns(columns, rows)))
    studio_rows = await build_studio_rows(rows, mapping, resolve_external=True)
    trade_rows = [r for r in studio_rows if r.row_kind == "trade"]
    sell_row = next(r for r in trade_rows if r.parsed.transaction_type == "sell")
    buy_row = next(r for r in trade_rows if r.parsed.transaction_type == "buy")
    assert sell_row.parsed.identifier == "UEC"
    assert buy_row.parsed.identifier == "NVDA"


def test_transaction_category_column_not_mapped_to_security_name():
    from app.services.csv_import_studio_service import infer_studio_column_mapping

    cols = [
        "Timestamp", "Transaction Category", "Transaction Type",
        "Currency", "ISIN", "Company", "Quantity", "Unit Price", "Note",
    ]
    rows = [
        {
            "Timestamp": "2026-05-19", "Transaction Category": "trades",
            "Transaction Type": "Sell Trade", "Currency": "USD",
            "ISIN": "US9168961038", "Company": "Uranium Energy",
            "Quantity": "50", "Unit Price": "11.935", "Note": "x",
        },
        {
            "Timestamp": "2026-05-20", "Transaction Category": "trades",
            "Transaction Type": "Buy Trade", "Currency": "USD",
            "ISIN": "US67066G1040", "Company": "NVIDIA",
            "Quantity": "9", "Unit Price": "220.7", "Note": "y",
        },
    ]
    profiles = profile_columns(cols, rows)
    mapping = {s.column: s.field for s in infer_studio_column_mapping(profiles)}

    assert mapping["Transaction Category"] == "skip"
    assert mapping["Transaction Type"] == "transaction_type"
    assert mapping["Company"] == "security_name"


def test_bulk_suggestions_capped_for_large_imports():
    from app.schemas.csv_import import ImportStudioRow, StudioParsedFields
    from app.services.csv_import_studio_service import _build_bulk_suggestions

    rows: list[ImportStudioRow] = []
    for i in range(200):
        fp = f"fp_{i // 2}"
        rows.append(
            ImportStudioRow(
                row_number=i + 1,
                original={"Note": f"row-{i}", "Type": "Buy Trade"},
                parsed=StudioParsedFields(),
                row_kind="trade",
                included=True,
                fingerprint=fp,
            )
        )

    suggestions = _build_bulk_suggestions(
        rows,
        columns=["Note", "Type", "Unused A", "Unused B"],
        mapping={"Note": "note", "Type": "transaction_type", "Unused A": "skip", "Unused B": "skip"},
    )

    assert len(suggestions) <= 10
    assert not any(s.id.startswith("similar_to_") for s in suggestions)


@pytest.mark.asyncio
async def test_row_override_clears_blocking_issues():
    from datetime import date

    from app.schemas.csv_import import StudioRowOverride
    from app.services.csv_import_studio_service import build_studio_rows

    rows = [{
        "Quantity": "10",
        "Unit Price": "5.5",
        "Currency": "EUR",
        "Timestamp": "2026-01-15 12:00:00",
        "Event": "Buy Trade",
    }]
    mapping = {
        "Quantity": "quantity",
        "Unit Price": "buy_price",
        "Currency": "currency",
        "Timestamp": "trade_date",
        "Event": "transaction_type",
    }
    studio_rows = await build_studio_rows(
        rows,
        mapping,
        overrides={
            2: StudioRowOverride(identifier="AAPL"),
        },
    )
    assert studio_rows[0].parsed.identifier == "AAPL"
    assert not any(i.startswith("Missing ticker") for i in studio_rows[0].parsed.issues)


def test_row_has_blocking_issues_helper():
    from app.schemas.csv_import import ImportStudioRow, StudioParsedFields
    from app.services.csv_import_studio_service import _row_has_blocking_issues

    blocked = ImportStudioRow(
        row_number=2,
        original={},
        parsed=StudioParsedFields(issues=["Missing ticker or security name"]),
        included=True,
    )
    warned = ImportStudioRow(
        row_number=3,
        original={},
        parsed=StudioParsedFields(
            identifier="AAPL",
            quantity=1.0,
            price_per_unit=1.0,
            trade_date=__import__("datetime").date(2026, 1, 1),
            issues=["Low confidence name match (60%)"],
        ),
        included=True,
    )
    assert _row_has_blocking_issues(blocked) is True
    assert _row_has_blocking_issues(warned) is False


@pytest.mark.asyncio
async def test_analyze_import_studio_resolves_company_names(monkeypatch):
    from app.services.csv_import_studio_service import analyze_import_studio

    _patch_resolve(monkeypatch, _fake_yahoo_resolve(NAME_LOOKUP))

    result = await analyze_import_studio(SAMPLE_CSV)
    assert result.row_count == 3
    assert result.default_currency == "USD"

    trade_rows = [r for r in result.rows if r.row_kind == "trade"]
    assert len(trade_rows) == 1
    assert trade_rows[0].parsed.identifier == "AAPL"
    assert trade_rows[0].parsed.identifier_display in ("Apple Inc", "Apple Inc.")
    assert trade_rows[0].parsed.identifier_source == "resolved_name"
    assert not any("Missing ticker" in i for i in trade_rows[0].parsed.issues)

    fee_rows = [r for r in result.rows if r.row_kind == "fee"]
    assert fee_rows and fee_rows[0].included is False
    cash_rows = [r for r in result.rows if r.row_kind == "cash"]
    assert cash_rows and cash_rows[0].included is False


@pytest.mark.asyncio
async def test_build_studio_rows_reuses_scheme_cache_without_external_lookup():
    from app.services import mf_scheme_resolution as mfs
    from app.services.csv_import_studio_service import build_studio_rows

    name = "HDFC Short Term Debt Fund Direct Plan Growth"
    mfs._SCHEME_CACHE[name.lower()] = (
        "119016",
        "HDFC Short Term  Debt Fund - Growth Option - Direct Plan",
        0.99,
    )

    rows = [{
        "Date": "2024-06-01",
        "Fund": name,
        "Qty": "10",
        "Price": "25.5",
        "Currency": "INR",
    }]
    mapping = {
        "Date": "trade_date",
        "Fund": "security_name",
        "Qty": "quantity",
        "Price": "buy_price",
        "Currency": "currency",
    }
    studio_rows = await build_studio_rows(
        rows,
        mapping,
        default_module_type="mutual_fund",
        resolve_external=False,
    )
    parsed = studio_rows[0].parsed
    assert parsed.identifier == "119016"
    assert parsed.identifier_source == "resolved_scheme"
    assert not any("Missing ticker" in i for i in parsed.issues)
    assert not any("Unresolved scheme" in i for i in parsed.issues)


@pytest.mark.asyncio
async def test_preview_import_studio_resolves_identifiers(monkeypatch):
    from app.services import mf_scheme_resolution as mfs
    from app.schemas.csv_import import CsvImportStudioRequest
    from app.services.csv_import_studio_service import preview_import_studio

    name = "HDFC Short Term Debt Fund Direct Plan Growth"

    async def fake_search(query: str, *, limit: int = 12):
        if "HDFC Short Term Debt" in query:
            return [{
                "scheme_code": "119016",
                "scheme_name": "HDFC Short Term  Debt Fund - Growth Option - Direct Plan",
            }]
        return []

    monkeypatch.setattr(mfs.AmfiSchemeClient, "search_schemes", fake_search)

    body = CsvImportStudioRequest(
        mapping={
            "Date": "trade_date",
            "Fund": "security_name",
            "Qty": "quantity",
            "Price": "buy_price",
            "Currency": "currency",
        },
        rows=[{
            "Date": "2024-06-01",
            "Fund": name,
            "Qty": "10",
            "Price": "25.5",
            "Currency": "INR",
        }],
        excluded_row_numbers=[],
        hidden_columns=[],
    )
    # session/user not used by build_studio_rows path inside preview
    from app.db.session import engine
    from sqlmodel import Session

    with Session(engine) as session:
        response = await preview_import_studio(session, 1, body)
    parsed = response.studio_rows[0].parsed
    assert parsed.identifier == "119016"
    assert not any("Missing ticker" in i or "Unresolved scheme" in i for i in parsed.issues)


@pytest.mark.asyncio
async def test_preview_import_studio_does_not_call_yahoo(monkeypatch):
    from app.services import ticker_resolution as tr
    from app.services.csv_import_studio_service import build_studio_rows
    from app.services.csv_import_service import parse_csv_content

    tr._NAME_CACHE.clear()

    async def fail_resolve(*args, **kwargs):
        raise AssertionError("Yahoo resolution should not run during preview")

    _patch_resolve(monkeypatch, fail_resolve)

    _, rows = parse_csv_content(SAMPLE_CSV)
    mapping = {
        "Date": "trade_date",
        "Company": "security_name",
        "Shares": "quantity",
        "Price": "buy_price",
        "Currency": "currency",
        "Type": "transaction_type",
    }

    studio_rows = await build_studio_rows(rows, mapping, resolve_external=False)
    assert len(studio_rows) == 3
    trade = next(r for r in studio_rows if r.row_kind == "trade")
    assert trade.parsed.identifier_source == "unresolved_name"


@pytest.mark.asyncio
async def test_mutual_fund_purchase_and_redeem_transaction_types():
    from app.services.csv_import_studio_service import build_studio_rows

    rows = [
        {
            "Date": "2024-06-01",
            "Fund": "HDFC Short Term Debt Fund Direct Plan Growth",
            "Type": "PURCHASE",
            "Qty": "10",
            "Price": "25.5",
            "Currency": "INR",
        },
        {
            "Date": "2024-08-01",
            "Fund": "HDFC Short Term Debt Fund Direct Plan Growth",
            "Type": "REDEEM",
            "Qty": "2",
            "Price": "26.1",
            "Currency": "INR",
        },
    ]
    mapping = {
        "Date": "trade_date",
        "Fund": "security_name",
        "Type": "transaction_type",
        "Qty": "quantity",
        "Price": "buy_price",
        "Currency": "currency",
    }
    studio_rows = await build_studio_rows(
        rows,
        mapping,
        default_module_type="mutual_fund",
        resolve_external=False,
    )
    assert studio_rows[0].parsed.transaction_type == "buy"
    assert studio_rows[1].parsed.transaction_type == "sell"


@pytest.mark.asyncio
async def test_resolve_import_friendly_name_from_ticker_only_at_commit(monkeypatch):
    from app.services.csv_import_service import _resolve_import_friendly_name
    from app.services.registry import registry

    module = registry.get_module("stock")

    async def fake_display_name(metadata):
        assert metadata.get("ticker") == "AAPL"
        return "Apple Inc."

    monkeypatch.setattr(module, "get_display_name", fake_display_name)

    name = await _resolve_import_friendly_name(
        module,
        "stock",
        {"ticker": "AAPL", "quantity": 1.0, "buy_price": 100.0},
        "AAPL",
        resolved_name="AAPL",
    )
    assert name == "Apple Inc."


@pytest.mark.asyncio
async def test_resolve_import_friendly_name_keeps_preview_name(monkeypatch):
    from app.services.csv_import_service import _resolve_import_friendly_name
    from app.services.registry import registry

    module = registry.get_module("stock")

    async def fail_display_name(metadata):
        raise AssertionError("should not call Yahoo when preview already has a name")

    monkeypatch.setattr(module, "get_display_name", fail_display_name)

    name = await _resolve_import_friendly_name(
        module,
        "stock",
        {"ticker": "AAPL", "quantity": 1.0, "buy_price": 100.0},
        "AAPL",
        resolved_name="Apple Inc.",
    )
    assert name == "Apple Inc."
