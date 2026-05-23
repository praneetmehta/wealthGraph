# PROJECT_PROGRESS.md

## Status
Currency-aware snapshots are implemented and operational. The backend server is ready to run with `uvicorn app.main:app --reload` from the project root (after activating the `.venv`). The frontend builds successfully with path aliases configured. Current focus: completing resilience test verification and fixing two failing tests (`test_db_setup.py::test_db` unique-constraint conflict and `test_snapshot_flow.py::test_snapshot_flow` async marker issue).

---

## Architecture Overview

### Backend Stack
- **Framework:** FastAPI (Python 3.12+)
- **ORM:** SQLModel (SQLAlchemy + Pydantic)
- **DB:** SQLite locally (`wealthgraph.db`), PostgreSQL for future production
- **Auth:** JWT via `python-jose` / `passlib[bcrypt]` (`bcrypt<4.1`)
- **Config:** Pydantic-settings from `.env`
- **Scheduling:** `apscheduler` (daily snapshot cron at midnight)
- **HTTP client:** `httpx` for async external calls
- **Test:** `pytest` + `pytest-asyncio`

### Data Model (`app/models/models.py`)
Five SQLModel tables (singular naming):
- `User`: `id`, `username` (unique), `password_hash`
- `Asset`: `id`, `user_id` (FK), `module_type`, `friendly_name`, `currency`, `asset_metadata` (JSON column)
- `Snapshot`: `id`, `user_id` (FK), `total_value`, `currency`, `timestamp`
- `SnapshotDetail`: `id`, `snapshot_id` (FK), `asset_id` (FK), `recorded_value`, `currency`
- `UserProfile`: `id`, `user_id` (FK, unique), `onboarding_complete` (bool), `preference_vector` (JSON), `completed_at`

### Plugin System (`app/modules/` + `app/services/registry.py`)
The core architectural pattern is **metadata-driven asset plugins**.
- `BaseAssetModule` (ABC) defines the contract:
  - `asset_type: str` — unique type identifier
  - `refresh_interval: int` — seconds between live value refreshes (default 300, 0 = no refresh)
  - `get_input_schema() -> list[dict]` — UI form schema for dynamic frontend rendering
  - `async calculate_value(metadata: dict) -> float` — async valuation logic
- `ModuleRegistry` is a singleton that auto-discovers all `BaseAssetModule` subclasses in `app/modules/` at runtime.
- Current modules:
  - `manual`: fixed value from `metadata["value"]`
  - `stock`: ticker + quantity via `yfinance` (wrapped in `asyncio.to_thread`)
  - `crypto`: CoinGecko coin id + quantity via `httpx`
  - `liability`: negative fixed amount from `metadata["amount"]`

### Data Flow: Asset -> Snapshot
1. User creates an `Asset` via `POST /assets/` with `module_type`, `friendly_name`, and opaque `metadata`.
2. On demand (`POST /snapshots/`) or via the daily scheduler, `SnapshotService.create_snapshot(user_id)`:
   - Fetches all user assets from the DB.
   - For each asset, calls `registry.get_module(asset.module_type)` -> `module.calculate_value(asset.asset_metadata)`.
   - Converts the returned value to the system default currency via `CurrencyConversionService` (Frankfurter API with in-memory cache).
   - Sums all converted values into a `Snapshot` record.
   - Creates per-asset `SnapshotDetail` records.
3. Historical snapshots are retrieved via `GET /snapshots/history` and `GET /snapshots/chart`.

### Startup Lifecycle (`app/main.py`)
`startup_event()` runs three things in order:
1. `init_db()` — creates SQLModel tables via `SQLModel.metadata.create_all(engine)`
2. `registry.discover_modules()` — scans `app/modules/` for plugins
3. `start_scheduler()` — registers the daily midnight snapshot cron job

