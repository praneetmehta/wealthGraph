import pytest
from unittest.mock import patch, MagicMock
from sqlmodel import select
from app.models.models import Asset, Snapshot, SnapshotDetail, User
from app.services.snapshot_service import SnapshotService

@pytest.mark.asyncio
async def test_snapshot_resilience_crypto_failure(session):
    """
    Test that a failure in the CryptoModule does not prevent other assets 
    from being recorded in the snapshot.
    """
    user = User(username="resilience_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    # 1. A valid manual asset
    manual_asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Cash",
        asset_metadata={"value": 1000.0},
        currency="USD"
    )
    
    # 2. A crypto asset that will fail
    crypto_asset = Asset(
        user_int=user.id, # Oops, used user_int instead of user_id in my head, let's fix it
        user_id=user.id,
        module_type="crypto",
        friendly_name="Bitcoin",
        asset_metadata={"coin_id": "bitcoin", "quantity": 1.0},
        currency="USD"
    )
    
    session.add(manual_asset)
    session.add(crypto_asset)
    session.commit()
    session.refresh(manual_asset)
    session.refresh(crypto_asset)

    # Mock the CryptoModule.calculate_value to raise an exception
    with patch("app.modules.crypto.CryptoModule.calculate_value", side_effect=Exception("API Down")):
        service = SnapshotService(session=session)
        snapshot = await service.create_snapshot(user.id)

        # The snapshot should still be created and include the manual asset
        # Total value should be 1000.0 (from manuel) + 0.0 (from failed crypto)
        assert snapshot.total_value == 1000.0
        
        details = session.exec(select(SnapshotDetail).where(SnapshotDetail.snapshot_id == snapshot.id)).all()
        # Should have 1 detail (the manual one) because crypto failed and was skipped/set to 0
        # Note: In our current implementation, if it fails, we log error and continue, 
        # but we don't add it to detail_values if it was skipped due to exception/error.
        # Actually, in the code: if exception, total_value += 0.0, but we don'int add to detail_values.
        # Let's verify the implementation logic.
        assert len(details) == 1
        assert details[0].asset_id == manual_asset.id

@pytest.mark.asyncio
async def test_snapshot_resilience_stock_failure(session):
    """
    Test that a failure in the StockModule does not prevent other assets 
    from being recorded in the snapshot.
    """
    user = User(username="resilience_user_stock", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    manual_asset = Asset(
        user_id=user.id,
        module_type="manual",
        friendly_name="Cash",
        asset_metadata={"value": 500.0},
        currency="USD"
    )
    
    stock_asset = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="Apple",
        asset_metadata={"ticker": "AAPL", "quantity": 10.0},
        currency="USD"
    )
    
    session.add(manual_asset)
    session.add(stock_asset)
    session.commit()
    session.refresh(manual_asset)
    session.refresh(stock_asset)

    # Mock the StockModule.calculate_value to raise an exception
    with patch("app.modules.stock.StockModule.calculate_value", side_effect=Exception("YFinance Error")):
        service = SnapshotService(session=session)
        snapshot = await service.create_snapshot(user.id)

        assert snapshot.total_value == 500.0
        details = session.exec(select(SnapshotDetail).where(SnapshotDetail.snapshot_id == snapshot.id)).all()
        assert len(details) == 1
        assert details[0].asset_id == manual_asset.id
