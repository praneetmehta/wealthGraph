"""Stable import fingerprints for CSV transaction deduplication."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from typing import Optional, Set

from sqlmodel import Session, select

from app.models.models import Asset, Transaction


def _canonical_trade_at(
    trade_date: date,
    trade_timestamp: Optional[datetime] = None,
) -> str:
    """Normalize trade timing for stable dedup keys."""
    if trade_timestamp is not None:
        ts = trade_timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        else:
            ts = ts.astimezone(timezone.utc)
        return ts.isoformat(timespec="microseconds")
    return trade_date.isoformat()


def compute_transaction_import_hash(
    *,
    module_type: str,
    identifier: str,
    transaction_type: str,
    quantity: float,
    price_per_unit: float,
    currency: str,
    trade_date: date,
    trade_timestamp: Optional[datetime] = None,
    note: Optional[str] = None,
) -> str:
    """Build a deterministic hash for a logical import transaction."""
    ident = identifier.strip()
    if module_type == "crypto":
        ident = ident.lower()
    else:
        ident = ident.upper()

    payload = {
        "module_type": module_type.strip().lower(),
        "identifier": ident,
        "transaction_type": transaction_type.strip().lower(),
        "quantity": round(float(quantity), 8),
        "price_per_unit": round(float(price_per_unit), 8),
        "currency": currency.strip().upper()[:3],
        "trade_at": _canonical_trade_at(trade_date, trade_timestamp),
        "note": (note or "").strip() or None,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_user_import_hashes(session: Session, user_id: int) -> Set[str]:
    """Return all import hashes already stored for this user."""
    rows = session.exec(
        select(Transaction.import_hash)
        .join(Asset, Transaction.asset_id == Asset.id)
        .where(Asset.user_id == user_id, Transaction.import_hash.isnot(None))
    ).all()
    return {row for row in rows if row}