### API Surface
Active authenticated routes (all require JWT Bearer token except `/auth/login` and `/auth/register`):
- `POST /auth/login`, `POST /auth/register`
- `GET /assets/asset-types` — returns `{ schema: [...], refresh_interval: int }` per module
- `POST /assets/`, `GET /assets/`, `DELETE /assets/{asset_id}`
- `GET /assets/current-values` — computes live values, invested amounts, gain/gain_pct per asset (zero-qty assets excluded)
- `GET /assets/{asset_id}/transactions` — full transaction history for an asset
- `POST /assets/{asset_id}/transactions` — record a sell transaction
- `DELETE /assets/{asset_id}/transactions/{tx_id}` — delete a transaction, recompute position via WACM replay
- `POST /snapshots/`, `GET /snapshots/history`, `GET /snapshots/chart`
- `GET /profile/me` — returns `{ onboarding_complete, preference_vector }`
- `POST /profile/onboarding` — saves preference vector, marks onboarding done

CORS is enabled for `http://localhost:5173` (Vite dev server).

### Frontend Architecture
- **Stack:** React 18 + TypeScript + Vite + TailwindCSS
- **State:** Zustand (`useAuthStore`)
- **Data Fetching:** TanStack Query (`@tanstack/react-query`)
- **Routing:** `react-router-dom` with `ProtectedRoute`
- **API Client:** Axios (`apiClient.ts`) with JWT interceptors
- **Path Aliases:** Configured in `tsconfig.app.json` and `vite.config.ts`:
  - `@/`, `@api/`, `@assets/`, `@components/`, `@features/`, `@pages/`, `@store/`, `@app-types/`
- **Entry:** `main.tsx` wraps `App` in `StrictMode`, `QueryClientProvider`, and `BrowserRouter`
- **Routes:** `/login`, `/register` (public); `/` -> `AssetsPage` (protected inside `AppLayout`)

---

## Done
- **Session (May 17): Asset Detail Panel, Transaction Lifecycle, Polish**
    - **Asset Detail Panel:** Clickable rows in `AssetList`, right-side fixed-column inline panel on desktop (col-span-2 + col-span-1, `grid-cols-3`), mobile full-screen bottom sheet. Shows current value, P&L badge, position (quantity/avg cost/invested), full transaction history with per-transaction delete. Uses Framer Motion `AnimatePresence` with opacity + translateY only (no width animation) for zero layout shift. Right column scrollbar no longer flashes during transitions.
    - **Transaction-based asset lifecycle:** Removed asset-level delete from the UI. Users delete individual transactions; backend `_recompute_position()` replays remaining buys/sells via WACM. Zero-quantity assets are filtered out of `/current-values` and hidden from the dashboard, while the `Asset` record persists (for unique-constraint integrity). Added `DELETE /assets/{asset_id}/transactions/{tx_id}` endpoint.
    - **Color desaturation:** Replaced all neon gain/loss/module colors (e.g., `#4ade80`, `#f87171`, `#a855f7`) with muted pastels (`#52c07a`, `#d4978f`, `#a87ec8`, etc.) across CSS vars, `MODULE_COLORS`, health bars, and all hardcoded hex in `AssetsPage.tsx`, `AssetList.tsx`, `AssetDetailPanel.tsx`. Added semantic `--color-gain` / `--color-loss` tokens for both dark and light themes.
    - **Loading skeleton:** `WealthPageSkeleton` component in `AssetsPage.tsx` mirrors the full grid layout with shimmer animation (`shimmer` keyframe + CSS vars) shown while `isLoading || isValuesLoading`. Crossfade transition via `AnimatePresence mode="wait"`.
- **Task 1: Async Refactor**
    - Refactored `CryptoModule` to use `httpx` (non-blocking).
    - Refactored `StockModule` to use `asyncio.to_thread` (preventing event loop blocking).
- **Task 2: Base Currency Support**
    - Added `DEFAULT_CURRENCY` to `app/db/config.py`.
    - Updated `Asset`, `Snapshot`, and `SnapshotDetail` models in `app/models/models.py` to include `currency` field.
    - Updated `SnapshotService.create_snapshot` to handle currency conversion and tracking.
