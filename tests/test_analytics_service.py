from datetime import datetime, timezone

import pytest
from sqlmodel import select

from app.models.models import Asset, SnapshotDetail, Transaction, User
from app.services.analytics_service import AnalyticsService
from app.services.snapshot_service import SnapshotService


@pytest.mark.asyncio
async def test_get_pnl_with_manual_asset_and_realised_gain(session):
    user = User(username="analytics_pnl_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    manual_asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Cash",
        asset_metadata={"value": 1000.0},
    )
    savings_asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Savings",
        asset_metadata={"value": 500.0},
    )
    session.add(manual_asset)
    session.add(savings_asset)
    session.commit()
    session.refresh(savings_asset)

    session.add(
        Transaction(
            asset_id=savings_asset.id,
            transaction_type="sell",
            quantity=1.0,
            price_per_unit=150.0,
            currency="USD",
            realised_pnl=100.0,
        )
    )
    session.commit()

    service = AnalyticsService(session=session)
    result = await service.get_pnl(user.id)

    assert result.currency == "USD"
    assert len(result.assets) == 2
    assert result.total_current_value == 1500.0
    assert result.total_realised_gain == 100.0
    assert result.total_unrealised_gain == 0.0


@pytest.mark.asyncio
async def test_get_allocation_history_groups_snapshot_details(session):
    user = User(username="analytics_alloc_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    manual_asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Cash",
        asset_metadata={"value": 800.0},
    )
    liability_asset = Asset(
        user_id=user.id,
        module_type="liability",
        friendly_name="Debt",
        asset_metadata={"name": "Debt", "amount": 200.0},
    )
    session.add(manual_asset)
    session.add(liability_asset)
    session.commit()

    snapshot_service = SnapshotService(session=session)
    await snapshot_service.create_snapshot(user.id)

    service = AnalyticsService(session=session)
    result = await service.get_allocation_history(user.id)

    assert result.count == 1
    point = result.data[0]
    assert point.total_value == pytest.approx(600.0)
    assert point.gross_assets == pytest.approx(800.0)
    assert point.total_liabilities == pytest.approx(200.0)
    assert point.liability_ratio_pct == pytest.approx(25.0)
    assert point.categories["manual"] == pytest.approx(100.0)
    assert "liability" not in point.categories


