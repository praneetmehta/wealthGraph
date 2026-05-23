"""Quantity/balance tolerance for sell validation (CSV float drift, broker rounding)."""

from __future__ import annotations

from typing import Optional, Tuple

# Minimum absolute dust (e.g. 1907.18 vs 1907.19 from CSV decimals).
_MIN_SELL_TOLERANCE = 1e-2


def position_sell_tolerance(available: float) -> float:
    """Allowed overshoot when comparing a sell size to holdings."""
    return max(_MIN_SELL_TOLERANCE, abs(float(available)) * 1e-8)


def apply_quantity_sell(
    metadata: dict,
    qty: float,
    price: float,
    *,
    allow_short: bool = False,
) -> Tuple[dict, Optional[float]]:
    """Apply a sell to quantity-module metadata. Returns (new_metadata, realised_pnl).

    When ``allow_short`` is True (CSV import / intraday), sells may exceed current
    holdings because a later buy in the same batch can cover the short.
    """
    meta = dict(metadata)
    current_qty = float(meta.get("quantity", 0.0))
    avg_cost = float(meta.get("buy_price", 0.0))
    sell_qty = round(float(qty), 8)
    if sell_qty <= 0:
        raise ValueError("Invalid sell quantity")

    if not allow_short:
        effective_qty = normalize_sell_quantity(sell_qty, current_qty)
        if effective_qty is None:
            raise ValueError(
                f"Insufficient position: have {current_qty}, selling {sell_qty}"
            )
        sell_qty = effective_qty

    covered = min(sell_qty, max(0.0, current_qty))
    realised_pnl = round((price - avg_cost) * covered, 8) if covered > 0 else None
    meta["quantity"] = round(current_qty - sell_qty, 8)
    return meta, realised_pnl


def normalize_sell_quantity(requested: float, available: float) -> Optional[float]:
    """
    Return the quantity to sell if within tolerance.

    Clamps to ``available`` when the request slightly exceeds holdings (full exit).
    Returns ``None`` when the sell clearly exceeds the position.
    """
    requested = round(float(requested), 8)
    available = round(max(0.0, float(available)), 8)
    if requested <= 0:
        return None
    if requested <= available:
        return requested
    tol = position_sell_tolerance(available)
    if requested <= available + tol + 1e-9:
        return available
    return None