- **Task 3: Expand Test Coverage: Resilience**
    - Created `tests/test_module_resilience.py` to test `CryptoModule` and `StockModule` failure handling.
    - Created `tests/test_currency_conversion.py` for `CurrencyConversionService` (success, same-currency, cache, API failure fallback).
    - Created `tests/test_snapshot_service.py` for snapshot + history logic.
    - Created `tests/test_registry.py` for module discovery.
- **Task 4: Frontend Build & Path Aliases**
    - Fixed all TypeScript build errors (missing `ProtectedRoute`, unused variables, type-only imports).
    - Added Vite + TS path aliases (`@features`, `@components`, `@pages`, etc.).
    - Updated all frontend imports to use aliases.
    - Verified `npm run build` passes with exit code 0.
- **Task 5: CORS & Integration**
    - Added `CORSMiddleware` to `app/main.py` for `localhost:5173`.
    - Created `frontend/src/main.tsx` with `QueryClientProvider` and `BrowserRouter`.
- **Task 6: Fix Runtime Auth / 422 Bug**
    - Root cause: `Annotated[str, oauth2_scheme]` in FastAPI 0.136.1 caused the token to be parsed as a query parameter, yielding 422 instead of 401 on missing auth.
    - Fix: Reverted to `str = Depends(oauth2_scheme)` in `app/auth/security.py`.
    - Verified: unauthenticated `GET /assets/` now returns 401 (enabling frontend interceptor redirect) instead of 422.
- **Task 7: Snapshot UI — Manual Trigger & Net Worth Display**
    - Created `snapshotService.ts` and `useSnapshots.ts` for snapshot API integration.
    - Added "Refresh Net Worth" button to `AssetsPage` that calls `POST /snapshots/`.
    - Added net worth summary card showing total value and last updated time.
    - The backend scheduler already runs daily at midnight; the button enables on-demand refreshes.
- **Task 8: Asset-Level Live Value Refresh & Rich Cards**
    - Added `refresh_interval` property to `BaseAssetModule` (default 300s); overridden per module:
      - `stock`: 60s, `crypto`: 60s, `manual`: 0 (no refresh), `liability`: 0 (no refresh).
    - Added `GET /assets/current-values` endpoint in `asset_router.py` that computes live `calculate_value()` for each asset, plus `invested_amount`, `gain`, and `gain_pct`.
    - Updated `assetService.ts` with `getCurrentValues()` and `AssetValue` interface.
    - Updated `useAssets.ts` with `currentValuesQuery` using `refetchInterval` driven by the minimum active module interval.
    - Rewrote `AssetList.tsx` to show rich cards: current value, invested amount, gain/gain%, module-specific metadata (ticker, quantity, buy price, coin id), and color-coded trend icons.
    - Updated `AssetsPage.tsx` net worth card to prefer live `currentValues` sum over snapshot fallback.
    - Added `buy_price` field to `CryptoModule` schema for invested-amount tracking.
    - Updated `GET /assets/asset-types` response to include `{ schema, refresh_interval }` per module.

## Not Done / Partial
- **Task 6: Fix Remaining Tests** — **Fixed.**
    - `test_db_setup.py::test_db`: switched from persistent `wealthgraph.db` to isolated in-memory SQLite engine.
    - `test_snapshot_flow.py::test_snapshot_flow`: added `@pytest.mark.asyncio` and switched to isolated in-memory SQLite engine.
- **Task 7: Full Currency Conversion Integration** (Partial — service exists but edge cases remain)
- **Task 8: Analytics Foundation** (Planned)
- **Task 9: Admin Bootstrap / Base Currency Selection** (Planned)

## High-Priority Bugs/Risks
1. External stock/crypto valuation is network-dependent. (Mitigated by async refactor and resilience tests).
2. Currency conversion fallback returns `1.0` on API failure, which silently skews totals. Needs alerting or retry logic.
3. Scheduler uses `AsyncIOScheduler` with blocking `Session(engine)` context inside async functions — potential event-loop contention under scale.
4. `datetime.utcnow()` is deprecated (Python 3.12+). Replace with `datetime.now(datetime.UTC)` in `app/auth/security.py` and `app/models/models.py`.

