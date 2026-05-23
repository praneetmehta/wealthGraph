import asyncio
import logging
from typing import List, Optional, Tuple

from sqlmodel import Session, desc, delete, select

from app.db.config import settings
from app.models.models import Asset, Snapshot, SnapshotDetail
from app.modules.crypto import CryptoModule
from app.modules.mutual_fund import MutualFundModule
from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES, YFinanceQuoteModule, valuation_metadata
from app.services.currency_conversion import CurrencyConversionService
from app.services.registry import registry

logger = logging.getLogger(__name__)

AssetRow = Tuple[int, str, str, dict]


class SnapshotService:
    """
    Service responsible for generating and managing net worth snapshots.
    """

    def __init__(self, session_factory: Optional[callable] = None, session: Optional[Session] = None):
        self.session_factory = session_factory
        self.session = session
        self.currency_service = CurrencyConversionService()

    def _get_engine(self):
        if self.session is not None:
            return self.session.get_bind()
        if self.session_factory:
            with self.session_factory() as session:
                return session.get_bind()
        from app.db.session import engine

        return engine

    async def _get_session(self) -> Session:
        """Helper to get the current session."""
        if self.session:
            return self.session
        if self.session_factory:
            return self.session_factory()
        raise ValueError("No session or session_factory provided.")

    async def _compute_snapshot_details(
        self,
        asset_rows: List[AssetRow],
        target_currency: str,
    ) -> List[Tuple[int, float, str]]:
        """Value all assets in parallel without holding a DB connection."""
        crypto_coin_ids = [
            metadata.get("coin_id", "").strip().lower()
            for _, module_type, _, metadata in asset_rows
            if module_type == "crypto" and metadata.get("coin_id")
        ]
        if crypto_coin_ids:
            await CryptoModule.prefetch_prices(crypto_coin_ids)

        yfinance_rows = [
            (currency, metadata)
            for _, module_type, currency, metadata in asset_rows
            if module_type in YFINANCE_MODULE_TYPES
            and str(metadata.get("ticker", "")).strip()
        ]
        if yfinance_rows:
            await YFinanceQuoteModule.prefetch_prices([], quotes=[
                (str(metadata.get("ticker", "")).strip(), currency)
                for currency, metadata in yfinance_rows
            ])

        mf_scheme_codes = [
            str(metadata.get("scheme_code", "")).strip()
            for _, module_type, _, metadata in asset_rows
            if module_type == "mutual_fund" and str(metadata.get("scheme_code", "")).strip()
        ]
        if mf_scheme_codes:
            await MutualFundModule.prefetch_navs(mf_scheme_codes)

        us_mf_rows = [
            (currency, metadata)
            for _, module_type, currency, metadata in asset_rows
            if module_type == "mutual_fund"
            and str(metadata.get("ticker", "")).strip()
            and not str(metadata.get("scheme_code", "")).strip()
        ]
        if us_mf_rows:
            await YFinanceQuoteModule.prefetch_prices([], quotes=[
                (str(metadata.get("ticker", "")).strip(), currency)
                for currency, metadata in us_mf_rows
            ])

        async def valuate(row: AssetRow) -> Optional[Tuple[int, float, str]]:
            asset_id, module_type, currency, metadata = row
            try:
                module = registry.get_module(module_type)
                asset_value_native = await module.calculate_value(
                    valuation_metadata(metadata, currency)
                )
                asset_value_target = await self.currency_service.convert(
                    amount=asset_value_native,
                    from_currency=currency,
                    to_currency=target_currency,
                )
                return asset_id, asset_value_target, target_currency
            except Exception:
                logger.exception(
                    "Error calculating value for asset %s. Skipping this asset for this snapshot.",
                    asset_id,
                )
                return None

        results = await asyncio.gather(*(valuate(row) for row in asset_rows))
        return [result for result in results if result is not None]

    async def create_snapshot(self, user_id: int) -> Snapshot:
        """
        Generates a new snapshot for the given user.

        Asset valuation runs outside DB transactions so SQLite connections are not
        held during slow network I/O.
        """
        engine = self._get_engine()
        target_currency = settings.DEFAULT_CURRENCY

        with Session(engine) as read_session:
            assets = list(
                read_session.exec(select(Asset).where(Asset.user_id == user_id)).all()
            )

        asset_rows: List[AssetRow] = [
            (asset.id, asset.module_type, asset.currency, dict(asset.asset_metadata or {}))
            for asset in assets
            if asset.id is not None
        ]

        detail_values = await self._compute_snapshot_details(asset_rows, target_currency)
        total_value = sum(value for _, value, _ in detail_values)

        with Session(engine) as write_session:
            snapshot = Snapshot(
                user_id=user_id,
                total_value=total_value,
                currency=target_currency,
            )
            write_session.add(snapshot)
            write_session.flush()

            for asset_id, asset_value, currency in detail_values:
                write_session.add(
                    SnapshotDetail(
                        snapshot_id=snapshot.id,
                        asset_id=asset_id,
                        recorded_value=asset_value,
                        currency=currency,
                    )
                )

            write_session.commit()
            write_session.refresh(snapshot)
            return snapshot

    async def get_history(
        self,
        user_id: int,
        limit: int = 100,
        display_currency: Optional[str] = None,
    ) -> List[Snapshot]:
        session = await self._get_session()
        statement = (
            select(Snapshot)
            .where(Snapshot.user_id == user_id)
            .order_by(desc(Snapshot.timestamp))
            .limit(limit)
        )
        snapshots = list(session.exec(statement).all())
        target = (display_currency or settings.DEFAULT_CURRENCY).upper()

        conversion_pairs = {
            (source, target)
            for snapshot in snapshots
            if (source := (snapshot.currency or settings.DEFAULT_CURRENCY).upper()) != target
        }
        if conversion_pairs:
            await asyncio.gather(
                *(
                    self.currency_service.get_rate(from_currency, to_currency)
                    for from_currency, to_currency in conversion_pairs
                )
            )

        for snapshot in snapshots:
            source = (snapshot.currency or settings.DEFAULT_CURRENCY).upper()
            if source != target:
                rate = await self.currency_service.get_rate(source, target)
                snapshot.total_value = snapshot.total_value * rate
                snapshot.currency = target

        return snapshots

    def delete_snapshot(self, user_id: int, snapshot_id: int) -> None:
        """Delete a snapshot and its detail rows for the given user."""
        session = self.session
        if session is None:
            raise ValueError("No session provided.")

        snapshot = session.exec(
            select(Snapshot).where(
                Snapshot.id == snapshot_id,
                Snapshot.user_id == user_id,
            )
        ).first()
        if not snapshot:
            raise ValueError("Snapshot not found")

        session.exec(delete(SnapshotDetail).where(SnapshotDetail.snapshot_id == snapshot_id))
        session.delete(snapshot)
        session.commit()
