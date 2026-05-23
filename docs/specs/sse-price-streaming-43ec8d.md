# SSE Price Streaming: Backend-to-Frontend Live Price Push

Replace per-client HTTP polling with a single backend price-fetch scheduler that broadcasts raw prices to all connected clients via Server-Sent Events; the frontend computes display values locally and falls back to HTTP polling when disconnected.

---

## Goals
- Eliminate redundant yfinance / CoinGecko calls caused by multiple clients polling simultaneously.
- Push live price updates to all connected clients within seconds of a backend refresh.
- Keep all existing UI components working without structural changes.
- Preserve the current `GET /assets/current-values` endpoint as a reliable fallback.

## Non-Goals
- Multi-currency FX conversion (deferred; current system already computes gains naively).
- Bi-directional messaging (no client-to-server commands over the stream).
- Replacing the existing snapshot mechanism.

---

## Architecture

```
┌─────────────────┐     fetch      ┌──────────────┐
│  yfinance /     │◄───────────────│ PriceCache   │
│  CoinGecko      │                │  Service     │
└─────────────────┘                └──────┬───────┘
                                          │ broadcast
                                   ┌──────▼───────┐
                                   │ SSE Manager  │
                                   │ /events      │
                                   └──────┬───────┘
                                          │ push
                    ┌─────────────────────┼─────────────────────┐
                    ▼                     ▼                     ▼
              ┌─────────┐          ┌─────────┐          ┌─────────┐
              │ Client 1│          │ Client 2│          │ Client N│
              └────┬────┘          └────┬────┘          └────┬────┘
                   │ compute            │ compute            │ compute
                   ▼                    ▼                    ▼
              AssetValue[]         AssetValue[]         AssetValue[]
```

### Key Components

| Component | Responsibility |
|-----------|-------------|
| `PriceCache` | In-memory store of raw unit prices keyed by `(module_type, identifier_key)`. |
| `PriceStreamManager` | Maintains a set of per-connection `asyncio.Queue`s; broadcasts JSON payloads to all queues. |
| `refresh_prices_job` | Scheduler task (runs every 5 min) that fetches all unique identifiers, calls `module.get_unit_price()`, writes to `PriceCache`, and triggers broadcast. |
| `GET /assets/events/prices` | FastAPI SSE endpoint. Authenticates via JWT query param. Yields SSE events from the client's queue with a 60 s heartbeat. |
| `usePriceStream` (frontend) | Opens `EventSource`, parses `price_update` events, computes `AssetValue[]`, writes to React Query cache. On error/close, falls back to polling `GET /assets/current-values` every 5 min. |

---

## Backend Changes

### 1. `app/modules/base.py` — Add `get_unit_price()`
```python
async def get_unit_price(self, metadata: Dict[str, Any]) -> float:
    """Returns the price per unit in the asset's native currency.
    Default: calculate_value with quantity forced to 1.0."""
    test_meta = dict(metadata)
    test_meta["quantity"] = 1.0
    return await self.calculate_value(test_meta)
```

### 2. `app/modules/stock.py` — Override `get_unit_price()`
- Directly fetch `yf.Ticker(ticker).fast_info.last_price` (single yfinance call, no multiplication by quantity).
- Same error handling as `calculate_value`.

### 3. `app/modules/crypto.py` — Override `get_unit_price()`
- Reuse existing class-level `_price_cache`.
- Return cached price if fresh; fetch individually only on cache miss (same logic as `calculate_value` but returns price, not `price * qty`).

### 4. `app/modules/manual.py` — Override `get_unit_price()`
- Return `float(metadata.get("value", 0.0))`.

### 5. `app/modules/liability.py` — Override `get_unit_price()`
- Return `-abs(float(metadata.get("amount", 0.0)))`.