## Milestones
- **M1 Foundation/Auth:** Done.
- **M2 Registry/CRUD:** Done.
- **M3 Snapshots:** Done (Currency awareness implemented, daily scheduler active).
- **M4 Frontend Build & CORS:** Done.
- **M5 Asset Detail & Transaction Layer:** Done. Detail panel, per-transaction delete, position recalculation, zero-qty filtering.
- **M6 Frontend Polish (Color, Skeleton, Alignment):** Done.
- **M7 Add Asset UI + Login/Register UI Rework:** Done. 2-step wizard AssetForm, dark-glass auth forms, theme-aware CSS vars throughout.
- **M8 Onboarding Flow:** Done. 7-question paginated questionnaire (mobile full-screen / desktop modal), `UserProfile` model + `/profile` API, preference vector stored in DB.
- **M9 Analytics:** Not started.

## Recommended Next Tasks
1. **Analytics page** — net worth chart (recharts), category breakdown, P&L timeline; wire to snapshot history + current values.
2. **Dashboard redesign** — implement `ui_ux_design_plan.md` Phase 2-3: DesktopSidebar, NetWorthHeroCard, CategoriesCard, AssetsTableCard.
3. **Preference vector usage** — feed `UserProfile.preference_vector` as weights into analytics scoring and future AI suggestion layer.
4. Replace `datetime.utcnow()` with timezone-aware `datetime.now(timezone.utc)` to resolve deprecation warnings.
5. Add retry/backoff to `CurrencyConversionService` when Frankfurter API fails.

---

## How to Explore This Codebase with Graphify

This project maintains a **Graphify knowledge graph** at `graphify-out/`. It is the fastest way to understand cross-module relationships and locate logic without grepping raw source.

### When to use Graphify
- "How does X work?"
- "Where is X handled?"
- "What depends on X?"
- "How are X and Y connected?"
- "Explain SnapshotService"

### When NOT to use Graphify
- Simple symbol lookup in a single known file (just open the file).
- Tiny local edits where you already know the target.

### Mandatory first step for architecture questions
1. **Read** `graphify-out/GRAPH_REPORT.md` with a normal file-read tool.
2. Decide whether to run a `graphify ...` terminal command next.

### Tool distinction
- `graphify-out/GRAPH_REPORT.md` = normal markdown file. Read it with a file-read tool.
- `graphify query "..."`, `graphify path "X" "Y"`, `graphify explain "X"`, `graphify update .` = **terminal commands**. Run them with the shell/bash command tool from the project root.
- `graphify-out/graph.json` = raw graph data. Do not read or grep it directly.

### Common queries ( to be run via shell / bash and not as a tool)
```bash
# How does the snapshot service work?
graphify query "How does SnapshotService create snapshots?"

# Relationship between two core abstractions
graphify path "BaseAssetModule" "ModuleRegistry"

# Deep dive on a single component
graphify explain "CurrencyConversionService"

# Update the graph after code changes
graphify update .
```

### Key graph insights (current snapshot)
- **God nodes** (most connected): `SnapshotService` (24 edges), `Asset` (22), `User` (19), `Snapshot` (16), `CurrencyConversionService` (14).
- **Communities:**
  - Community 0: Plugin modules (`BaseAssetModule`, `ManualModule`, `StockModule`, `CryptoModule`, `LiabilityModule`, `ModuleRegistry`)
  - Community 1: Core domain (`Asset`, `Snapshot`, `SnapshotDetail`, `User`, `SnapshotService`)
  - Community 2: Scheduler / lifecycle (`startup_event`, `daily_snapshot_job`, `_run_snapshot_for_user`, `init_db`)
  - Community 3: Asset API (`asset_router.py`, `create_asset`, `list_assets`, `delete_asset`, `get_asset_types`)
  - Community 5: Currency conversion (`CurrencyConversionService`, `get_rate`, `convert`, tests)

