import pytest
from datetime import date, datetime, timezone

from app.services.csv_import_service import (
    analyze_csv,
    infer_column_mapping,
    parse_csv_content,
    profile_columns,
    _parse_date,
    _normalize_module_type,
)
from app.services.import_batch_service import undo_import_batch
from app.services.transaction_fx import build_transaction_row
from app.services.transaction_import_hash import compute_transaction_import_hash


SAMPLE_CSV = b"""Date,Symbol,Shares,Price,Currency,Type
2024-01-15,AAPL,10,150.25,USD,Buy
2024-02-20,MSFT,5,380.00,USD,Buy
2024-03-10,bitcoin,0.5,42000,USD,Buy
"""


def test_parse_csv_content():
    columns, rows = parse_csv_content(SAMPLE_CSV)
    assert columns == ["Date", "Symbol", "Shares", "Price", "Currency", "Type"]
    assert len(rows) == 3
    assert rows[0]["Symbol"] == "AAPL"


def test_infer_column_mapping_detects_core_fields():
    columns, rows = parse_csv_content(SAMPLE_CSV)
    profiles = profile_columns(columns, rows)
    suggestions = infer_column_mapping(profiles)
    by_col = {s.column: s.field for s in suggestions}
    assert by_col["Date"] == "trade_date"
    assert by_col["Symbol"] == "ticker"
    assert by_col["Shares"] == "quantity"
    assert by_col["Price"] == "buy_price"
    assert by_col["Currency"] == "currency"


def test_analyze_csv_returns_warnings_and_rows():
    result = analyze_csv(SAMPLE_CSV)
    assert result.row_count == 3
    assert len(result.suggested_mapping) >= 5
    assert any(s.field == "trade_date" for s in result.suggested_mapping)


def test_parse_date_formats():
    assert _parse_date("2024-01-15") == date(2024, 1, 15)
    assert _parse_date("01/15/2024") == date(2024, 1, 15)
    assert _parse_date("15/01/2024") == date(2024, 1, 15)


def test_normalize_module_type_aliases():
    assert _normalize_module_type("ETF") == "etf"
    assert _normalize_module_type("Cryptocurrency") == "crypto"
    assert _normalize_module_type("Mutual Fund") == "mutual_fund"


def test_compute_transaction_import_hash_stable():
    h1 = compute_transaction_import_hash(
        module_type="stock",
        identifier="AAPL",
        transaction_type="buy",
        quantity=10.0,
        price_per_unit=150.25,
        currency="USD",
        trade_date=date(2024, 1, 15),
        note="Order 1",
    )
    h2 = compute_transaction_import_hash(
        module_type="stock",
        identifier="aapl",
        transaction_type="buy",
        quantity=10.0,
        price_per_unit=150.25,
        currency="usd",
        trade_date=date(2024, 1, 15),
        note="Order 1",
    )
    h3 = compute_transaction_import_hash(
        module_type="stock",
        identifier="AAPL",
        transaction_type="buy",
        quantity=11.0,
        price_per_unit=150.25,
        currency="USD",
        trade_date=date(2024, 1, 15),
        note="Order 1",
    )
    assert h1 == h2
    assert h1 != h3


def test_compute_transaction_import_hash_distinguishes_partial_fills():
    trade_day = date(2026, 5, 19)
    ts1 = datetime(2026, 5, 19, 16, 57, 37, 194000, tzinfo=timezone.utc)
    ts2 = datetime(2026, 5, 19, 16, 57, 37, 228000, tzinfo=timezone.utc)
    common = dict(
        module_type="stock",
        identifier="UEC",
        transaction_type="sell",
        quantity=50.0,
        price_per_unit=11.935,
        currency="USD",
        trade_date=trade_day,
    )
    h1 = compute_transaction_import_hash(**common, trade_timestamp=ts1)
    h2 = compute_transaction_import_hash(**common, trade_timestamp=ts2)
    h_date_only = compute_transaction_import_hash(**common)
    assert h1 != h2
    assert h1 != h_date_only
    assert h2 != h_date_only


