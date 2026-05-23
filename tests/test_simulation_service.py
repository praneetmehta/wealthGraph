from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from app.models.models import Asset, Transaction, User
from app.services.simulation_service import SimulationService


@pytest.mark.asyncio
async def test_simulation_buy_only_benchmark_accumulates(session):
    user = User(username="sim_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    stock = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="AAPL",
        currency="USD",
        asset_metadata={"ticker": "AAPL", "quantity": 10},
    )
    session.add(stock)
    session.commit()
    session.refresh(stock)

    session.add(
        Transaction(
            asset_id=stock.id,
            transaction_type="buy",
            quantity=10,
            price_per_unit=100.0,
            currency="USD",
            timestamp=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )
    )
    session.add(
        Transaction(
            asset_id=stock.id,
            transaction_type="sell",
            quantity=5,
            price_per_unit=120.0,
            currency="USD",
            timestamp=datetime(2024, 6, 1, tzinfo=timezone.utc),
        )
    )
    session.commit()

    async def fake_bench_price(symbol: str, on_date):
        return 400.0

    async def fake_live(symbol: str):
        return 400.0

    with patch(
        "app.services.simulation_service.get_benchmark_close_on_or_before",
        new=AsyncMock(side_effect=fake_bench_price),
    ), patch(
        "app.services.simulation_service.get_benchmark_latest_close",
        new=AsyncMock(side_effect=fake_live),
    ), patch.object(
        SimulationService,
        "_portfolio_live",
        new=AsyncMock(return_value=500.0),
    ):
        service = SimulationService(session=session, target_currency="USD")
        result = await service.run(user.id, benchmark_id="sp500")

    assert result.method == "buy_only_hold"
    assert len(result.events) == 2
    assert result.summary.total_buys == 1000.0

    buy_event = result.events[0]
    sell_event = result.events[1]
    assert buy_event.event_type == "buy"
    assert buy_event.benchmark_buy_amount == 1000.0
    assert buy_event.trade_count == 1
    assert sell_event.event_type == "sell"
    assert sell_event.benchmark_buy_amount is None
    assert sell_event.benchmark_value >= buy_event.benchmark_value
    # 5 shares @ 120 MTM + 600 cash from sell proceeds
    assert sell_event.portfolio_value == pytest.approx(1200.0)


@pytest.mark.asyncio
async def test_simulation_sell_proceeds_stay_in_portfolio(session):
    """Half sell at 2x: portfolio should match benchmark when prices move identically."""
    user = User(username="sim_sell_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    stock = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="TEST",
        currency="USD",
        asset_metadata={"ticker": "TEST", "quantity": 10},
    )
    session.add(stock)
    session.commit()
    session.refresh(stock)

    session.add(
        Transaction(
            asset_id=stock.id,
            transaction_type="buy",
            quantity=10,
            price_per_unit=1.0,
            currency="USD",
            timestamp=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )
    )
    session.add(
        Transaction(
            asset_id=stock.id,
            transaction_type="sell",
            quantity=5,
            price_per_unit=2.0,
            currency="USD",
            timestamp=datetime(2024, 6, 1, tzinfo=timezone.utc),
        )
    )
    session.commit()

    async def fake_bench_price(symbol: str, on_date):
        if on_date <= datetime(2024, 1, 15).date():
            return 1.0
        return 2.0

    async def fake_live(symbol: str):
        return 2.0

    with patch(
        "app.services.simulation_service.get_benchmark_close_on_or_before",
        new=AsyncMock(side_effect=fake_bench_price),
    ), patch(
        "app.services.simulation_service.get_benchmark_latest_close",
        new=AsyncMock(side_effect=fake_live),
    ), patch.object(
        SimulationService,
        "_portfolio_live",
        new=AsyncMock(return_value=10.0),
    ):
        service = SimulationService(session=session, target_currency="USD")
        result = await service.run(user.id, benchmark_id="sp500")

    buy_event = result.events[0]
    sell_event = result.events[1]

    assert buy_event.portfolio_value == pytest.approx(10.0)
    assert buy_event.benchmark_value == pytest.approx(10.0)
    assert sell_event.portfolio_value == pytest.approx(20.0)
    assert sell_event.benchmark_value == pytest.approx(20.0)
    assert result.summary.portfolio_final == pytest.approx(20.0)
    assert result.summary.benchmark_final == pytest.approx(20.0)
    assert result.summary.alpha_pct == pytest.approx(0.0)


