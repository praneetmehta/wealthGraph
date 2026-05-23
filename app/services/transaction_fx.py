from datetime import date, datetime, timezone
from typing import Optional, Tuple

from app.models.models import Transaction
from app.services.currency_conversion import CurrencyConversionService

_fx = CurrencyConversionService()


async def normalize_transaction_price(
    *,
    purchase_price: float,
    purchase_currency: str,
    native_currency: str,
    trade_date: Optional[date] = None,
) -> Tuple[float, str, Optional[str], Optional[float], Optional[float], Optional[date]]:
    """
    Convert purchase price to native currency at transaction-day rate.

    Returns:
        native_price, stored_native_currency, purchase_currency, purchase_price,
        fx_rate, fx_effective_date
    """
    purchase = purchase_currency.strip().upper()
    native = native_currency.strip().upper()
    on_date = trade_date or date.today()

    if purchase == native:
        return purchase_price, native, None, None, None, None

    native_price, fx_rate, effective = await _fx.convert_on_date(
        purchase_price, purchase, native, on_date
    )
    return native_price, native, purchase, purchase_price, fx_rate, effective


async def build_transaction_row(
    *,
    asset_id: int,
    transaction_type: str,
    quantity: float,
    purchase_price: float,
    purchase_currency: str,
    native_currency: str,
    note: Optional[str] = None,
    trade_date: Optional[date] = None,
    transaction_timestamp: Optional[datetime] = None,
    realised_pnl: Optional[float] = None,
) -> Transaction:
    """Create a Transaction with native price + optional purchase FX audit fields."""
    (
        native_price,
        stored_native,
        orig_ccy,
        orig_price,
        fx_rate,
        fx_date,
    ) = await normalize_transaction_price(
        purchase_price=purchase_price,
        purchase_currency=purchase_currency,
        native_currency=native_currency,
        trade_date=trade_date,
    )

    timestamp = transaction_timestamp
    if timestamp is None and trade_date is not None:
        timestamp = datetime.combine(trade_date, datetime.min.time(), tzinfo=timezone.utc)

    tx = Transaction(
        asset_id=asset_id,
        transaction_type=transaction_type,
        quantity=quantity,
        price_per_unit=native_price,
        currency=stored_native,
        purchase_currency=orig_ccy,
        purchase_price=orig_price,
        fx_rate=fx_rate,
        fx_date=fx_date,
        note=note,
        realised_pnl=realised_pnl,
    )
    if timestamp is not None:
        tx.timestamp = timestamp
    return tx
