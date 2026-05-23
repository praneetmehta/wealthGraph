import asyncio
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlmodel import Session, select

from app.db.session import engine
from app.models.models import Asset, User
from app.modules.crypto import CryptoModule
from app.modules.mutual_fund import MutualFundModule
from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES, YFinanceQuoteModule, valuation_metadata
from app.services.price_cache import PriceCache
from app.services.price_stream import PriceStreamManager
from app.services.registry import registry
from app.services.news_service import NewsService
from app.services.snapshot_service import SnapshotService
from app.services.ai_brief_jobs import schedule_daily_brief_after_snapshot

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def _run_snapshot_for_user(user_id: int):
    with Session(engine) as session:
        service = SnapshotService(session=session)
        try:
            snapshot = await service.create_snapshot(user_id)
            logger.info("Scheduled snapshot created for user %s: total=%s", user_id, snapshot.total_value)
            if snapshot.id is not None:
                schedule_daily_brief_after_snapshot(user_id, snapshot.id)
        except Exception:
            logger.exception("Failed to create scheduled snapshot for user %s", user_id)


async def daily_snapshot_job():
    with Session(engine) as session:
        user_ids = [
            user.id for user in session.exec(select(User)).all() if user.id is not None
        ]
    tasks = [_run_snapshot_for_user(user_id) for user_id in user_ids]
    await asyncio.gather(*tasks, return_exceptions=True)


async def refresh_prices_job():
    """Fetches all unique identifiers, calls module.get_unit_price(), writes to PriceCache, and broadcasts."""
    with Session(engine) as session:
        assets = session.exec(select(Asset)).all()

        unique_map: dict[tuple[str, str], tuple[dict, str | None]] = {}
        for asset in assets:
            identifier = asset.identifier_key
            if not identifier:
                identifier = str(asset.id)
            key = (asset.module_type, identifier)
            if key not in unique_map:
                unique_map[key] = (asset.asset_metadata or {}, asset.currency)

    crypto_coin_ids = [
        meta.get("coin_id", "").strip().lower()
        for (mt, _), (meta, _currency) in unique_map.items()
        if mt == "crypto" and meta.get("coin_id")
    ]
    if crypto_coin_ids:
        await CryptoModule.prefetch_prices(crypto_coin_ids)

    yfinance_quotes = [
        (
            str(meta.get("ticker") or identifier).strip(),
            currency,
        )
        for (module_type, identifier), (meta, currency) in unique_map.items()
        if module_type in YFINANCE_MODULE_TYPES and str(meta.get("ticker") or identifier).strip()
    ]
    if yfinance_quotes:
        await YFinanceQuoteModule.prefetch_prices([], quotes=yfinance_quotes)

    mf_scheme_codes = [
        str(meta.get("scheme_code", "")).strip()
        for (module_type, _identifier), (meta, _currency) in unique_map.items()
        if module_type == "mutual_fund" and str(meta.get("scheme_code", "")).strip()
    ]
    if mf_scheme_codes:
        await MutualFundModule.prefetch_navs(mf_scheme_codes)

    us_mf_quotes = [
        (str(meta.get("ticker", "")).strip(), currency)
        for (module_type, _identifier), (meta, currency) in unique_map.items()
        if module_type == "mutual_fund"
        and str(meta.get("ticker", "")).strip()
        and not str(meta.get("scheme_code", "")).strip()
    ]
    if us_mf_quotes:
        await YFinanceQuoteModule.prefetch_prices([], quotes=us_mf_quotes)

    for (module_type, identifier), (metadata, currency) in unique_map.items():
        try:
            module = registry.get_module(module_type)
            meta = valuation_metadata(metadata, currency)
            price = await asyncio.wait_for(
                module.get_unit_price(meta), timeout=10.0
            )
            PriceCache.set(module_type, identifier, price)
        except Exception:
            logger.exception("Failed to fetch unit price for %s/%s", module_type, identifier)

    snapshot = PriceCache.snapshot()
    await PriceStreamManager.broadcast({
        "type": "price_update",
        "prices": snapshot,
    })
    logger.info("Price refresh broadcasted with %d module types", len(snapshot))


async def refresh_news_job():
    await NewsService().refresh_all()
    logger.info("News feed cache refreshed for all categories")


async def auto_apply_splits_job():
    from app.services.corporate_action_service import auto_apply_splits_for_user
    from app.services.historical_snapshot_service import rebuild_monthly_snapshots

    with Session(engine) as session:
        user_ids = [
            user.id for user in session.exec(select(User)).all() if user.id is not None
        ]
    for user_id in user_ids:
        try:
            with Session(engine) as session:
                result = await auto_apply_splits_for_user(session, user_id, source="auto")
                if result.applied:
                    earliest = min(item.effective_at.date() for item in result.actions)
                    await rebuild_monthly_snapshots(session, user_id, from_date=earliest)
                session.commit()
                if result.applied:
                    logger.info(
                        "Auto-applied %s stock split(s) for user %s",
                        result.applied,
                        user_id,
                    )
        except Exception:
            logger.exception("Auto split job failed for user %s", user_id)


def start_scheduler():
    snapshot_trigger = CronTrigger(hour=0, minute=0)
    scheduler.add_job(daily_snapshot_job, trigger=snapshot_trigger, id="daily_snapshot", replace_existing=True)
    price_trigger = IntervalTrigger(minutes=5)
    scheduler.add_job(refresh_prices_job, trigger=price_trigger, id="refresh_prices", replace_existing=True)
    news_trigger = IntervalTrigger(minutes=30)
    scheduler.add_job(refresh_news_job, trigger=news_trigger, id="refresh_news", replace_existing=True)
    split_trigger = CronTrigger(day_of_week="sun", hour=3, minute=0)
    scheduler.add_job(
        auto_apply_splits_job,
        trigger=split_trigger,
        id="auto_stock_splits",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(
        "Background scheduler started with daily snapshot, price refresh, news, and auto-split jobs"
    )


def shutdown_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
    logger.info("Background scheduler shut down")
