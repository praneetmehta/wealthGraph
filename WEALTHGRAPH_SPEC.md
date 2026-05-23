# Project Specification: WealthGraph

## 1. Project Vision
**WealthGraph** is a private, self-hosted Personal Wealth Management System designed for extensibility and automation. The core philosophy is a **Plugin Architecture**, where new asset types (e.g., Gold, Real Estate, specific Cryptocurrencies) can be added by simply dropping a new Python class into a designated directory.

The system tracks net worth by periodically taking "snapshots" of asset values, utilizing market data from various providers, and providing a historical time-series of total wealth.

---

## 2. Technical Stack
- **Backend:** Python 3.10+ using **FastAPI**.
- **Database:** **PostgreSQL** (preferred) or **SQLite** (for development/prototyping).
- **ORM:** **SQLModel** (integrating SQLAlchemy and Pydantic).
- **Migrations:** **Alembic**.
- **Task Management:** Background tasks for automated snapshot generation.
- **Data Sources:** Modular integrations via `yfinance` (Stocks), `CoinGe overlap` (Crypto), and custom scrapers.
- **Authentication:** JWT-based authentication for a single Admin user.

---

## 3. Core Architecture: The "Asset Module" System
The application operates on a **Plugin Architecture**. Every asset type is a self-contained module.

### 3.1 The `BaseAssetModule` Interface
Every module must implement an abstract base class providing:
- **`asset_type` (str):** A unique identifier (e.g., `"crypto"`).
- **`get_input_schema()` (list[dict]):** Returns a JSON-serializable schema defining the UI fields required to create an asset (e.g., `[{"field": "weight", "type": "number", "label": "Weight (grams)"}]`).
- **`calculate_value(metadata: dict)` (float):** Accepts the JSON metadata stored in the database and returns the current market value.

### 3.2 Module Registry
A central service scans the `/app/modules` directory at runtime and registers all available `BaseAssetModule` implementations, allowing the API to dynamically serve configuration for the frontend.

---

## 4. Database Schema

### `users`
- `id`: Primary Key
- `username`: String
- `password_param`: String (Hashed)

### `assets`
- `id`: Primary Key
- `user_id`: Foreign Key (`users.id`)
- `module_type`: String (Refers to the registered `asset_type`)
- `friendly_name`: String (User-defined name)
- `metadata`: JSONB (Storage for module-specific fields like `ticker`, `weight`, `quantity`, etc.)

### `snapshots`
- `id`: Primary Key
- `user_id`: Foreign Key (`users.id`)
- `total_value`: Float (Aggregate value of all assets at this timestamp)
- `timestamp`: DateTime

### `snapshot_details`
- `id`: Primary Key
- `snapshot_id`: Foreign Key (`snapshots.id`)
- `asset_id`: Foreign Key (`assets.id`)
- `recorded_value`: Float (The value of the specific asset at the time of the snapshot)

---

## 5. Development Roadmap

### Milestone 1: Foundation & Authentication
- [ ] Project scaffolding (FastAPI, SQLModel, Alemlembic).
- [ ] JWT Authentication implementation.
- [ ] Application settings (Base Currency support).

### Milestone 2: Module Registry & CRUD
- [ ] Implement `BaseAssetModule` Interface.
- [ ] Implement Module Registry auto-discovery.
- [ ] API Endpoints:
    - `GET /asset-types`: List available modules and their input schemas.
    le `POST /assets`: Create new assets with metadata.
    - `GET /assets`: List all user assets.
    - `DELETE /assets/{id}`: Remove an asset.

### Milestone 3: Valuation & Snapshots
- [ ] Implement `StockModule` (using `yfinance`).
- [ ] Implement `ManualModule` (for static assets).
- [ ] Implement `SnapshotEngine`:
    - Periodic task to iterate through all assets.
    - Trigger `calculate_value()` for each.
    - Populate `snapshots` and `snapshot_details`.
- [ ] API Endpoints:
    - `GET /history`: Retrieve time-series data for charts.

### Milestone 4: Advanced Analytics (Future)
- [ ] `Transactions` table to track Buy/Sell events.
- [ ] Cost Basis and Unrealized Gains/Losses calculation.

---

## 6. Directory Structure
```text
wealth_graph/
├── app/
│   ├── main.py             # Entry point
│   ├── auth/               # JWT & Password logic
│   ├── db/                 # SQLModel engine & Session
│   ├── models/             # Database table definitions
│   ├── modules/            # PLUG-AND-PLAY AREA
│   │   ├── base.py         # Abstract Base Class
│   │   ├── stock.py        # yfinance Implementation
│   │   └── crypto.py       # CoinGecko Implementation
│   ├── services/           # Registry & Snapshot logic
│   └── api/                # FastAPI Routers
├── migrations/             # Alembic migrations
├── .env                    # Secrets & Database URL
└── requirements.txt
```

## 7. Success Criteria
1. **Zero-Touch Extension:** Adding a new asset type requires only adding a new file to `/app/modules/`.
2. **Dynamic UI Support:** The API provides enough schema info so a frontend can render forms automatically.
3. **Verifiable Data:** The system successfully generates a historical record of net worth totals.