def test_partial_fills_in_same_import_are_not_deduped():
    from app.schemas.csv_import import CsvImportPreviewRow
    from app.services.csv_import_service import _apply_dedup_to_preview

    ts1 = datetime(2026, 5, 19, 16, 57, 37, 194000, tzinfo=timezone.utc)
    ts2 = datetime(2026, 5, 19, 16, 57, 37, 228000, tzinfo=timezone.utc)
    base = dict(
        module_type="stock",
        transaction_type="sell",
        identifier="UEC",
        friendly_name="Uranium Energy",
        quantity=50.0,
        price_per_unit=11.935,
        currency="USD",
        trade_date=date(2026, 5, 19),
        action="transaction_added",
    )
    preview = [
        CsvImportPreviewRow(row_number=2, trade_timestamp=ts1, **base),
        CsvImportPreviewRow(row_number=3, trade_timestamp=ts2, **base),
    ]
    _apply_dedup_to_preview(preview, set())
    assert preview[0].action == "transaction_added"
    assert preview[1].action == "transaction_added"


def test_identical_split_fills_in_same_import_are_not_deduped():
    """Brokers split one order into multiple identical fill lines — all should import."""
    from app.schemas.csv_import import CsvImportPreviewRow
    from app.services.csv_import_service import _apply_dedup_to_preview

    base = dict(
        module_type="stock",
        transaction_type="sell",
        identifier="RAYMOND.NS",
        friendly_name="Raymond",
        quantity=4.0,
        price_per_unit=354.649994,
        currency="INR",
        trade_date=date(2021, 3, 17),
        note="1300000014754476",
        action="transaction_added",
    )
    preview = [
        CsvImportPreviewRow(row_number=607, **base),
        CsvImportPreviewRow(row_number=608, **base),
        CsvImportPreviewRow(
            row_number=609,
            **{**base, "quantity": 9.0},
        ),
    ]
    _apply_dedup_to_preview(preview, set())
    assert preview[0].action == "transaction_added"
    assert preview[1].action == "transaction_added"
    assert preview[2].action == "transaction_added"


def test_dedup_only_skips_rows_already_in_portfolio():
    from app.schemas.csv_import import CsvImportPreviewRow
    from app.services.csv_import_service import _apply_dedup_to_preview, _hash_for_preview_row

    row = CsvImportPreviewRow(
        row_number=2,
        module_type="stock",
        transaction_type="buy",
        identifier="AAPL",
        friendly_name="Apple",
        quantity=1.0,
        price_per_unit=150.0,
        currency="USD",
        trade_date=date(2024, 1, 1),
        action="transaction_added",
    )
    existing = {_hash_for_preview_row(row)}
    _apply_dedup_to_preview([row], existing)
    assert row.action == "duplicate_skipped"
    assert "prior import" in (row.warning or "")


@pytest.mark.asyncio
async def test_build_transaction_row_sets_timestamp_from_trade_date():
    tx = await build_transaction_row(
        asset_id=1,
        transaction_type="buy",
        quantity=1.0,
        purchase_price=100.0,
        purchase_currency="USD",
        native_currency="USD",
        trade_date=date(2023, 6, 1),
    )
    assert tx.timestamp.year == 2023
    assert tx.timestamp.month == 6
    assert tx.timestamp.day == 1