@pytest.mark.asyncio
async def test_simulation_groups_same_day_buys_for_benchmark(session):
    user = User(username="sim_group_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    aapl = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="AAPL",
        currency="USD",
        asset_metadata={"ticker": "AAPL", "quantity": 10},
    )
    btc = Asset(
        user_id=user.id,
        module_type="crypto",
        friendly_name="BTC",
        currency="USD",
        asset_metadata={"symbol": "BTC", "quantity": 1},
    )
    session.add(aapl)
    session.add(btc)
    session.commit()
    session.refresh(aapl)
    session.refresh(btc)

    day = datetime(2024, 3, 10, tzinfo=timezone.utc)
    session.add(
        Transaction(
            asset_id=aapl.id,
            transaction_type="buy",
            quantity=1,
            price_per_unit=100.0,
            currency="USD",
            timestamp=day.replace(hour=9),
        )
    )
    session.add(
        Transaction(
            asset_id=btc.id,
            transaction_type="buy",
            quantity=1,
            price_per_unit=200.0,
            currency="USD",
            timestamp=day.replace(hour=15),
        )
    )
    session.commit()

    async def fake_bench_price(symbol: str, on_date):
        return 100.0

    async def fake_live(symbol: str):
        return 100.0

    with patch(
        "app.services.simulation_service.get_benchmark_close_on_or_before",
        new=AsyncMock(side_effect=fake_bench_price),
    ), patch(
        "app.services.simulation_service.get_benchmark_latest_close",
        new=AsyncMock(side_effect=fake_live),
    ), patch.object(
        SimulationService,
        "_portfolio_live",
        new=AsyncMock(return_value=300.0),
    ):
        service = SimulationService(session=session, target_currency="USD")
        result = await service.run(user.id, benchmark_id="sp500")

    assert len(result.events) == 1
    event = result.events[0]
    assert event.trade_count == 2
    assert event.event_type == "buy"
    assert event.buy_notional == 300.0
    assert event.benchmark_buy_amount == 300.0
    assert event.asset_name == "AAPL, BTC"
    assert len(result.series) == 2  # one day point + today


@pytest.mark.asyncio
async def test_different_benchmarks_produce_different_finals(session):
    user = User(username="sim_bench_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    stock = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="AAPL",
        currency="USD",
        asset_metadata={"ticker": "AAPL", "quantity": 10},
    )
    session.add(stock)
    session.commit()
    session.refresh(stock)

    session.add(
        Transaction(
            asset_id=stock.id,
            transaction_type="buy",
            quantity=10,
            price_per_unit=100.0,
            currency="USD",
            timestamp=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )
    )
    session.commit()

    entry_prices = {"SPY": 400.0, "BTC-USD": 40_000.0, "GLD": 180.0}
    latest_prices = {"SPY": 480.0, "BTC-USD": 55_000.0, "GLD": 210.0}

    async def fake_bench_price(symbol: str, on_date):
        return entry_prices.get(symbol, 0.0)

    async def fake_latest(symbol: str):
        return latest_prices.get(symbol, 0.0)

    finals = {}
    with patch(
        "app.services.simulation_service.get_benchmark_close_on_or_before",
        new=AsyncMock(side_effect=fake_bench_price),
    ), patch(
        "app.services.simulation_service.get_benchmark_latest_close",
        new=AsyncMock(side_effect=fake_latest),
    ), patch.object(
        SimulationService,
        "_portfolio_live",
        new=AsyncMock(return_value=1200.0),
    ):
        service = SimulationService(session=session, target_currency="USD")
        for benchmark_id in ("sp500", "btc", "gold"):
            result = await service.run(user.id, benchmark_id=benchmark_id)
            finals[benchmark_id] = result.summary.benchmark_final

    assert len(set(finals.values())) == 3
    assert finals["sp500"] == pytest.approx(1200.0)  # 1000 * (480/400)
    assert finals["btc"] == pytest.approx(1375.0)    # 1000 * (55000/40000)
    assert finals["gold"] == pytest.approx(1166.67, rel=1e-2)


@pytest.mark.asyncio
async def test_simulation_empty_when_no_market_assets(session):
    user = User(username="sim_empty", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    session.add(
        Asset(
            user_id=user.id,
            module_type="manual",
            friendly_name="Cash",
            asset_metadata={"value": 500.0},
        )
    )
    session.commit()

    service = SimulationService(session=session, target_currency="USD")
    result = await service.run(user.id)

    assert result.events == []
    assert result.series == []
    assert result.summary.event_count == 0