### 6. `app/services/price_cache.py` — NEW
```python
class PriceCache:
    _prices: Dict[str, Dict[str, float]] = {"stock": {}, "crypto": {}, "manual": {}, "liability": {}}
    _last_updated: float = 0

    @classmethod
    def set(cls, module_type: str, identifier: str, price: float) -> None: ...
    @classmethod
    def get(cls, module_type: str, identifier: str) -> Optional[float]: ...
    @classmethod
    def snapshot(cls) -> Dict[str, Dict[str, float]]: ...
```

### 7. `app/services/price_stream.py` — NEW
```python
class PriceStreamManager:
    _clients: List[asyncio.Queue] = []

    @classmethod
    async def add_client(cls, queue: asyncio.Queue) -> None: ...
    @classmethod
    async def remove_client(cls, queue: asyncio.Queue) -> None: ...
    @classmethod
    async def broadcast(cls, payload: dict) -> None: ...
```

### 8. `app/services/scheduler.py` — Add `refresh_prices_job()`
```python
async def refresh_prices_job():
    with Session(engine) as session:
        assets = session.exec(select(Asset)).all()
        # Build unique (module_type, identifier_key) → metadata map
        # Batch-prefetch crypto prices via CryptoModule.prefetch_prices()
        # For each unique identifier, call module.get_unit_price() → PriceCache.set()
        # Broadcast PriceCache.snapshot() via PriceStreamManager.broadcast()
```
Register the job with `IntervalTrigger(minutes=5)` alongside the existing daily snapshot job.

### 9. `app/api/asset_router.py` — Add SSE endpoint
```python
@router.get("/events/prices")
async def price_events(
    token: str = Query(...),
    session: Session = Depends(get_session),
):
    # decode JWT → validate user
    queue = asyncio.Queue(maxsize=10)
    await PriceStreamManager.add_client(queue)

    async def generator():
        try:
            while True:
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=60.0)
                    yield f"data: {json.dumps(data)}\n\n"
                except asyncio.TimeoutError:
                    yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"
        finally:
            await PriceStreamManager.remove_client(queue)

    return StreamingResponse(
        generator(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"}
    )
```

### 10. `requirements.txt`
- Add `sse-starlette` if we want helper utilities, but native `StreamingResponse` is sufficient. No new dependency needed.

---

## Frontend Changes

### 1. `frontend/src/features/assets/hooks/usePriceStream.ts` — NEW
- Open `EventSource` to `http://localhost:8000/assets/events/prices?token=<jwt>`.
- On `price_update`: compute `AssetValue[]` from `prices` + `assets` list + `assetTypes` refresh intervals.
  - `stock`: `price × quantity`
  - `crypto`: `price × quantity`
  - `manual`: `value`
  - `liability`: `-abs(amount)`
  - `invested_amount = buy_price × quantity`
  - `gain = current_value - invested_amount`
- Write result to React Query cache key `['asset-current-values']` via `queryClient.setQueryData()`.
- On `error` / `close`:
  1. Close EventSource.
  2. Immediately invalidate `['asset-current-values']` to trigger a one-time HTTP fetch.
  3. Start a 5 min `setInterval` that invalidates the same key (fallback polling).
  4. On reconnect, clear the interval and resume SSE.
- Export `{ isConnected: boolean }` for UI indicators (optional).

### 2. `frontend/src/features/assets/hooks/useAssets.ts` — Modify
```typescript
const currentValuesQuery = useQuery<AssetValue[]>({
  queryKey: ['asset-current-values'],
  queryFn: assetService.getCurrentValues,
  staleTime: Infinity,          // <-- managed by SSE / fallback
  // REMOVE refetchInterval and refetchIntervalInBackground
});
```
All downstream consumers (`AssetList`, `AssetsPage`, `DashboardPage`) remain unchanged because they read from `currentValuesQuery.data`.

### 3. `frontend/src/features/assets/services/assetService.ts` — Optional helper
Add a constant or helper for the SSE URL (e.g., `getPriceStreamUrl(token: string): string`).

---

## Data Flow

