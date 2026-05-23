"""Replay market transactions and compare to a passive benchmark (buy-only hold)."""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Dict, List, Literal, Optional, Tuple

from sqlmodel import Session, select

from app.constants.asset_taxonomy import MARKET_MODULE_TYPES
from app.models.models import Asset, Transaction
from app.services.benchmark_price import (
    get_benchmark_close_on_or_before,
    get_benchmark_config,
    get_benchmark_latest_close,
    tx_effective_date,
)
from app.services.currency_conversion import CurrencyConversionService
from app.modules.yfinance_quote import valuation_metadata
from app.schemas.simulation import (
    SimulationBenchmarkInfo,
    SimulationEventPoint,
    SimulationResponse,
    SimulationSeriesPoint,
    SimulationSummary,
)

logger = logging.getLogger(__name__)


class SimulationService:
    """
    Replays stock/crypto transactions chronologically, grouped by calendar day.

    Portfolio line: mark-to-market of remaining holdings plus cash from sells
    (full economic value — proceeds are not discarded on exit).
    Benchmark line: one lump-sum buy per day equal to total portfolio buys that day;
    all benchmark value stays mark-to-market (no mirrored sells).
    """

    def __init__(self, session: Session, target_currency: str):
        self.session = session
        self.target_currency = target_currency.upper()
        self.fx = CurrencyConversionService()

    async def run(self, user_id: int, benchmark_id: str = "sp500") -> SimulationResponse:
        cfg = get_benchmark_config(benchmark_id)
        symbol = cfg["symbol"]

        rows = self._load_market_transactions(user_id)
        if not rows:
            return SimulationResponse(
                currency=self.target_currency,
                benchmark=SimulationBenchmarkInfo(**cfg),
                method="buy_only_hold",
                scope=",".join(sorted(MARKET_MODULE_TYPES)),
                events=[],
                series=[],
                summary=SimulationSummary(
                    portfolio_final=0.0,
                    benchmark_final=0.0,
                    portfolio_return_pct=0.0,
                    benchmark_return_pct=0.0,
                    alpha_pct=0.0,
                    total_buys=0.0,
                    event_count=0,
                ),
            )

        positions: Dict[int, Dict] = {}
        last_marks: Dict[int, float] = {}
        benchmark_units = 0.0
        total_buys = 0.0
        cash_balance = 0.0
        events: List[SimulationEventPoint] = []
        series: List[SimulationSeriesPoint] = []

        asset_map = {asset.id: asset for _, asset in rows}
        day_groups = self._group_rows_by_date(rows)

        for day, day_rows in day_groups:
            day_buy_total = 0.0
            day_buy_total_usd = 0.0
            day_sell_total = 0.0
            buy_count = 0
            sell_count = 0
            asset_names: List[str] = []
            module_types: List[str] = []
            last_ts: Optional[datetime] = None
            primary_asset_id = 0

            for tx, asset in day_rows:
                qty = float(tx.quantity)
                price = float(tx.price_per_unit)
                notional = await self._tx_notional_display(tx)
                notional_usd = await self._tx_notional_usd(tx)
                asset_names.append(asset.friendly_name)
                module_types.append(asset.module_type)
                last_ts = tx.timestamp
                if primary_asset_id == 0:
                    primary_asset_id = asset.id

                if tx.transaction_type == "buy":
                    positions[asset.id] = positions.get(asset.id, {"qty": 0.0, "cost_basis": 0.0})
                    positions[asset.id]["qty"] += qty
                    positions[asset.id]["cost_basis"] += notional
                    day_buy_total += notional
                    day_buy_total_usd += notional_usd
                    total_buys += notional
                    buy_count += 1
                elif tx.transaction_type == "sell":
                    pos = positions.get(asset.id, {"qty": 0.0, "cost_basis": 0.0})
                    held_qty = float(pos.get("qty", 0.0))
                    sold_qty = min(qty, held_qty) if held_qty > 0 else 0.0
                    if sold_qty > 0 and held_qty > 0:
                        cost_basis = float(pos.get("cost_basis", 0.0))
                        cost_removed = cost_basis * (sold_qty / held_qty)
                        pos["cost_basis"] = max(0.0, cost_basis - cost_removed)
                        pos["qty"] = max(0.0, held_qty - sold_qty)
                        cash_balance += notional
                    positions[asset.id] = pos
                    day_sell_total += notional
                    sell_count += 1
                else:
                    continue

                last_marks[asset.id] = price

            if buy_count == 0 and sell_count == 0:
                continue

            if day_buy_total_usd > 0:
                bench_price = await get_benchmark_close_on_or_before(symbol, day)
                if bench_price > 0:
                    benchmark_units += day_buy_total_usd / bench_price

            holdings_value = await self._portfolio_mtm(positions, last_marks, asset_map)
            portfolio_value = holdings_value + cash_balance
            bench_mark = await get_benchmark_close_on_or_before(symbol, day)
            benchmark_value = await self._benchmark_value_display(benchmark_units, bench_mark)

            event_type = self._day_event_type(buy_count, sell_count)
            ts = (last_ts or datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)).isoformat()

            events.append(
                SimulationEventPoint(
                    timestamp=ts,
                    event_type=event_type,
                    asset_id=primary_asset_id if len(day_rows) == 1 else 0,
                    asset_name=self._day_asset_label(asset_names, len(day_rows)),
                    module_type=module_types[0] if len(set(module_types)) == 1 else "mixed",
                    notional=round(
                        day_buy_total if event_type == "buy" else day_sell_total if event_type == "sell" else day_buy_total,
                        2,
                    ),
                    buy_notional=round(day_buy_total, 2),
                    sell_notional=round(day_sell_total, 2),
                    trade_count=len(day_rows),
                    portfolio_value=round(portfolio_value, 2),
                    benchmark_value=round(benchmark_value, 2),
                    benchmark_buy_amount=round(day_buy_total, 2) if day_buy_total > 0 else None,
                )
            )
            series.append(
                SimulationSeriesPoint(
                    timestamp=ts,
                    portfolio_value=round(portfolio_value, 2),
                    benchmark_value=round(benchmark_value, 2),
                )
            )

        portfolio_final = await self._portfolio_live(user_id, rows) + cash_balance
        bench_final_price = await get_benchmark_latest_close(symbol)
        benchmark_final = await self._benchmark_value_display(benchmark_units, bench_final_price)

        now = datetime.now(timezone.utc).isoformat()
        if series:
            series.append(
                SimulationSeriesPoint(
                    timestamp=now,
                    portfolio_value=round(portfolio_final, 2),
                    benchmark_value=round(benchmark_final, 2),
                )
            )

        base = total_buys or 1.0
        portfolio_return = ((portfolio_final - total_buys) / base * 100) if total_buys > 0 else 0.0
        benchmark_return = ((benchmark_final - total_buys) / base * 100) if total_buys > 0 else 0.0

        return SimulationResponse(
            currency=self.target_currency,
            benchmark=SimulationBenchmarkInfo(**cfg),
            method="buy_only_hold",
            scope=",".join(sorted(MARKET_MODULE_TYPES)),
            events=events,
            series=series,
            summary=SimulationSummary(
                portfolio_final=round(portfolio_final, 2),
                benchmark_final=round(benchmark_final, 2),
                portfolio_return_pct=round(portfolio_return, 2),
                benchmark_return_pct=round(benchmark_return, 2),
                alpha_pct=round(portfolio_return - benchmark_return, 2),
                total_buys=round(total_buys, 2),
                event_count=len(events),
            ),
        )

    def _group_rows_by_date(
        self, rows: List[Tuple[Transaction, Asset]]
    ) -> List[Tuple[date, List[Tuple[Transaction, Asset]]]]:
        grouped: Dict[date, List[Tuple[Transaction, Asset]]] = defaultdict(list)
        for tx, asset in rows:
            grouped[tx_effective_date(tx.timestamp, tx.fx_date)].append((tx, asset))
        return sorted(grouped.items(), key=lambda item: item[0])

    @staticmethod
    def _day_event_type(buy_count: int, sell_count: int) -> Literal["buy", "sell", "mixed"]:
        if buy_count > 0 and sell_count > 0:
            return "mixed"
        if buy_count > 0:
            return "buy"
        return "sell"

    @staticmethod
    def _day_asset_label(names: List[str], trade_count: int) -> str:
        unique = list(dict.fromkeys(names))
        if trade_count == 1:
            return unique[0]
        if len(unique) == 1:
            return unique[0]
        if len(unique) == 2:
            return f"{unique[0]}, {unique[1]}"
        return f"{trade_count} trades"

    def _load_market_transactions(self, user_id: int) -> List[Tuple[Transaction, Asset]]:
        assets = self.session.exec(select(Asset).where(Asset.user_id == user_id)).all()
        asset_by_id = {a.id: a for a in assets if a.module_type in MARKET_MODULE_TYPES}
        if not asset_by_id:
            return []

        txs = self.session.exec(
            select(Transaction)
            .where(Transaction.asset_id.in_(asset_by_id.keys()))
            .order_by(Transaction.timestamp)
        ).all()

        return [(tx, asset_by_id[tx.asset_id]) for tx in txs if tx.asset_id in asset_by_id]

    async def _tx_notional_display(self, tx: Transaction) -> float:
        native = float(tx.quantity) * float(tx.price_per_unit)
        effective = tx_effective_date(tx.timestamp, tx.fx_date)
        source = (tx.currency or "USD").upper()
        converted, _, _ = await self.fx.convert_on_date(
            native, source, self.target_currency, effective,
        )
        return max(0.0, converted)

    async def _tx_notional_usd(self, tx: Transaction) -> float:
        """Buy/sell notional in USD for benchmark unit accumulation."""
        native = float(tx.quantity) * float(tx.price_per_unit)
        effective = tx_effective_date(tx.timestamp, tx.fx_date)
        source = (tx.currency or "USD").upper()
        converted, _, _ = await self.fx.convert_on_date(
            native, source, "USD", effective,
        )
        return max(0.0, converted)

    async def _benchmark_value_display(self, units: float, bench_price_usd: float) -> float:
        if units <= 0 or bench_price_usd <= 0:
            return 0.0
        usd_value = units * bench_price_usd
        if self.target_currency == "USD":
            return usd_value
        return await self.fx.convert(usd_value, "USD", self.target_currency)

    async def _portfolio_mtm(
        self,
        positions: Dict[int, Dict],
        last_marks: Dict[int, float],
        asset_map: Dict[int, Asset],
    ) -> float:
        total = 0.0
        for asset_id, pos in positions.items():
            qty = float(pos.get("qty", 0.0))
            if qty <= 0 or asset_id not in last_marks:
                continue
            asset = asset_map.get(asset_id)
            if not asset:
                continue
            native = qty * last_marks[asset_id]
            converted = await self.fx.convert(native, asset.currency, self.target_currency)
            total += converted
        return total

    async def _portfolio_live(self, user_id: int, rows: List[Tuple[Transaction, Asset]]) -> float:
        seen = {asset.id for _, asset in rows}
        assets = self.session.exec(
            select(Asset).where(Asset.user_id == user_id, Asset.id.in_(seen))
        ).all()
        total = 0.0
        for asset in assets:
            try:
                module = registry.get_module(asset.module_type)
                native = await module.calculate_value(
                    valuation_metadata(asset.asset_metadata or {}, asset.currency)
                )
            except Exception:
                logger.exception("Simulation live value failed for asset %s", asset.id)
                continue
            if native == 0:
                continue
            total += await self.fx.convert(native, asset.currency, self.target_currency)
        return total
