"""Rich portfolio snapshot for AI chat and insights."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any, Dict, List, Optional

from sqlmodel import Session, desc, select

from app.constants.asset_taxonomy import get_module_label
from app.models.models import Snapshot, UserProfile
from app.services.analytics_service import AnalyticsService


async def build_portfolio_chat_context(
    session: Session,
    user_id: int,
    target_currency: str,
    *,
    username: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Aggregate holdings, analytics, cash flow, and snapshot trends for LLM context.

    Returns a JSON-serialisable dict tuned for conversational portfolio advice.
    """
    analytics = AnalyticsService(session=session, target_currency=target_currency)
    pnl = await analytics.get_pnl(user_id)
    summary = await analytics.get_summary(user_id)
    cashflow = await analytics.get_cashflow(user_id, months=6)

    gross = sum(max(0.0, float(a.current_value)) for a in pnl.assets)
    by_module: Dict[str, float] = defaultdict(float)
    holdings: List[Dict[str, Any]] = []

    for asset in pnl.assets:
        value = float(asset.current_value)
        if value <= 0:
            continue
        by_module[asset.module_type] += value
        invested = float(asset.invested_amount)
        gain = float(asset.total_gain)
        gain_pct = round(gain / invested * 100, 1) if invested > 0 else 0.0
        holdings.append({
            "name": asset.friendly_name,
            "module_type": asset.module_type,
            "module_label": get_module_label(asset.module_type),
            "currency": asset.currency,
            "current_value": round(value, 2),
            "invested": round(invested, 2),
            "unrealised_gain": round(float(asset.unrealised_gain), 2),
            "realised_gain": round(float(asset.realised_gain), 2),
            "total_gain": round(gain, 2),
            "gain_pct": gain_pct,
            "weight_pct": round(value / gross * 100, 1) if gross > 0 else 0.0,
        })

    holdings.sort(key=lambda row: row["current_value"], reverse=True)

    allocation = [
        {
            "module_type": module_type,
            "label": get_module_label(module_type),
            "value": round(value, 2),
            "pct": round(value / gross * 100, 1) if gross > 0 else 0.0,
        }
        for module_type, value in sorted(by_module.items(), key=lambda item: item[1], reverse=True)
    ]

    profile = session.exec(select(UserProfile).where(UserProfile.user_id == user_id)).first()
    risk_appetite = None
    if profile and profile.preference_vector:
        risk_appetite = profile.preference_vector.get("risk_appetite")

    snapshots = list(
        session.exec(
            select(Snapshot)
            .where(Snapshot.user_id == user_id)
            .order_by(desc(Snapshot.timestamp))
            .limit(8)
        ).all()
    )
    snapshot_trend: List[Dict[str, Any]] = []
    for snap in reversed(snapshots):
        snap_currency = snap.currency or target_currency
        converted = await analytics._convert_to_target(float(snap.total_value), snap_currency)
        snapshot_trend.append({
            "date": snap.timestamp.date().isoformat(),
            "net_worth": round(converted, 2),
        })

    recent_flows = [
        {
            "month": row.month,
            "invested": row.invested,
            "realised": row.realised,
            "net_flow": row.net_flow,
            "market_change": row.market_change,
        }
        for row in cashflow.months[-6:]
    ]

    gain_pct = (
        round(pnl.investment_gain / pnl.investment_cost_basis * 100, 1)
        if pnl.investment_cost_basis > 0
        else 0.0
    )

    return {
        "user": username or "investor",
        "currency": target_currency,
        "as_of": snapshots[0].timestamp.date().isoformat() if snapshots else None,
        "net_worth": round(float(summary.net_worth), 2),
        "gross_assets": round(gross, 2),
        "total_liabilities": round(float(summary.total_liabilities or 0), 2),
        "investment_cost_basis": round(float(summary.investment_cost_basis), 2),
        "investment_gain": round(float(summary.investment_gain), 2),
        "investment_return_pct": gain_pct,
        "total_unrealised_gain": round(float(summary.total_unrealised_gain), 2),
        "total_realised_gain": round(float(summary.total_realised_gain), 2),
        "period_return_pct": summary.period_return_pct,
        "max_drawdown_pct": summary.max_drawdown_pct,
        "volatility_pct": summary.volatility_pct,
        "diversification_score": summary.diversification_score,
        "snapshot_count": summary.snapshot_count,
        "holdings_count": len(holdings),
        "allocation_by_module": allocation,
        "top_holdings": holdings[:10],
        "underwater_holdings": [
            h for h in holdings if h["total_gain"] < 0
        ][:5],
        "recent_cashflow_months": recent_flows,
        "net_worth_trend": snapshot_trend,
        "risk_appetite_1_to_5": risk_appetite,
    }


def portfolio_context_fingerprint(context: Dict[str, Any]) -> str:
    """Compact fingerprint to detect when portfolio data changed mid-chat."""
    return (
        f"{context.get('net_worth')}:{context.get('holdings_count')}:"
        f"{context.get('investment_cost_basis')}:{context.get('diversification_score')}"
    )


def format_portfolio_context_block(context: Dict[str, Any]) -> str:
    """Serialise context for the system prompt."""
    return json.dumps(context, default=str, indent=2)
