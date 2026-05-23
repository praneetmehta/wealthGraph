"""CSV import preview/commit with auto stock splits."""

from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from app.models.models import User
from app.schemas.csv_import import CsvImportPreviewRow
from app.services.csv_import_service import (
    commit_preview_rows,
    preview_structured_transactions,
)


def _preview_row(**kwargs) -> CsvImportPreviewRow:
    defaults = {
        "row_number": 1,
        "module_type": "stock",
        "transaction_type": "buy",
        "identifier": "AAPL",
        "friendly_name": "Apple Inc.",
        "quantity": 1.0,
        "price_per_unit": 100.0,
        "currency": "USD",
        "action": "asset_created",
        "trade_date": date(2020, 1, 15),
        "trade_timestamp": datetime(2020, 1, 15, tzinfo=timezone.utc),
    }
    defaults.update(kwargs)
    return CsvImportPreviewRow(**defaults)


@pytest.mark.asyncio
async def test_preview_uses_nse_ticker_for_inr_splits(session, monkeypatch):
    user = User(username="split_inr", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    seen: list[str] = []

    async def fake_splits(ticker: str, *, currency=None):
        seen.append(ticker)
        return []

    monkeypatch.setattr(
        "app.services.yfinance_client.YFinanceClient.get_stock_splits",
        fake_splits,
    )

    txs = [
        SimpleNamespace(
            source_row=1,
            module_type="stock",
            transaction_type="buy",
            identifier="IOC",
            quantity=10.0,
            price_per_unit=100.0,
            currency="INR",
            trade_date=date(2020, 3, 9),
            trade_timestamp=datetime(2020, 3, 9, tzinfo=timezone.utc),
            note=None,
            friendly_name="INDIAN OIL CORP LTD",
        ),
    ]

    await preview_structured_transactions(session, user.id, txs)
    assert seen == ["IOC.NS"]


@pytest.mark.asyncio
async def test_preview_allows_sell_after_virtual_split(session, monkeypatch):
    user = User(username="split_preview", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    split_day = datetime(2020, 8, 31, tzinfo=timezone.utc)

    async def fake_splits(ticker: str, *, currency=None):
        assert ticker == "AAPL"
        return [(split_day, 10.0)]

    monkeypatch.setattr(
        "app.services.yfinance_client.YFinanceClient.get_stock_splits",
        fake_splits,
    )

    txs = [
        SimpleNamespace(
            source_row=1,
            module_type="stock",
            transaction_type="buy",
            identifier="AAPL",
            quantity=1.0,
            price_per_unit=100.0,
            currency="USD",
            trade_date=date(2020, 1, 15),
            trade_timestamp=datetime(2020, 1, 15, tzinfo=timezone.utc),
            note=None,
            friendly_name="Apple Inc.",
        ),
        SimpleNamespace(
            source_row=92,
            module_type="stock",
            transaction_type="sell",
            identifier="AAPL",
            quantity=10.0,
            price_per_unit=150.0,
            currency="USD",
            trade_date=date(2021, 1, 10),
            trade_timestamp=datetime(2021, 1, 10, tzinfo=timezone.utc),
            note=None,
            friendly_name="Apple Inc.",
        ),
    ]

    preview = await preview_structured_transactions(session, user.id, txs)
    sell = next(r for r in preview.preview if r.row_number == 92)

    assert sell.error is None
    assert preview.summary["error"] == 0


@pytest.mark.asyncio
async def test_preview_flags_sell_when_split_insufficient(session, monkeypatch):
    user = User(username="split_fail", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    split_day = datetime(2020, 8, 31, tzinfo=timezone.utc)

    async def fake_splits(ticker: str, *, currency=None):
        return [(split_day, 4.0)]

    monkeypatch.setattr(
        "app.services.yfinance_client.YFinanceClient.get_stock_splits",
        fake_splits,
    )

    txs = [
        SimpleNamespace(
            source_row=1,
            module_type="stock",
            transaction_type="buy",
            identifier="AAPL",
            quantity=1.0,
            price_per_unit=100.0,
            currency="USD",
            trade_date=date(2020, 1, 15),
            trade_timestamp=datetime(2020, 1, 15, tzinfo=timezone.utc),
            note=None,
            friendly_name="Apple Inc.",
        ),
        SimpleNamespace(
            source_row=92,
            module_type="stock",
            transaction_type="sell",
            identifier="AAPL",
            quantity=10.0,
            price_per_unit=150.0,
            currency="USD",
            trade_date=date(2021, 1, 10),
            trade_timestamp=datetime(2021, 1, 10, tzinfo=timezone.utc),
            note=None,
            friendly_name="Apple Inc.",
        ),
    ]

    preview = await preview_structured_transactions(session, user.id, txs)
    sell = next(r for r in preview.preview if r.row_number == 92)

    assert sell.action == "error"
    assert "Net oversell" in (sell.error or "")


@pytest.mark.asyncio
async def test_preview_skips_splits_when_all_trades_are_after_split(session, monkeypatch):
    """Holdings snapshots dated after a split already reflect post-split quantities."""
    user = User(username="split_snapshot", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    split_day = datetime(2020, 8, 31, tzinfo=timezone.utc)
    today = date(2026, 5, 23)
    today_dt = datetime(2026, 5, 23, tzinfo=timezone.utc)

    async def fake_splits(ticker: str, *, currency=None):
        return [(split_day, 4.0)]

    monkeypatch.setattr(
        "app.services.yfinance_client.YFinanceClient.get_stock_splits",
        fake_splits,
    )

    txs = [
        SimpleNamespace(
            source_row=1,
            module_type="stock",
            transaction_type="buy",
            identifier="AAPL",
            quantity=100.0,
            price_per_unit=150.0,
            currency="USD",
            trade_date=today,
            trade_timestamp=today_dt,
            note=None,
            friendly_name="Apple Inc.",
        ),
        SimpleNamespace(
            source_row=2,
            module_type="stock",
            transaction_type="sell",
            identifier="AAPL",
            quantity=40.0,
            price_per_unit=160.0,
            currency="USD",
            trade_date=today,
            trade_timestamp=today_dt,
            note=None,
            friendly_name="Apple Inc.",
        ),
    ]

    preview = await preview_structured_transactions(session, user.id, txs)
    buy = next(r for r in preview.preview if r.row_number == 1)
    sell = next(r for r in preview.preview if r.row_number == 2)

    assert buy.warning is None or "Auto stock split" not in buy.warning
    assert sell.error is None
    assert sell.warning is None or "Auto stock split" not in (sell.warning or "")
    assert preview.summary["error"] == 0


@pytest.mark.asyncio
async def test_commit_applies_splits_before_each_row(session, monkeypatch):
    user = User(username="split_commit", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    split_calls: list[int] = []
    persist_calls: list[int] = []

    async def fake_apply(session, user_id, asset_id, as_of, *, source="auto"):
        split_calls.append(asset_id or 0)
        return []

    async def fake_persist(session, user_id, row, *, import_hash):
        persist_calls.append(row.row_number)
        if row.row_number == 1:
            return "asset_created", 42, 1
        return "transaction_added", 42, 2

    async def fake_auto_apply(session, user_id, *, source="auto"):
        return SimpleNamespace(applied=0, skipped=0, actions=[])

    monkeypatch.setattr(
        "app.services.corporate_action_service.apply_yahoo_splits_for_asset_up_to",
        fake_apply,
    )
    monkeypatch.setattr(
        "app.services.corporate_action_service.auto_apply_splits_for_user",
        fake_auto_apply,
    )
    monkeypatch.setattr("app.services.csv_import_service._persist_row", fake_persist)
    monkeypatch.setattr(
        "app.services.snapshot_rebuild_jobs.schedule_snapshot_rebuild_after_import",
        lambda user_id: None,
    )

    preview_response = SimpleNamespace(
        preview=[
            _preview_row(row_number=1, transaction_type="buy", quantity=1.0),
            _preview_row(
                row_number=92,
                transaction_type="sell",
                quantity=10.0,
                action="transaction_added",
                existing_asset_id=42,
                trade_date=date(2021, 1, 10),
                trade_timestamp=datetime(2021, 1, 10, tzinfo=timezone.utc),
            ),
        ],
        errors=[],
    )

    result = await commit_preview_rows(session, user, preview_response, source="test")
    assert result.errors == []
    assert split_calls == [42]
    assert persist_calls == [1, 92]
    assert split_calls[0] == 42 and persist_calls.index(92) > persist_calls.index(1)
