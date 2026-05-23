import pytest
from sqlmodel import Session, select, create_engine, SQLModel
from sqlalchemy.pool import StaticPool
from app.models.models import User, Asset, Snapshot
from app.services.snapshot_service import SnapshotService
from app.auth.security import get_password_hash

@pytest.mark.asyncio
async def test_snapshot_flow():
    # 1. Initialize in-memory DB
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        # 2. Create a test user
        user = User(username="test_user_snapshot", password_hash=get_password_hash("password123"))
        session.add(user)
        session.commit()
        session.refresh(user)
        print(f"Created user: {user.username} (ID: {user.id})")
        
        # 3. Add a Stock Asset (using yfinance/StockModule)
        # Ticker: AAPL, Quantity: 10
        asset = Asset(
            user_id=user.id,
            module_type="stock",
            friendly_name="Apple Stock",
            asset_metadata={"ticker": "AAPL", "quantity": 10.0}
        )
        session.add(asset)
        session.commit()
        session.refresh(asset)
        print(f"Created asset: {asset.friendly_name} (ID: {asset.id})")
        
        # 4. Add a Crypto Asset (using CoinGecko/CryptoModule)
        # ID: bitcoin, Quantity: 0.5
        crypto_asset = Asset(
            user_id=user.id,
            module_type="crypto",
            friendly_name="Bitcoin",
            asset_metadata={"coin_id": "bitcoin", "quantity": 0.5}
        )
        session.add(crypto_asset)
        session.commit()
        session.refresh(crypto_asset)
        print(f"Created asset: {crypto_asset.friendly_name} (ID: {crypto_asset.id})")

        # 5. Trigger Snapshot
        print("Triggering snapshot...")
        # Use the session_factory as a lambda that returns the current session
        service = SnapshotService(session_factory=lambda: session)
        snapshot = await service.create_snapshot(user.id)
        print(f"Snapshot created! ID: {snapshot.id}, Total Value: ${snapshot.total_value:.2f}, Timestamp: {snapshot.timestamp}")

        # 
        # 6. Verify history
        history = await service.get_history(user.id)
        print(f"History length: {len(history)}")
        for s in history:
            print(f" - [{s.timestamp}] ${s.total_value:.2f}")

if __name__ == "__main__":
    asyncio.run(test_snapshot_flow())