1. **Scheduler wakes** (every 5 min).
2. **Fetch phase**: collects all unique `(module_type, identifier_key)` pairs from the DB.
   - Crypto: single batch CoinGecko request.
   - Stock: sequential yfinance calls per unique ticker.
   - Manual / liability: no external call (cached values).
3. **Cache phase**: writes each fetched unit price into `PriceCache`.
4. **Broadcast phase**: `PriceStreamManager.broadcast({ type: "price_update", prices: PriceCache.snapshot() })` iterates over every connected client's queue.
5. **Per-client**: SSE endpoint yields the JSON payload.
6. **Frontend**: `usePriceStream` parses the event, computes `AssetValue[]`, writes to React Query cache.
7. **UI**: All components subscribed to `['asset-current-values']` re-render instantly.

---

## Backward Compatibility

- `GET /assets/current-values` **remains fully operational**.
- `GET /assets/` (list assets) **unchanged**.
- All existing Pydantic schemas (`AssetValueResponse`, `AssetCreateResponse`, etc.) **unchanged**.
- The frontend can be deployed independently: if SSE is not available, fallback polling kicks in and the UX is identical to today.

---

## Testing Checklist

### Backend
- [ ] `get_unit_price()` returns correct values for stock, crypto, manual, liability.
- [ ] `refresh_prices_job()` deduplicates identifiers (e.g. two users holding AAPL = one yfinance call).
- [ ] `PriceStreamManager.broadcast()` does not crash when no clients are connected.
- [ ] SSE endpoint rejects invalid JWT tokens with 401.
- [ ] SSE heartbeats keep connections alive through proxies.
- [ ] Fallback `GET /assets/current-values` still works after SSE endpoint is added.

### Frontend
- [ ] `usePriceStream` connects and receives `price_update` events.
- [ ] Computed `AssetValue[]` matches results from `GET /assets/current-values` (± floating point).
- [ ] On SSE disconnect, fallback polling begins within 5 s (at 5 min intervals).
- [ ] On SSE reconnect, fallback polling stops.
- [ ] No memory leaks: EventSource and intervals cleaned up on unmount.

### Integration
- [ ] Open two browser tabs; both receive the same broadcast after a single backend refresh cycle.
- [ ] Kill the backend; tabs show "reconnecting" then seamlessly switch to polling.

---

## Rollout Order

1. Add `get_unit_price()` to `BaseAssetModule` and all concrete modules.
2. Create `PriceCache` and `PriceStreamManager`.
3. Add `refresh_prices_job()` to scheduler (registered but not yet relied upon by frontend).
4. Add SSE endpoint to `asset_router.py`.
5. Verify `GET /assets/current-values` still works.
6. Create `usePriceStream` hook and mount it in `AppLayout` (behind a feature flag or just active).
7. Remove `refetchInterval` from `useAssets`.
8. Test multi-tab scenario.

---

## Risks & Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| SSE connections accumulate and exhaust memory if clients never close | Low | High | `maxsize=10` on queues; dead clients pruned on `QueueFull`. |
| yfinance call hangs inside scheduler, blocking other jobs | Medium | High | Wrap each `get_unit_price()` in `asyncio.wait_for(timeout=10)`. |
| Frontend computes values differently than backend (e.g. rounding) | Low | Medium | Share the exact arithmetic formula in both codebases; add integration test asserting parity. |
| CoinGecko 429 still happens even with single backend fetch | Medium | Medium | Existing cache TTL already handles this; add exponential back-off in `prefetch_prices()`. |
| CORS issues with EventSource + JWT query param | Low | Low | Token in query string is standard for SSE; CORS headers already configured for `localhost:5173`. |

---

## Deferred Work

- **Cross-currency FX conversion**: When a user enters `buy_price` in a different currency than the live price currency, gain figures are misleading. This is a pre-existing issue. Future iteration: add an FX rate feed to `PriceCache` and stream conversion rates alongside prices.
