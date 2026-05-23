"""Aggregated analytics queries for portfolio insights."""

from __future__ import annotations

import logging
import math
from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from sqlmodel import Session, select, desc

from app.db.config import settings
from app.models.models import Asset, Snapshot, SnapshotDetail, Transaction
from app.modules.crypto import CryptoModule
from app.modules.yfinance_quote import valuation_metadata
from app.services.currency_conversion import CurrencyConversionService
from app.constants.asset_taxonomy import (
    get_invested_native,
    is_debt_module,
    resolve_allocation_category,
)
from app.services.registry import registry
from app.schemas.analytics import (
    AllocationHistoryResponse,
    AllocationSnapshot,
    AnalyticsSummary,
    AssetPnLItem,
    CashFlowMonth,
    CashFlowResponse,
    PnLResponse,
)

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Computes portfolio analytics from assets, snapshots, and transactions."""

    def __init__(self, session: Session, target_currency: Optional[str] = None):
        self.session = session
        self.currency_service = CurrencyConversionService()
        self.target_currency = (target_currency or settings.DEFAULT_CURRENCY).upper()

    async def _convert_to_target(self, amount: float, from_currency: str) -> float:
        source = (from_currency or self.target_currency).upper()
        if source == self.target_currency:
            return amount
        return await self.currency_service.convert(amount, source, self.target_currency)

    async def get_pnl(self, user_id: int) -> PnLResponse:
        """Return realised and unrealised gains per asset and in total."""
        assets = self._get_user_assets(user_id)
        await self._prefetch_crypto_prices(assets)

        asset_items: List[AssetPnLItem] = []
        for asset in assets:
            item = await self._build_asset_pnl_item(asset)
            if item is not None:
                asset_items.append(item)

        total_current = sum(item.current_value for item in asset_items)
        total_invested = sum(item.invested_amount for item in asset_items)
        total_unrealised = sum(item.unrealised_gain for item in asset_items)
        total_realised = sum(item.realised_gain for item in asset_items)
        portfolio = self._portfolio_investment_metrics(asset_items)

        return PnLResponse(
            currency=self.target_currency,
            assets=asset_items,
            total_current_value=round(total_current, 2),
            total_invested=round(total_invested, 2),
            total_unrealised_gain=round(total_unrealised, 2),
            total_realised_gain=round(total_realised, 2),
            total_gain=round(total_unrealised + total_realised, 2),
            **portfolio,
        )

    async def get_allocation_history(
        self, user_id: int, limit: int = 100
    ) -> AllocationHistoryResponse:
        """Return category allocation percentages across historical snapshots."""
        snapshots = list(
            reversed(
                self.session.exec(
                    select(Snapshot)
                    .where(Snapshot.user_id == user_id)
                    .order_by(desc(Snapshot.timestamp))
                    .limit(limit)
                ).all()
            )
        )

        if not snapshots:
            return AllocationHistoryResponse(currency=self.target_currency, data=[], count=0)

        asset_map = {asset.id: asset for asset in self._get_user_assets(user_id)}
        snapshot_ids = [snapshot.id for snapshot in snapshots if snapshot.id is not None]
        details_by_snapshot: Dict[int, List[SnapshotDetail]] = defaultdict(list)
        if snapshot_ids:
            all_details = self.session.exec(
                select(SnapshotDetail).where(SnapshotDetail.snapshot_id.in_(snapshot_ids))
            ).all()
            for detail in all_details:
                if detail.snapshot_id is not None:
                    details_by_snapshot[detail.snapshot_id].append(detail)

        data: List[AllocationSnapshot] = []

        for snapshot in snapshots:
            details = details_by_snapshot.get(snapshot.id or -1, [])

            category_values: Dict[str, float] = defaultdict(float)
            for detail in details:
                asset = asset_map.get(detail.asset_id)
                if asset is None:
                    continue
                detail_currency = detail.currency or snapshot.currency or self.target_currency
                converted = await self._convert_to_target(detail.recorded_value, detail_currency)
                category_key = resolve_allocation_category(
                    asset.module_type, asset.asset_metadata or {}
                )
                category_values[category_key] += converted

            categories, values, gross_assets, total_liabilities, liability_ratio_pct = (
                self._split_allocation(dict(category_values))
            )
            snapshot_currency = snapshot.currency or settings.DEFAULT_CURRENCY
            converted_total = await self._convert_to_target(snapshot.total_value, snapshot_currency)
            data.append(
                AllocationSnapshot(
                    timestamp=snapshot.timestamp,
                    total_value=round(converted_total, 2),
                    gross_assets=round(gross_assets, 2),
                    total_liabilities=round(total_liabilities, 2),
                    liability_ratio_pct=round(liability_ratio_pct, 2),
                    categories=categories,
                    values=values,
                )
            )

        return AllocationHistoryResponse(
            currency=self.target_currency,
            data=data,
            count=len(data),
        )

    async def get_cashflow(self, user_id: int, months: int = 12) -> CashFlowResponse:
        """Aggregate monthly capital flows, net worth movement, and market change."""
        asset_ids = [asset.id for asset in self._get_user_assets(user_id) if asset.id is not None]
        pnl = await self.get_pnl(user_id)

        if not asset_ids:
            return CashFlowResponse(
                currency=self.target_currency,
                months=[],
                months_window=months,
                total_invested=0.0,
                total_realised=0.0,
                total_realised_pnl=0.0,
                total_market_change=0.0,
                **self._cashflow_current_metrics(pnl),
            )

        transactions = self.session.exec(
            select(Transaction).where(Transaction.asset_id.in_(asset_ids))
        ).all()

        buckets: Dict[str, Dict[str, float]] = defaultdict(
            lambda: {"invested": 0.0, "realised": 0.0, "realised_pnl": 0.0}
        )

        for tx in transactions:
            month_key = self._month_key(tx.timestamp)
            amount_native = tx.quantity * tx.price_per_unit
            amount = await self._convert_to_target(amount_native, tx.currency)

            if tx.transaction_type == "buy":
                buckets[month_key]["invested"] += amount
            elif tx.transaction_type == "sell":
                buckets[month_key]["realised"] += amount
                if tx.realised_pnl is not None:
                    realised_pnl = await self._convert_to_target(tx.realised_pnl, tx.currency)
                    buckets[month_key]["realised_pnl"] += realised_pnl

        snapshots = list(
            reversed(
                self.session.exec(
                    select(Snapshot)
                    .where(Snapshot.user_id == user_id)
                    .order_by(desc(Snapshot.timestamp))
                    .limit(240)
                ).all()
            )
        )
        net_worth_by_month: Dict[str, float] = {}
        for snapshot in snapshots:
            snap_currency = snapshot.currency or settings.DEFAULT_CURRENCY
            converted = await self._convert_to_target(snapshot.total_value, snap_currency)
            net_worth_by_month[self._month_key(snapshot.timestamp)] = converted

        all_months = sorted(set(buckets.keys()) | set(net_worth_by_month.keys()))
        selected_months = all_months[-months:] if months > 0 else all_months

        month_rows: List[CashFlowMonth] = []
        previous_net_worth: Optional[float] = None
        for month in selected_months:
            bucket = buckets.get(month, {"invested": 0.0, "realised": 0.0, "realised_pnl": 0.0})
            invested = round(bucket["invested"], 2)
            realised = round(bucket["realised"], 2)
            realised_pnl = round(bucket["realised_pnl"], 2)
            net_flow = round(invested - realised, 2)
            net_worth = net_worth_by_month.get(month)
            net_worth_change = None
            market_change = None

            if net_worth is not None:
                net_worth = round(net_worth, 2)
                if previous_net_worth is not None:
                    net_worth_change = round(net_worth - previous_net_worth, 2)
                    market_change = round(net_worth_change - net_flow, 2)
                previous_net_worth = net_worth

            month_rows.append(
                CashFlowMonth(
                    month=month,
                    invested=invested,
                    realised=realised,
                    realised_pnl=realised_pnl,
                    net_flow=net_flow,
                    net_worth=net_worth,
                    net_worth_change=net_worth_change,
                    market_change=market_change,
                )
            )

        total_market_change = round(
            sum(row.market_change for row in month_rows if row.market_change is not None),
            2,
        )

        return CashFlowResponse(
            currency=self.target_currency,
            months=month_rows,
            months_window=months,
            total_invested=round(sum(row.invested for row in month_rows), 2),
            total_realised=round(sum(row.realised for row in month_rows), 2),
            total_realised_pnl=round(sum(row.realised_pnl for row in month_rows), 2),
            total_market_change=total_market_change,
            **self._cashflow_current_metrics(pnl),
        )

    async def get_summary(self, user_id: int) -> AnalyticsSummary:
        """Return portfolio summary metrics for analytics widgets."""
        pnl = await self.get_pnl(user_id)
        snapshots = list(
            reversed(
                self.session.exec(
                    select(Snapshot)
                    .where(Snapshot.user_id == user_id)
                    .order_by(desc(Snapshot.timestamp))
                    .limit(100)
                ).all()
            )
        )

        period_return_pct = None
        max_drawdown_pct = None
        volatility_pct = None

        if len(snapshots) >= 2:
            values = []
            for snapshot in snapshots:
                snap_currency = snapshot.currency or settings.DEFAULT_CURRENCY
                values.append(await self._convert_to_target(snapshot.total_value, snap_currency))
            period_return_pct = self._period_return_pct(values[0], values[-1])
            max_drawdown_pct = self._max_drawdown_pct(values)
            volatility_pct = self._volatility_pct(values)

        diversification_score = self._diversification_score(
            [
                {
                    "module_type": item.allocation_category,
                    "current_value": item.current_value,
                }
                for item in pnl.assets
            ]
        )

        return AnalyticsSummary(
            currency=self.target_currency,
            net_worth=pnl.total_current_value,
            total_invested=pnl.total_invested,
            total_unrealised_gain=pnl.total_unrealised_gain,
            total_realised_gain=pnl.total_realised_gain,
            gross_assets=pnl.gross_assets,
            total_liabilities=pnl.total_liabilities,
            investment_cost_basis=pnl.investment_cost_basis,
            investment_unrealised_gain=pnl.investment_unrealised_gain,
            investment_realised_gain=pnl.investment_realised_gain,
            investment_gain=pnl.investment_gain,
            investment_return_pct=pnl.investment_return_pct,
            period_return_pct=period_return_pct,
            max_drawdown_pct=max_drawdown_pct,
            volatility_pct=volatility_pct,
            diversification_score=diversification_score,
            snapshot_count=len(snapshots),
        )

    @staticmethod
    def _portfolio_investment_metrics(asset_items: List[AssetPnLItem]) -> Dict[str, float]:
        """Balance-sheet and ROI aggregates using taxonomy (debt class excluded from ROI)."""
        gross_assets = sum(item.current_value for item in asset_items if item.current_value > 0)
        total_liabilities = sum(
            abs(item.current_value) for item in asset_items if item.current_value < 0
        )
        non_debt_items = [
            item for item in asset_items if not is_debt_module(item.module_type)
        ]
        investment_cost_basis = sum(item.invested_amount for item in non_debt_items)
        investment_unrealised_gain = sum(item.unrealised_gain for item in non_debt_items)
        investment_realised_gain = sum(item.realised_gain for item in non_debt_items)
        investment_gain = sum(item.total_gain for item in non_debt_items)
        investment_return_pct = (
            round(investment_gain / investment_cost_basis * 100, 2)
            if investment_cost_basis > 0
            else 0.0
        )
        return {
            "gross_assets": round(gross_assets, 2),
            "total_liabilities": round(total_liabilities, 2),
            "investment_cost_basis": round(investment_cost_basis, 2),
            "investment_unrealised_gain": round(investment_unrealised_gain, 2),
            "investment_realised_gain": round(investment_realised_gain, 2),
            "investment_gain": round(investment_gain, 2),
            "investment_return_pct": investment_return_pct,
        }

    @staticmethod
    def _cashflow_current_metrics(pnl: PnLResponse) -> Dict[str, float]:
        """Snapshot fields for cashflow widgets — aligned with Wealth page rollups."""
        return {
            "current_net_worth": round(pnl.total_current_value, 2),
            "current_total_liabilities": round(pnl.total_liabilities, 2),
            "current_investment_cost_basis": round(pnl.investment_cost_basis, 2),
            "current_investment_gain": round(pnl.investment_gain, 2),
            "current_investment_unrealised_gain": round(
                pnl.investment_unrealised_gain, 2
            ),
            "current_investment_realised_gain": round(pnl.investment_realised_gain, 2),
            "current_unrealised_gain": round(pnl.investment_unrealised_gain, 2),
            "current_realised_gain": round(pnl.investment_realised_gain, 2),
        }

    def _get_user_assets(self, user_id: int) -> List[Asset]:
        return list(
            self.session.exec(select(Asset).where(Asset.user_id == user_id)).all()
        )

    async def _prefetch_crypto_prices(self, assets: List[Asset]) -> None:
        coin_ids = [
            asset.asset_metadata.get("coin_id", "").strip().lower()
            for asset in assets
            if asset.module_type == "crypto" and asset.asset_metadata.get("coin_id")
        ]
        if coin_ids:
            await CryptoModule.prefetch_prices(coin_ids)

    async def _build_asset_pnl_item(self, asset: Asset) -> Optional[AssetPnLItem]:
        """Compute P&L for a single asset, skipping empty positions."""
        try:
            module = registry.get_module(asset.module_type)
            current_value_native = await module.calculate_value(
                valuation_metadata(asset.asset_metadata or {}, asset.currency)
            )
        except Exception:
            logger.exception("Failed to calculate value for asset %s", asset.id)
            return None

        current_value = await self._convert_to_target(current_value_native, asset.currency)

        metadata = asset.asset_metadata or {}
        invested_native = get_invested_native(
            asset.module_type,
            metadata,
            current_value_native,
        )

        invested_amount = await self._convert_to_target(invested_native, asset.currency)
        unrealised_gain = current_value - invested_amount

        if current_value == 0 and invested_amount == 0:
            return None

        realised_gain_native = self._sum_realised_pnl(asset.id)
        realised_gain = await self._convert_to_target(realised_gain_native, asset.currency)

        return AssetPnLItem(
            asset_id=asset.id,
            module_type=asset.module_type,
            allocation_category=resolve_allocation_category(
                asset.module_type, metadata
            ),
            friendly_name=asset.friendly_name,
            currency=self.target_currency,
            current_value=round(current_value, 2),
            invested_amount=round(invested_amount, 2),
            unrealised_gain=round(unrealised_gain, 2),
            realised_gain=round(realised_gain, 2),
            total_gain=round(unrealised_gain + realised_gain, 2),
        )

    def _sum_realised_pnl(self, asset_id: Optional[int]) -> float:
        if asset_id is None:
            return 0.0
        transactions = self.session.exec(
            select(Transaction).where(
                Transaction.asset_id == asset_id,
                Transaction.transaction_type == "sell",
            )
        ).all()
        return sum(tx.realised_pnl or 0.0 for tx in transactions)

    @staticmethod
    def _split_allocation(
        category_values: Dict[str, float],
    ) -> Tuple[Dict[str, float], Dict[str, float], float, float, float]:
        """
        Asset categories are percentages of gross assets (positive values only).
        Liability ratio is total liabilities as a percentage of gross assets.
        """
        rounded_values = {
            module_type: round(value, 2) for module_type, value in category_values.items()
        }
        gross_assets = sum(value for value in category_values.values() if value > 0)
        total_liabilities = sum(abs(value) for value in category_values.values() if value < 0)

        if gross_assets <= 0:
            return {}, rounded_values, gross_assets, total_liabilities, 0.0

        categories = {
            module_type: round(value / gross_assets * 100, 2)
            for module_type, value in category_values.items()
            if value > 0
        }
        liability_ratio_pct = round(total_liabilities / gross_assets * 100, 2)
        return categories, rounded_values, gross_assets, total_liabilities, liability_ratio_pct

    @staticmethod
    def _month_key(timestamp: datetime) -> str:
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return timestamp.astimezone(timezone.utc).strftime("%Y-%m")

    @staticmethod
    def _period_return_pct(start_value: float, end_value: float) -> Optional[float]:
        if start_value == 0:
            return None
        return round((end_value - start_value) / start_value * 100, 2)

    @staticmethod
    def _max_drawdown_pct(values: List[float]) -> Optional[float]:
        peak = values[0]
        max_drawdown = 0.0
        for value in values:
            peak = max(peak, value)
            if peak > 0:
                drawdown = (peak - value) / peak * 100
                max_drawdown = max(max_drawdown, drawdown)
        return round(max_drawdown, 2)

    @staticmethod
    def _volatility_pct(values: List[float]) -> Optional[float]:
        if len(values) < 2:
            return None
        returns: List[float] = []
        for previous, current in zip(values, values[1:]):
            if previous == 0:
                continue
            returns.append((current - previous) / previous * 100)
        if len(returns) < 2:
            return None
        mean = sum(returns) / len(returns)
        variance = sum((value - mean) ** 2 for value in returns) / len(returns)
        return round(math.sqrt(variance), 2)

    @staticmethod
    def _diversification_score(asset_rows: List[Dict[str, float | str]]) -> int:
        totals: Dict[str, float] = defaultdict(float)
        for row in asset_rows:
            module_type = str(row["module_type"])
            totals[module_type] += abs(float(row["current_value"]))

        abs_total = sum(totals.values())
        if abs_total <= 0:
            return 0

        shares = [value / abs_total for value in totals.values()]
        herfindahl = sum(share * share for share in shares)
        category_count = len(shares)
        if category_count <= 1:
            return 0
        normalized = (1 - herfindahl) / (1 - 1 / category_count)
        return max(0, min(100, round(normalized * 100)))
