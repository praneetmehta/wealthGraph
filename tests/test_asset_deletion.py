import pytest
from sqlmodel import Session, select

from app.models.models import Asset, CorporateAction, ImportBatchItem, Transaction, User
from app.services.asset_deletion import delete_asset_cascade


def test_delete_asset_cascade_removes_transactions_and_corporate_actions(session: Session):
    user = User(username="delete_cascade_user", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    asset = Asset(
        user_id=user.id,
        module_type="stock",
        friendly_name="Test Stock",
        currency="USD",
        identifier_key="TEST",
        asset_metadata={"ticker": "TEST", "quantity": 10, "buy_price": 5},
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)

    tx = Transaction(
        asset_id=asset.id,
        transaction_type="buy",
        quantity=10,
        price_per_unit=5,
        currency="USD",
    )
    session.add(tx)
    session.commit()
    session.refresh(tx)

    batch_item = ImportBatchItem(
        batch_id=1,
        action="asset_created",
        asset_id=asset.id,
        transaction_id=tx.id,
        asset_created=True,
    )
    session.add(batch_item)

    corp = CorporateAction(
        user_id=user.id,
        asset_id=asset.id,
        action_type="stock_split",
        effective_at=tx.timestamp,
        ratio_numerator=2,
        ticker="TEST",
    )
    session.add(corp)
    session.commit()

    delete_asset_cascade(session, asset)
    session.commit()

    assert session.get(Asset, asset.id) is None
    assert session.get(Transaction, tx.id) is None
    assert session.exec(select(ImportBatchItem).where(ImportBatchItem.asset_id == asset.id)).first() is None
    assert session.exec(select(CorporateAction).where(CorporateAction.asset_id == asset.id)).first() is None