@pytest.mark.asyncio
async def test_csv_import_preview_and_commit(session):
    from app.services.csv_import_service import build_preview_rows, commit_import

    from app.models.models import User

    user = User(username="csv_import_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    analyzed = analyze_csv(SAMPLE_CSV)
    mapping = {s.column: s.field for s in analyzed.suggested_mapping}

    preview = await build_preview_rows(
        session, user.id, analyzed.rows, mapping, default_module_type="stock",
    )
    assert preview.summary["asset_created"] >= 2
    assert preview.summary["error"] == 0

    result = await commit_import(
        session, user, analyzed.rows, mapping, default_module_type="stock",
    )
    assert result.created_assets >= 2
    assert result.added_transactions == 0
    assert result.batch_id is not None

    result2 = await commit_import(
        session, user, analyzed.rows, mapping, default_module_type="stock",
    )
    assert result2.duplicates_skipped >= 2
    assert result2.added_transactions == 0
    assert result2.created_assets == 0

    undone, err = await undo_import_batch(session, user, result.batch_id)
    assert err is None
    assert undone.undone is True


@pytest.mark.asyncio
async def test_annotate_import_preview_yahoo_issues_flags_missing_price(monkeypatch):
    from app.schemas.csv_import import CsvImportPreviewRow
    from app.services.csv_import_service import _annotate_import_preview_yahoo_issues

    row = CsvImportPreviewRow(
        row_number=3,
        module_type="stock",
        transaction_type="buy",
        identifier="HCLTECH",
        friendly_name="HCL Tech",
        quantity=10.0,
        price_per_unit=1500.0,
        currency="INR",
        action="asset_created",
    )

    async def fake_prefetch(*_args, **_kwargs):
        return None

    async def fake_last_price(symbol: str) -> float:
        return 0.0

    monkeypatch.setattr(
        "app.services.yfinance_client.YFinanceClient.prefetch_last_prices",
        fake_prefetch,
    )
    monkeypatch.setattr(
        "app.services.yfinance_client.YFinanceClient.get_last_price",
        fake_last_price,
    )

    errors = await _annotate_import_preview_yahoo_issues([row])

    assert row.identifier == "HCLTECH.NS"
    assert "Ticker will be saved as HCLTECH.NS" in (row.warning or "")
    assert "No Yahoo Finance price for HCLTECH.NS" in (row.warning or "")
    assert errors == []


@pytest.mark.asyncio
async def test_annotate_import_preview_yahoo_issues_rejects_invalid_ticker(monkeypatch):
    from app.schemas.csv_import import CsvImportPreviewRow
    from app.services.csv_import_service import _annotate_import_preview_yahoo_issues

    row = CsvImportPreviewRow(
        row_number=1,
        module_type="stock",
        transaction_type="buy",
        identifier="$$$",
        friendly_name="Bad",
        quantity=1.0,
        price_per_unit=1.0,
        currency="USD",
        action="asset_created",
    )

    errors = await _annotate_import_preview_yahoo_issues([row])

    assert row.action == "error"
    assert "Invalid ticker symbol" in (row.error or "")
    assert any("Row 1" in e for e in errors)


def test_newest_first_csv_processes_buys_before_sells_on_same_day():
    """Broker exports often list newest rows first — buys must run before sells."""
    from app.schemas.csv_import import CsvImportPreviewRow
    from app.services.csv_import_service import _sort_preview_rows_chronologically

    trade_day = date(2021, 3, 17)
    base = dict(
        module_type="stock",
        identifier="RAYMOND.NS",
        friendly_name="Raymond",
        price_per_unit=354.649994,
        currency="INR",
        trade_date=trade_day,
        action="transaction_added",
    )
    rows = [
        CsvImportPreviewRow(row_number=2, transaction_type="sell", quantity=4.0, **base),
        CsvImportPreviewRow(row_number=607, transaction_type="buy", quantity=30.0, **base),
    ]
    ordered = _sort_preview_rows_chronologically(rows)
    assert ordered[0].row_number == 607
    assert ordered[0].transaction_type == "buy"
    assert ordered[1].row_number == 2
    assert ordered[1].transaction_type == "sell"


@pytest.mark.asyncio
async def test_preview_validates_sell_after_buy_when_csv_is_newest_first(session):
    from types import SimpleNamespace

    from app.services.csv_import_service import preview_structured_transactions

    from app.models.models import User

    user = User(username="newest_first_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    trade_day = date(2021, 3, 17)
    txs = [
        SimpleNamespace(
            source_row=2,
            module_type="stock",
            transaction_type="sell",
            identifier="RAYMOND.NS",
            quantity=4.0,
            price_per_unit=354.649994,
            currency="INR",
            trade_date=trade_day,
            trade_timestamp=None,
            note=None,
            friendly_name="Raymond",
        ),
        SimpleNamespace(
            source_row=607,
            module_type="stock",
            transaction_type="buy",
            identifier="RAYMOND.NS",
            quantity=30.0,
            price_per_unit=354.649994,
            currency="INR",
            trade_date=trade_day,
            trade_timestamp=None,
            note=None,
            friendly_name="Raymond",
        ),
    ]

    preview = await preview_structured_transactions(session, user.id, txs)
    sell = next(r for r in preview.preview if r.row_number == 2)
    assert sell.error is None


@pytest.mark.asyncio
async def test_preview_allows_intraday_sell_before_buy_when_net_covered(session):
    from types import SimpleNamespace

    from app.services.csv_import_service import preview_structured_transactions

    from app.models.models import User

    user = User(username="intraday_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    trade_day = date(2024, 6, 3)
    txs = [
        SimpleNamespace(
            source_row=10,
            module_type="stock",
            transaction_type="sell",
            identifier="RELIANCE.NS",
            quantity=5.0,
            price_per_unit=2800.0,
            currency="INR",
            trade_date=trade_day,
            trade_timestamp=datetime(2024, 6, 3, 11, 0, tzinfo=timezone.utc),
            note=None,
            friendly_name="Reliance",
        ),
        SimpleNamespace(
            source_row=11,
            module_type="stock",
            transaction_type="buy",
            identifier="RELIANCE.NS",
            quantity=5.0,
            price_per_unit=2795.0,
            currency="INR",
            trade_date=trade_day,
            trade_timestamp=datetime(2024, 6, 3, 15, 30, tzinfo=timezone.utc),
            note=None,
            friendly_name="Reliance",
        ),
    ]

    preview = await preview_structured_transactions(session, user.id, txs)
    sell = next(r for r in preview.preview if r.row_number == 10)
    assert sell.error is None


@pytest.mark.asyncio
async def test_preview_flags_net_oversell_after_all_rows(session):
    from types import SimpleNamespace

    from app.services.csv_import_service import preview_structured_transactions

    from app.models.models import User

    user = User(username="net_oversell_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    trade_day = date(2024, 6, 3)
    txs = [
        SimpleNamespace(
            source_row=10,
            module_type="stock",
            transaction_type="sell",
            identifier="RELIANCE.NS",
            quantity=10.0,
            price_per_unit=2800.0,
            currency="INR",
            trade_date=trade_day,
            trade_timestamp=datetime(2024, 6, 3, 11, 0, tzinfo=timezone.utc),
            note=None,
            friendly_name="Reliance",
        ),
        SimpleNamespace(
            source_row=11,
            module_type="stock",
            transaction_type="buy",
            identifier="RELIANCE.NS",
            quantity=4.0,
            price_per_unit=2795.0,
            currency="INR",
            trade_date=trade_day,
            trade_timestamp=datetime(2024, 6, 3, 15, 30, tzinfo=timezone.utc),
            note=None,
            friendly_name="Reliance",
        ),
    ]

    preview = await preview_structured_transactions(session, user.id, txs)
    sell = next(r for r in preview.preview if r.row_number == 10)
    assert sell.action == "error"
    assert "Net oversell" in (sell.error or "")


def test_resolve_trade_timestamp_combines_date_and_time_column():
    from app.services.csv_import_field_mappers import resolve_trade_timestamp

    row = {"Date": "2021-03-17", "Execution Time": "14:35:22"}
    mapping = {"Date": "trade_date", "Execution Time": "skip"}
    ts = resolve_trade_timestamp(row, mapping, date(2021, 3, 17), trade_date_raw="2021-03-17")
    assert ts is not None
    assert ts.hour == 14
    assert ts.minute == 35
    assert ts.second == 22
