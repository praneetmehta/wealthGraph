# Transaction Layer Design
**Date:** 2026-05-17  
**Status:** Approved  
**Approach:** Thin Transaction Audit Layer (Approach 1)

---

## Problem

The current system treats each `POST /assets/` call as an independent asset creation.
Two entries for the same stock ticker produce two separate rows with no relationship,
making cost-basis tracking, realised P&L, and per-asset history impossible.

---

## Goals

- Record every buy/sell as an auditable `Transaction`.
- Aggregate buy transactions into the existing position automatically when the identifier matches.
- Compute realised P&L on sell using the weighted average cost method (WACM).
- Keep `calculate_value()` and the entire plugin system **completely unchanged**.
- Keep the frontend `AssetForm` payload shape unchanged.

---

## Data Model Changes

### Asset — new field

```python
identifier_key: Optional[str] = Field(default=None, index=True)
```

- Nullable — existing rows get `NULL` with no migration required.
- A `UniqueConstraint("user_id", "module_type", "identifier_key")` on the table
  prevents duplicate positions for the same identifier.
- `NULL` values are excluded from the constraint (SQLite behaviour) — manual/liability
  assets with `identifier_key=None` can always coexist.

### Transaction — new table

```python
class Transaction(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    asset_id: int = Field(foreign_key="asset.id", index=True)
    transaction_type: str           # "buy" | "sell"
    quantity: float
    price_per_unit: float
    currency: str = Field(default="USD")
    timestamp: datetime             # default_factory=datetime.utcnow
    realised_pnl: Optional[float] = Field(default=None)  # filled on sell only
```

`realised_pnl` is `None` for buy transactions; computed and stored on sell.

---

## Plugin Contract

Add one non-abstract method to `BaseAssetModule` (defaults to `None` — no breaking change):

```python
def get_identifier_key(self, metadata: dict) -> Optional[str]:
    """
    Returns a unique string key used to detect duplicate positions.
    None means this module type never aggregates (always creates a new asset).
    """
    return None
```

### Module implementations

| Module | `get_identifier_key()` | Aggregates |
|---|---|---|
| `StockModule` | `metadata.get("ticker", "").upper()` | ✅ |
| `CryptoModule` | `metadata.get("coin_id", "").lower()` | ✅ |
| `ManualModule` | *(inherit default → None)* | ❌ |
| `LiabilityModule` | *(inherit default → None)* | ❌ |

---

## API Changes

### `POST /assets/` — updated logic

```
1. Resolve module → call get_identifier_key(metadata)

2. If identifier_key is not None:
     Query: Asset WHERE user_id=current AND module_type=X AND identifier_key=K

     FOUND (existing position):
       → Create Transaction(type=buy, qty, price, asset_id=existing.id)
       → Update asset_metadata in-place using WACM (see Aggregation)
       → Commit
       → Return existing asset + {"action": "transaction_added"}  HTTP 200

     NOT FOUND (new position):
       → Create Asset(identifier_key=K, ...)
       → Create Transaction(type=buy, qty, price, asset_id=new.id)
       → Commit
       → Return new asset + {"action": "asset_created"}  HTTP 201

3. If identifier_key is None (manual / liability):
     → Always create a new Asset (existing behaviour)  HTTP 201
```

### `AssetCreate` schema — unchanged

```python
class AssetCreate(BaseModel):
    module_type: str
    friendly_name: Optional[str] = "New Asset"
    metadata: Dict[str, Any] = {}
```

`POST /assets/` always registers a **buy**. Sells are only submitted through
`POST /assets/{asset_id}/transactions` — keeping the two flows unambiguously separate.

### New endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/assets/{asset_id}/transactions` | Full transaction history for one asset |
| `POST` | `/assets/{asset_id}/transactions` | Explicit sell entry; computes realised_pnl |

### Sell endpoint body

```json
{
  "quantity": 5.0,
  "price_per_unit": 185.0,
  "currency": "USD"
}
```

---

## Aggregation Math

### Buy — Weighted Average Cost Method

```
new_qty  = old_qty + tx_qty
new_cost = (old_qty × old_avg_cost + tx_qty × tx_price) / new_qty

asset_metadata["quantity"]  = new_qty
asset_metadata["buy_price"] = new_cost
```

### Sell

```
realised_pnl = (sell_price - asset_metadata["buy_price"]) × sell_qty
asset_metadata["quantity"] -= sell_qty
# avg_cost stays unchanged — WACM does not adjust cost basis on partial sells
```

Edge cases:
- Sell quantity > remaining quantity → HTTP 400 "Insufficient position"
- Sell on asset with `identifier_key=None` → HTTP 400 "Sells not supported for this asset type"

---

## calculate_value() — No Changes

All modules read `metadata["quantity"]` which is always kept current by the
aggregation layer. The plugin system is fully decoupled from the transaction layer.

---

## Frontend Impact

### No form changes
`AssetForm` submits the same dynamic schema payload — unchanged.

### Toast feedback
API response includes `"action": "transaction_added" | "asset_created"`.
- `"asset_created"` → toast: *"New position created"*
- `"transaction_added"` → toast: *"Added to your existing [identifier] position"*

### New hook
`useTransactions(assetId)` fetches `GET /assets/{id}/transactions`.
Used in a future per-asset transaction history drawer on the Wealth page.

### Query invalidation
On success: invalidate `["assets"]` and `["current-values"]` — same as today.

---

## What This Does NOT Change

- `SnapshotService` — unchanged, still calls `calculate_value()` per asset.
- `ModuleRegistry` — unchanged.
- Scheduler — unchanged.
- Auth — unchanged.
- Existing test suite — all tests still pass (new table, no schema removals).

---

## Files to Create / Modify

| File | Change |
|---|---|
| `app/models/models.py` | Add `Transaction` table; add `identifier_key` to `Asset` |
| `app/modules/base.py` | Add `get_identifier_key()` default method |
| `app/modules/stock.py` | Override `get_identifier_key()` |
| `app/modules/crypto.py` | Override `get_identifier_key()` |
| `app/schemas/assets.py` | Add `transaction_type` to `AssetCreate`; add `TransactionResponse` schema |
| `app/api/asset_router.py` | Update `POST /assets/`; add two new endpoints |
| `frontend/src/features/assets/services/assetService.ts` | Add `getTransactions()`, update `createAsset()` to handle `action` field |
| `frontend/src/features/assets/hooks/useAssets.ts` | Add `useTransactions(assetId)` hook |
