from app.models.models import User, Asset, Snapshot, SnapshotDetail
from sqlmodel import Session, create_engine, SQLModel
from sqlalchemy.pool import StaticPool

def test_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        user = User(username="testuser", password_hash="hashed_password")
        session.add(user)
        session.commit()
        
        retrieved = session.get(User, 1)
        print(f"Retrieved user: {retrieved.username}")
        
        asset = Asset(
            user_id=user.id, 
            module_type="test", 
            friendly_name="Test Asset", 
            asset_metadata={"key": "value"}
        )
        session.add(asset)
        session.commit()
        print(f"Created asset: {asset.friendly_name} with metadata: {asset.asset_metadata}")

if __name__ == "__main__":
    test_db()
