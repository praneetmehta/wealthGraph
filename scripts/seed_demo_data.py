"""
Purge the dev database and seed a demo user with transactions spread across ~12 months.

Usage (from repo root):
    PYTHONPATH=. python scripts/seed_demo_data.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlmodel import Session, SQLModel, delete, select

from app.auth.security import get_password_hash
from app.constants.asset_taxonomy import get_value_field, is_quantity_module
from app.db.session import engine, init_db
from app.models.models import (
    Asset,
    Snapshot,
    SnapshotDetail,
    Transaction,
    User,
    UserProfile,
)

SEED_USERNAME = "seed_user"
SEED_PASSWORD = "seed_password"

# ── Scheduled transactions (days ago from seed run, chronological) ───────────


@dataclass(frozen=True)
class SeedEvent:
    days_ago: int
    module_type: str
    identifier: str
    friendly_name: str
    transaction_type: str
    quantity: float
    price_per_unit: float
    metadata_base: Dict[str, Any]
    note: Optional[str] = None


SEED_EVENTS: List[SeedEvent] = [
    # Q1 — initial core positions
    SeedEvent(350, "stock", "AAPL", "Apple", "buy", 8, 178.0, {"ticker": "AAPL"}, "Initial tech allocation"),
    SeedEvent(340, "stock", "MSFT", "Microsoft", "buy", 5, 405.0, {"ticker": "MSFT"}),
    SeedEvent(335, "crypto", "bitcoin", "Bitcoin", "buy", 0.12, 62_000.0, {"coin_id": "bitcoin"}, "First crypto buy"),
    SeedEvent(320, "etf", "SPY", "S&P 500 ETF", "buy", 12, 445.0, {"ticker": "SPY"}),
    SeedEvent(305, "commodities", "GLD", "Gold (GLD)", "buy", 6, 215.0, {"ticker": "GLD"}),
    SeedEvent(290, "cash", "checking", "Checking Account", "buy", 1, 8_500.0, {"name": "Checking", "balance": 0}),
    # Q2 — add + first trim
    SeedEvent(270, "stock", "AAPL", "Apple", "buy", 4, 192.0, {"ticker": "AAPL"}, "Add on dip"),
    SeedEvent(255, "crypto", "ethereum", "Ethereum", "buy", 3.0, 3_100.0, {"coin_id": "ethereum"}),
    SeedEvent(240, "stock", "AAPL", "Apple", "sell", 3, 205.0, {"ticker": "AAPL"}, "Trim winner"),
    SeedEvent(225, "mutual_fund", "VFIAX", "Vanguard 500 Index", "buy", 25, 375.0, {"ticker": "VFIAX"}),
    SeedEvent(210, "stock", "NVDA", "Nvidia", "buy", 6, 820.0, {"ticker": "NVDA"}),
    # Q3 — mid-year activity + same-day multi-asset day
    SeedEvent(180, "crypto", "solana", "Solana", "buy", 35, 145.0, {"coin_id": "solana"}),
    SeedEvent(180, "stock", "MSFT", "Microsoft", "buy", 3, 425.0, {"ticker": "MSFT"}, "Same-day add"),
    SeedEvent(165, "etf", "SPY", "S&P 500 ETF", "buy", 5, 468.0, {"ticker": "SPY"}),
    SeedEvent(150, "crypto", "ethereum", "Ethereum", "sell", 1.0, 3_650.0, {"coin_id": "ethereum"}, "Partial profit take"),
    SeedEvent(135, "commodities", "GLD", "Gold (GLD)", "buy", 4, 228.0, {"ticker": "GLD"}),
    SeedEvent(120, "cash", "checking", "Checking Account", "buy", 1, 2_500.0, {"name": "Checking", "balance": 0}, "Paycheck deposit"),
    SeedEvent(105, "stock", "NVDA", "Nvidia", "buy", 3, 890.0, {"ticker": "NVDA"}),
    # Q4 — late-year rebalancing
    SeedEvent(85, "crypto", "bitcoin", "Bitcoin", "buy", 0.06, 71_000.0, {"coin_id": "bitcoin"}, "DCA add"),
    SeedEvent(70, "stock", "MSFT", "Microsoft", "sell", 2, 455.0, {"ticker": "MSFT"}, "Reduce concentration"),
    SeedEvent(55, "etf", "SPY", "S&P 500 ETF", "buy", 8, 482.0, {"ticker": "SPY"}, "Year-end lump sum"),
    SeedEvent(40, "liability", "credit-card", "Credit Card", "buy", 1, 1_800.0, {"name": "Credit Card", "amount": 0}, "Statement balance"),
    SeedEvent(25, "liability", "car-loan", "Car Loan", "buy", 1, 11_500.0, {"name": "Car Loan", "amount": 0}),
    SeedEvent(14, "crypto", "solana", "Solana", "sell", 10, 168.0, {"coin_id": "solana"}),
    SeedEvent(7, "stock", "NVDA", "Nvidia", "sell", 2, 940.0, {"ticker": "NVDA"}, "Tax-loss harvest window"),
    SeedEvent(3, "cash", "checking", "Checking Account", "buy", 1, 1_200.0, {"name": "Checking", "balance": 0}, "Bonus deposit"),
]

LIABILITY_INITIAL = [
    ("credit-card", "Credit Card", 1_200.0),
    ("car-loan", "Car Loan", 14_000.0),
]


def purge_database() -> None:
    """Drop and recreate all tables."""
    SQLModel.metadata.drop_all(engine)
    init_db()


def _event_timestamp(days_ago: int) -> datetime:
    base = datetime.now(timezone.utc).replace(hour=14, minute=30, second=0, microsecond=0)
    return base - timedelta(days=days_ago)


def _apply_quantity_buy(meta: dict, qty: float, price: float) -> dict:
    updated = dict(meta)
    old_qty = float(updated.get("quantity", 0.0))
    old_cost = float(updated.get("buy_price", 0.0))
    new_qty = old_qty + qty
    new_cost = ((old_qty * old_cost) + (qty * price)) / new_qty if new_qty else 0.0
    updated["quantity"] = round(new_qty, 8)
    updated["buy_price"] = round(new_cost, 8)
    return updated


def _apply_quantity_sell(meta: dict, qty: float, price: float) -> Tuple[dict, float]:
    updated = dict(meta)
    current_qty = float(updated.get("quantity", 0.0))
    avg_cost = float(updated.get("buy_price", 0.0))
    new_qty = max(0.0, current_qty - qty)
    updated["quantity"] = round(new_qty, 8)
    realised = round((price - avg_cost) * qty, 2)
    return updated, realised


def _apply_balance_buy(meta: dict, field: str, amount: float) -> dict:
    updated = dict(meta)
    updated[field] = round(float(updated.get(field, 0.0)) + amount, 2)
    return updated


def _apply_balance_sell(meta: dict, field: str, amount: float) -> dict:
    updated = dict(meta)
    updated[field] = round(max(0.0, float(updated.get(field, 0.0)) - amount), 2)
    return updated


def _apply_event(
    module_type: str,
    metadata: dict,
    transaction_type: str,
    quantity: float,
    price_per_unit: float,
) -> Tuple[dict, Optional[float]]:
    if is_quantity_module(module_type):
        if transaction_type == "buy":
            return _apply_quantity_buy(metadata, quantity, price_per_unit), None
        meta, realised = _apply_quantity_sell(metadata, quantity, price_per_unit)
        return meta, realised

    field = get_value_field(module_type)
    if not field:
        raise ValueError(f"Unsupported module type: {module_type}")

    amount = quantity * price_per_unit
    if transaction_type == "buy":
        return _apply_balance_buy(metadata, field, amount), None
    return _apply_balance_sell(metadata, field, amount), None


def _position_key(module_type: str, identifier: str) -> Tuple[str, str]:
    if module_type in ("stock", "etf", "mutual_fund", "commodities"):
        return module_type, identifier.upper()
    if module_type == "crypto":
        return module_type, identifier.lower()
    return module_type, identifier.lower()


def create_seed_user(session: Session) -> User:
    user = User(username=SEED_USERNAME, password_hash=get_password_hash(SEED_PASSWORD))
    session.add(user)
    session.commit()
    session.refresh(user)

    profile = UserProfile(
        user_id=user.id,
        onboarding_complete=True,
        display_currency="USD",
        display_currencies=["USD", "EUR", "INR"],
        preference_vector={
            "risk_appetite": 3,
            "investment_horizon": "long",
            "primary_goals": ["growth", "diversification"],
        },
        completed_at=datetime.now(timezone.utc),
    )
    session.add(profile)
    session.commit()
    return user


def seed_transactions(session: Session, user: User) -> Dict[Tuple[str, str], Asset]:
    assets: Dict[Tuple[str, str], Asset] = {}
    metadata_state: Dict[Tuple[str, str], dict] = {}

    for liability_id, name, amount in LIABILITY_INITIAL:
        key = _position_key("liability", liability_id)
        meta = {"name": name, "amount": amount}
        asset = Asset(
            user_id=user.id,
            module_type="liability",
            friendly_name=name,
            identifier_key=liability_id,
            currency="USD",
            asset_metadata=meta,
        )
        session.add(asset)
        assets[key] = asset
        metadata_state[key] = dict(meta)

    sorted_events = sorted(SEED_EVENTS, key=lambda event: event.days_ago, reverse=True)

    for event in sorted_events:
        key = _position_key(event.module_type, event.identifier)
        if key not in assets:
            asset = Asset(
                user_id=user.id,
                module_type=event.module_type,
                friendly_name=event.friendly_name,
                identifier_key=event.identifier if event.module_type != "cash" else "checking",
                currency="USD",
                asset_metadata=dict(event.metadata_base),
            )
            session.add(asset)
            assets[key] = asset
            metadata_state[key] = dict(event.metadata_base)

        meta = metadata_state[key]
        updated_meta, realised = _apply_event(
            event.module_type,
            meta,
            event.transaction_type,
            event.quantity,
            event.price_per_unit,
        )
        metadata_state[key] = updated_meta

        session.flush()
        asset = assets[key]
        session.add(
            Transaction(
                asset_id=asset.id,
                transaction_type=event.transaction_type,
                quantity=event.quantity,
                price_per_unit=event.price_per_unit,
                currency="USD",
                timestamp=_event_timestamp(event.days_ago),
                realised_pnl=realised,
                note=event.note,
            )
        )

    for key, asset in assets.items():
        asset.asset_metadata = metadata_state[key]

    session.commit()
    for asset in assets.values():
        session.refresh(asset)

    return assets


def _base_value(module_type: str, metadata: dict) -> float:
    if is_quantity_module(module_type):
        return float(metadata.get("quantity", 0.0)) * float(metadata.get("buy_price", 0.0))
    field = get_value_field(module_type)
    if field:
        return float(metadata.get(field, 0.0))
    return 0.0


def create_snapshot_history(
    session: Session,
    user: User,
    assets: Dict[Tuple[str, str], Asset],
    weeks: int = 52,
) -> None:
    """Weekly snapshots with gentle growth so analytics charts have a full year."""
    asset_list = list(assets.values())
    base_values = {asset.id: _base_value(asset.module_type, asset.asset_metadata or {}) for asset in asset_list}
    start = datetime.now(timezone.utc) - timedelta(weeks=weeks)

    for week in range(weeks + 1):
        timestamp = start + timedelta(weeks=week)
        progress = week / max(weeks, 1)
        growth = 1.0 + (progress - 0.5) * 0.12 + (week % 5) * 0.004

        total_value = 0.0
        details: List[Tuple[int, float]] = []

        for asset in asset_list:
            base = base_values[asset.id]
            if asset.module_type == "liability":
                recorded = -abs(base)
            else:
                recorded = round(base * growth, 2)
            total_value += recorded
            details.append((asset.id, recorded))

        snapshot = Snapshot(
            user_id=user.id,
            total_value=round(total_value, 2),
            currency="USD",
            timestamp=timestamp,
        )
        session.add(snapshot)
        session.flush()

        for asset_id, recorded_value in details:
            session.add(
                SnapshotDetail(
                    snapshot_id=snapshot.id,
                    asset_id=asset_id,
                    recorded_value=recorded_value,
                    currency="USD",
                )
            )

        session.commit()


def main() -> None:
    print("Purging database…")
    purge_database()

    with Session(engine) as session:
        user = create_seed_user(session)
        assets = seed_transactions(session, user)
        create_snapshot_history(session, user, assets)

    tx_count = len(SEED_EVENTS)
    print("Seed data created.")
    print(f"  Username:   {SEED_USERNAME}")
    print(f"  Password:   {SEED_PASSWORD}")
    print(f"  Positions:  {len(assets)}")
    print(f"  Transactions: {tx_count} (spread over ~12 months)")
    print(f"  Snapshots:  53 weekly points")


if __name__ == "__main__":
    main()