@pytest.mark.asyncio
async def test_get_cashflow_buckets_transactions_by_month(session):
    user = User(username="analytics_flow_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="AAPL",
        identifier_key="stock:AAPL",
        asset_metadata={"ticker": "AAPL", "quantity": 10.0, "buy_price": 100.0},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    session.add(
        Transaction(
            asset_id=asset.id,
            transaction_type="buy",
            quantity=5.0,
            price_per_unit=100.0,
            currency="USD",
            timestamp=datetime(2026, 1, 15, tzinfo=timezone.utc),
        )
    )
    session.add(
        Transaction(
            asset_id=asset.id,
            transaction_type="sell",
            quantity=2.0,
            price_per_unit=150.0,
            currency="USD",
            realised_pnl=100.0,
            timestamp=datetime(2026, 2, 10, tzinfo=timezone.utc),
        )
    )
    session.commit()

    service = AnalyticsService(session=session)
    result = await service.get_cashflow(user.id, months=12)

    assert result.total_invested == 500.0
    assert result.total_realised == 300.0
    assert result.total_realised_pnl == 100.0
    assert [row.month for row in result.months] == ["2026-01", "2026-02"]
    assert result.months[0].net_flow == 500.0
    assert result.months[1].net_flow == -300.0
    assert result.current_unrealised_gain is not None
    assert result.current_realised_gain == 100.0
    assert result.months_window == 12


@pytest.mark.asyncio
async def test_get_cashflow_current_metrics_match_wealth_rollups(session):
    user = User(username="analytics_cashflow_debt", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    session.add(
        Asset(
            user_id=user.id,
            module_type="manual",
            friendly_name="Cash",
            asset_metadata={"value": 50000.0},
        )
    )
    session.add(
        Asset(
            user_id=user.id,
            module_type="liability",
            friendly_name="Loan",
            asset_metadata={"name": "Loan", "amount": 45360.0},
        )
    )
    session.commit()

    service = AnalyticsService(session=session)
    pnl = await service.get_pnl(user.id)
    cashflow = await service.get_cashflow(user.id, months=12)

    assert cashflow.current_net_worth == pytest.approx(pnl.total_current_value)
    assert cashflow.current_investment_cost_basis == pytest.approx(pnl.investment_cost_basis)
    assert cashflow.current_investment_gain == pytest.approx(pnl.investment_gain)
    assert cashflow.current_investment_unrealised_gain == pytest.approx(0.0)
    assert cashflow.current_total_liabilities == pytest.approx(45360.0)
    assert cashflow.current_unrealised_gain == pytest.approx(0.0)


@pytest.mark.asyncio
async def test_get_pnl_excludes_debt_from_investment_metrics(session):
    user = User(username="analytics_debt_roi", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    session.add(
        Asset(
            user_id=user.id,
            module_type="manual",
            friendly_name="Cash",
            asset_metadata={"value": 50000.0},
        )
    )
    session.add(
        Asset(
            user_id=user.id,
            module_type="liability",
            friendly_name="Loan",
            asset_metadata={"name": "Loan", "amount": 45360.0},
        )
    )
    session.commit()

    service = AnalyticsService(session=session)
    result = await service.get_pnl(user.id)

    assert result.total_current_value == pytest.approx(4640.0)
    assert result.gross_assets == pytest.approx(50000.0)
    assert result.total_liabilities == pytest.approx(45360.0)
    assert result.investment_cost_basis == pytest.approx(50000.0)
    assert result.investment_gain == pytest.approx(0.0)
    assert result.investment_unrealised_gain == pytest.approx(0.0)
    assert result.investment_realised_gain == pytest.approx(0.0)
    assert result.investment_return_pct == pytest.approx(0.0)
    assert result.total_invested == pytest.approx(95360.0)


@pytest.mark.asyncio
async def test_get_summary_computes_drawdown_and_diversification(session):
    user = User(username="analytics_summary_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    session.add(
        Asset(
            user_id=user.id,
            module_type="manual",
            friendly_name="Cash",
            asset_metadata={"value": 1000.0},
        )
    )
    session.add(
        Asset(
            user_id=user.id,
            module_type="manual",
            friendly_name="Savings",
            asset_metadata={"value": 500.0},
        )
    )
    session.commit()

    snapshot_service = SnapshotService(session=session)
    await snapshot_service.create_snapshot(user.id)

    service = AnalyticsService(session=session)
    result = await service.get_summary(user.id)

    assert result.net_worth == pytest.approx(1500.0)
    assert result.snapshot_count == 1
    assert result.diversification_score == 0
    assert result.period_return_pct is None
    assert result.max_drawdown_pct is None


@pytest.mark.asyncio
async def test_get_summary_with_multiple_snapshots(session):
    user = User(username="analytics_summary_multi", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Cash",
        asset_metadata={"value": 1000.0},
    )
    session.add(asset)
    session.commit()

    snapshot_service = SnapshotService(session=session)
    first = await snapshot_service.create_snapshot(user.id)
    asset.asset_metadata = {"value": 1200.0}
    session.add(asset)
    session.commit()
    second = await snapshot_service.create_snapshot(user.id)

    assert first.total_value == pytest.approx(1000.0)
    assert second.total_value == pytest.approx(1200.0)

    service = AnalyticsService(session=session)
    result = await service.get_summary(user.id)

    assert result.snapshot_count == 2
    assert result.period_return_pct == pytest.approx(20.0)
    assert result.max_drawdown_pct == pytest.approx(0.0)
    assert result.volatility_pct is None

    details = session.exec(select(SnapshotDetail)).all()
    assert len(details) == 2
