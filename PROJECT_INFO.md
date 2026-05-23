# PROJECT_INFO.md

## WealthGraph Summary

Private, self-hosted personal wealth API for tracking assets, valuing them, and storing net-worth snapshots over time.

Main design: **metadata-driven asset plugins**. Generic code stores opaque metadata; modules interpret it.

## Stack

- Python 3.10+, FastAPI, SQLModel.
- SQLite locally via `DATABASE_URL`; PostgreSQL is a future target.
- Settings from `.env` using `pydantic-settings`.
- JWT auth via `python-jose`; password hashing via `passlib[bcrypt]`.
- Valuation providers: `yfinance` for stocks, CoinGecko via `requests` for crypto.
- Alembic dependency exists, but migrations are not configured.
- `bcrypt<4.1` pinned to maintain `passlib` compatibility.
- `pytest` + `pytest-asyncio` for isolated tests.

## Runtime Config

Required `.env` keys:

- `DATABASE_URL`
- `SECRET_KEY`
- `ALGORITHM`, default `HS256`
- `ACCESS_TOKEN_EXPIRE_MINUTES`, default `30`

Use `.env.example` as the template. Never commit real secrets.

## Architecture Map

```text
app/
  main.py
  api/        auth_router.py, asset_router.py, snapshot_router.py
  auth/       security.py
  db/         config.py, session.py
  models/     models.py
  modules/    base.py, manual.py, stock.py, crypto.py, liability.py
  services/   registry.py, snapshot_service.py
scripts/    seed_demo_data.py
tests/      conftest.py, test_registry.py, test_liability.py, test_snapshot_service.py
```

## Data Model

Defined in `app/models/models.py`:

- `User`: `id`, `username`, `password_hash`
- `Asset`: `id`, `user_id`, `module_type`, `friendly_name`, `asset_metadata`
- `Snapshot`: `id`, `user_id`, `total_value`, `timestamp`
- `SnapshotDetail`: `id`, `snapshot_id`, `asset_id`, `recorded_value`

Important: current SQLModel defaults use singular table names like `user` and `asset`, not the plural names in the original spec.

## Plugin Contract

Every asset module in `app/modules/` must subclass `BaseAssetModule` and implement:

- `asset_type: str`
- `get_input_schema() -> list[dict]`
- `async calculate_value(metadata: dict) -> float`

Current modules:

- `manual`: fixed value from `metadata["value"]`
- `stock`: ticker/quantity via `yfinance`
- `crypto`: CoinGecko coin id/quantity in USD
- `liability`: negative fixed amount from `metadata["amount"]`

## Current API

Active:

- `GET /`
- `POST /auth/login`
- `GET /assets/asset-types`
- `POST /assets/`
- `GET /assets/`
- `DELETE /assets/{asset_id}`
- `POST /snapshots/`
- `GET /snapshots/history`

## Product Direction

MVP target: authenticated private API, dynamic asset type discovery, asset CRUD, snapshots/history, and easy module extension.

Future: admin bootstrap, base currency, Alembic, background snapshots, transactions/cost basis/gains, frontend.
