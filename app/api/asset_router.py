import asyncio
import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status, UploadFile, File
from fastapi.responses import StreamingResponse
from jose import JWTError, jwt
from sqlmodel import Session, select
from app.db.session import get_session
from app.db.config import settings
from app.models.models import Asset, Transaction, User
from app.auth.security import get_current_active_user
from app.services.position_math import normalize_sell_quantity
from app.modules.crypto import CryptoModule
from app.services.price_stream import PriceStreamManager
from app.schemas.assets import (
    AssetCreate, AssetUpdate, AssetValueResponse,
    AssetCreateResponse, TransactionCreate, TransactionResponse, ResolveNameRequest,
    ResolveNativeCurrencyRequest,
    CashCurrentValueUpdate, CashCurrentValueResponse,
    ManualCurrentValueUpdate, CurrentValueUpdateResponse,
    TransactionUpdate,
    BatchTransactionCreate, BatchTransactionResponse, BatchTransactionResultItem,
)
from app.services.currency_conversion import CurrencyConversionService
from app.schemas.csv_import import (
    CsvImportAnalyzeResponse,
    CsvImportCommitResponse,
    CsvImportMappingRequest,
    CsvImportPreviewResponse,
    CsvImportStudioAnalyzeResponse,
    CsvImportStudioPreviewResponse,
    CsvImportStudioRequest,
    ImportBatchFinalizeRequest,
    ImportBatchFinalizeResponse,
)
from app.services.csv_import_service import analyze_csv, build_preview_rows, commit_import
from app.services.import_batch_service import finalize_import_batch, undo_import_batch
from app.services.csv_import_studio_service import (
    analyze_import_studio,
    commit_import_studio,
    preview_import_studio,
)
from app.services.transaction_fx import build_transaction_row, normalize_transaction_price
from app.services.transaction_import_hash import (
    compute_transaction_import_hash,
    get_user_import_hashes,
)
from app.services.registry import registry

logger = logging.getLogger(__name__)
from app.constants.asset_taxonomy import (
    get_invested_native,
    get_modules_payload,
    get_taxonomy_payload,
    get_value_field,
    is_quantity_module,
    is_balance_module,
    MANUAL_ALLOCATION_CATEGORIES,
    normalize_manual_category,
)
from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES, valuation_metadata
from app.services.yfinance_client import qualify_yfinance_metadata

from datetime import date, datetime, timezone
from typing import List, Dict, Any, Optional, Tuple

router = APIRouter(prefix="/assets", tags=["assets"])
_fx = CurrencyConversionService()


async def _auto_apply_splits_after_tx(
    session: Session,
    user_id: int,
    asset: Asset,
    *,
    as_of: Optional[datetime] = None,
) -> None:
    """Fetch and apply Yahoo stock splits after a transaction change."""
    if asset.id is None or asset.module_type not in YFINANCE_MODULE_TYPES:
        return
    from app.services.corporate_action_service import auto_apply_splits_for_asset_after_transaction

    try:
        await auto_apply_splits_for_asset_after_transaction(
            session,
            user_id,
            asset.id,
            as_of=as_of,
        )
    except Exception:
        logger.warning("Auto stock split failed for asset %s", asset.id, exc_info=True)


# ── Helpers ────────────────────────────────────────────────────────────────

def _transaction_amount(module_type: str, metadata: dict) -> Tuple[float, float]:
    """Map module metadata to (quantity, price_per_unit) for transaction rows."""
    if module_type == "manual":
        purchase = metadata.get("purchase_value", metadata.get("value", 0.0))
        return 1.0, float(purchase)
    if is_quantity_module(module_type):
        return float(metadata.get("quantity", 0.0)), float(metadata.get("buy_price", 0.0))
    field = get_value_field(module_type)
    if field:
        return 1.0, float(metadata.get(field, 0.0))
    raise HTTPException(status_code=400, detail=f"Unsupported module type: {module_type}")


def _position_size(module_type: str, metadata: dict) -> float:
    """Current position units or balance used for sell validation."""
    if is_quantity_module(module_type):
        return float(metadata.get("quantity", 0.0))
    field = get_value_field(module_type)
    if field:
        return float(metadata.get(field, 0.0))
    return 0.0


def _cash_current_balance(metadata: dict) -> float:
    field = get_value_field("cash")
    if not field:
        return 0.0
    return float((metadata or {}).get(field, 0.0))


async def _apply_cash_current_value(
    asset: Asset,
    new_balance: float,
    purchase_currency: str,
    note: Optional[str],
    trade_date: Optional[date],
) -> Tuple[dict, Transaction]:
    """Record the buy/sell implied by a cash balance change."""
    metadata = dict(asset.asset_metadata or {})
    current = _cash_current_balance(metadata)
    if new_balance == current:
        raise HTTPException(status_code=422, detail="Current value is unchanged")

    tx_type = "buy" if new_balance > current else "sell"
    amount = abs(new_balance - current)
    tx = await build_transaction_row(
        asset_id=asset.id,
        transaction_type=tx_type,
        quantity=1.0,
        purchase_price=amount,
        purchase_currency=purchase_currency,
        native_currency=asset.currency,
        note=note,
        trade_date=trade_date,
    )
    new_metadata, realised_pnl = _apply_position_change(
        "cash", metadata, tx_type, 1.0, tx.price_per_unit
    )
    tx.realised_pnl = realised_pnl
    return new_metadata, tx


def _apply_buy(metadata: dict, qty: float, price: float) -> dict:
    """Return a copy of metadata with quantity and buy_price updated using WACM."""
    meta = dict(metadata)
    old_qty = float(meta.get("quantity", 0.0))
    old_cost = float(meta.get("buy_price", 0.0))
    new_qty = old_qty + qty
    new_cost = ((old_qty * old_cost) + (qty * price)) / new_qty if new_qty else 0.0
    meta["quantity"] = new_qty
    meta["buy_price"] = round(new_cost, 8)
    return meta


def _apply_value_buy(metadata: dict, field: str, amount: float) -> dict:
    meta = dict(metadata)
    meta[field] = round(float(meta.get(field, 0.0)) + amount, 8)
    return meta


def _apply_value_sell(metadata: dict, field: str, amount: float) -> dict:
    meta = dict(metadata)
    current = float(meta.get(field, 0.0))
    effective = normalize_sell_quantity(amount, current)
    if effective is None:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient balance: have {current}, requested {amount}",
        )
    meta[field] = round(current - effective, 8)
    return meta


def _apply_manual_position_change(
    metadata: dict,
    transaction_type: str,
    amount: float,
) -> Tuple[dict, Optional[float]]:
    """Apply buy/sell to manual assets with separate purchase and current value."""
    if transaction_type not in ("buy", "sell"):
        raise HTTPException(status_code=400, detail="transaction_type must be buy or sell")

    meta = dict(metadata)
    purchase = float(meta.get("purchase_value", 0.0))
    current = float(meta.get("value", 0.0))
    delta = float(amount)

    if transaction_type == "buy":
        meta["purchase_value"] = round(purchase + delta, 8)
        meta["value"] = round(current + delta, 8)
        return meta, None

    if current <= 0:
        raise HTTPException(status_code=400, detail="Insufficient balance to withdraw")
    effective = normalize_sell_quantity(delta, current)
    if effective is None:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient balance: have {current}, requested {delta}",
        )
    cost_ratio = (purchase / current) if current > 0 else 0.0
    cost_removed = effective * cost_ratio
    realised_pnl = effective - cost_removed
    meta["value"] = round(current - effective, 8)
    meta["purchase_value"] = round(max(0.0, purchase - cost_removed), 8)
    return meta, round(realised_pnl, 8)


def _apply_position_change(
    module_type: str,
    metadata: dict,
    transaction_type: str,
    qty: float,
    price: float,
) -> Tuple[dict, Optional[float]]:
    """Apply a buy/sell to position metadata. Returns (new_metadata, realised_pnl)."""
    if module_type == "manual":
        return _apply_manual_position_change(metadata, transaction_type, qty * price)

    if transaction_type not in ("buy", "sell"):
        raise HTTPException(status_code=400, detail="transaction_type must be buy or sell")

    if is_quantity_module(module_type):
        if transaction_type == "buy":
            return _apply_buy(metadata, qty, price), None

        current_qty = float(metadata.get("quantity", 0.0))
        effective_qty = normalize_sell_quantity(qty, current_qty)
        if effective_qty is None:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient position: have {current_qty}, selling {qty}",
            )
        avg_cost = float(metadata.get("buy_price", 0.0))
        realised_pnl = (price - avg_cost) * effective_qty
        meta = dict(metadata)
        meta["quantity"] = round(current_qty - effective_qty, 8)
        return meta, round(realised_pnl, 8)

    field = get_value_field(module_type)
    if not field:
        raise HTTPException(status_code=400, detail=f"Unsupported module type: {module_type}")
    delta = qty * price
    if transaction_type == "buy":
        return _apply_value_buy(metadata, field, delta), None
    return _apply_value_sell(metadata, field, delta), None


def _recompute_manual_position(metadata: dict, transactions: list) -> dict:
    """Rebuild manual cost basis from transactions; keep mark-to-market adjustment."""
    meta = dict(metadata or {})
    replay = {"purchase_value": 0.0, "value": 0.0}
    for tx in sorted(transactions, key=lambda t: t.timestamp):
        replay, _ = _apply_manual_position_change(
            replay,
            tx.transaction_type,
            tx.quantity * tx.price_per_unit,
        )

    if not transactions:
        return meta

    adjustment = float(meta.get("value_adjustment", 0.0))
    meta["purchase_value"] = round(replay["purchase_value"], 8)
    meta["value"] = round(replay["value"] + adjustment, 8)
    return meta


def _sync_asset_metadata_from_transactions(
    asset: Asset,
    transactions: list,
    session: Session,
) -> dict:
    """Replay transactions into asset metadata and refresh sell P&L on rows."""
    metadata = dict(asset.asset_metadata or {})
    module_type = asset.module_type

    if module_type == "manual":
        if "value_adjustment" not in metadata:
            metadata["value_adjustment"] = _manual_value_adjustment(metadata, transactions)
        running = {"purchase_value": 0.0, "value": 0.0}
        for tx in sorted(transactions, key=lambda t: t.timestamp):
            running, pnl = _apply_manual_position_change(
                running,
                tx.transaction_type,
                tx.quantity * tx.price_per_unit,
            )
            tx.realised_pnl = pnl if tx.transaction_type == "sell" else None
            session.add(tx)
        metadata["purchase_value"] = round(running["purchase_value"], 8)
        adjustment = float(metadata.get("value_adjustment", 0.0))
        metadata["value"] = round(running["value"] + adjustment, 8)
        return metadata

    if is_quantity_module(module_type):
        qty = 0.0
        avg_cost = 0.0
        for tx in sorted(transactions, key=lambda t: t.timestamp):
            if tx.transaction_type == "buy":
                new_qty = qty + tx.quantity
                avg_cost = (
                    ((qty * avg_cost) + (tx.quantity * tx.price_per_unit)) / new_qty
                    if new_qty
                    else 0.0
                )
                qty = new_qty
                tx.realised_pnl = None
            elif tx.transaction_type == "sell":
                effective_qty = normalize_sell_quantity(tx.quantity, qty)
                if effective_qty is None:
                    effective_qty = 0.0
                tx.realised_pnl = round((tx.price_per_unit - avg_cost) * effective_qty, 8)
                qty = max(0.0, qty - tx.quantity)
            session.add(tx)
        metadata["quantity"] = round(qty, 8)
        metadata["buy_price"] = round(avg_cost, 8)
        return metadata

    return _recompute_position(metadata, transactions, module_type)


def _manual_value_adjustment(metadata: dict, transactions: list) -> float:
    """Mark-to-market delta above the transaction-replayed current value."""
    replay = {"purchase_value": 0.0, "value": 0.0}
    for tx in sorted(transactions, key=lambda t: t.timestamp):
        replay, _ = _apply_manual_position_change(
            replay,
            tx.transaction_type,
            tx.quantity * tx.price_per_unit,
        )
    current = float(metadata.get("value", replay["value"]))
    return round(current - replay["value"], 8)


def _recompute_position(metadata: dict, transactions: list, module_type: str) -> dict:
    """Replay transactions to rebuild position metadata for the module type."""
    if module_type == "manual":
        return _recompute_manual_position(metadata, transactions)

    if is_balance_module(module_type):
        field = get_value_field(module_type)
        if not field:
            return dict(metadata)
        meta = dict(metadata)
        total = 0.0
        for tx in sorted(transactions, key=lambda t: t.timestamp):
            delta = tx.quantity * tx.price_per_unit
            if tx.transaction_type == "buy":
                total += delta
            elif tx.transaction_type == "sell":
                total -= delta
        meta[field] = round(max(0.0, total), 8)
        return meta

    meta = dict(metadata)
    qty = 0.0
    avg_cost = 0.0
    for tx in sorted(transactions, key=lambda t: t.timestamp):
        if tx.transaction_type == "buy":
            new_qty = qty + tx.quantity
            avg_cost = ((qty * avg_cost) + (tx.quantity * tx.price_per_unit)) / new_qty if new_qty else 0.0
            qty = new_qty
        elif tx.transaction_type == "sell":
            qty = max(0.0, qty - tx.quantity)
    meta["quantity"] = round(qty, 8)
    meta["buy_price"] = round(avg_cost, 8)
    return meta


def _apply_native_price_to_metadata(module_type: str, metadata: dict, native_price: float) -> dict:
    meta = dict(metadata)
    if module_type == "manual":
        meta["purchase_value"] = native_price
        if meta.get("value") is None:
            meta["value"] = native_price
        return meta
    if is_quantity_module(module_type):
        meta["buy_price"] = native_price
    else:
        field = get_value_field(module_type)
        if field:
            meta[field] = native_price
    return meta


async def _resolve_native_currency(module, module_type: str, metadata: dict, purchase_currency: str) -> str:
    purchase = purchase_currency.strip().upper()
    if is_quantity_module(module_type):
        meta = valuation_metadata(metadata, purchase)
        if module_type in YFINANCE_MODULE_TYPES:
            return await module.resolve_native_currency(meta, purchase_currency=purchase)
        return await module.resolve_native_currency(meta)
    return purchase


@router.post("/resolve-native-currency")
async def resolve_native_currency(
    data: ResolveNativeCurrencyRequest,
    current_user: User = Depends(get_current_active_user),
):
    """Returns the instrument's native quote currency for stock/crypto modules."""
    try:
        module = registry.get_module(data.module_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    native = await _resolve_native_currency(
        module, data.module_type, data.metadata, purchase_currency="USD"
    )
    return {"native_currency": native}


def _validate_asset_submission(module, metadata: dict, currency: str) -> None:
    """Reject incomplete or invalid asset/transaction payloads before persisting."""
    from app.services.currency_codes import is_valid_currency_code

    errors: list[str] = []
    code = (currency or "").strip().upper()
    if not is_valid_currency_code(code):
        errors.append("Currency must be a valid ISO 4217 code (e.g. USD, EUR, INR)")

    for field_def in module.get_input_schema():
        field = field_def["field"]
        label = field_def.get("label", field)
        ftype = field_def.get("type", "string")
        if field_def.get("required") is False:
            continue
        value = metadata.get(field)

        if ftype == "string":
            if not str(value or "").strip():
                errors.append(f"{label} is required")
            continue

        if ftype == "number":
            if value is None or str(value).strip() == "":
                errors.append(f"{label} is required")
                continue
            try:
                num = float(value)
            except (TypeError, ValueError):
                errors.append(f"{label} must be a valid number")
                continue
            if num <= 0:
                errors.append(f"{label} must be greater than zero")

    if getattr(module, "asset_type", None) == "mutual_fund":
        scheme = str(metadata.get("scheme_code") or "").strip()
        ticker = str(metadata.get("ticker") or "").strip()
        if not scheme and not ticker:
            errors.append("AMFI Scheme Code or US Fund Symbol is required")

    if errors:
        raise HTTPException(status_code=422, detail=errors)



@router.get("/asset-types", response_model=Dict[str, Any])
async def get_asset_types(
    current_user: User = Depends(get_current_active_user)
):
    """Returns module schemas, metadata, and the asset class taxonomy."""
    registered = registry.registered_types
    modules: Dict[str, Any] = {}
    module_meta = get_modules_payload(registered)

    for asset_type in registered:
        module = registry.get_module(asset_type)
        meta = module_meta.get(asset_type, {})
        modules[asset_type] = {
            "schema": module.get_input_schema(),
            "refresh_interval": module.refresh_interval,
            **meta,
        }

    return {
        "modules": modules,
        "taxonomy": get_taxonomy_payload(registered),
    }


@router.post("/resolve-name")
async def resolve_asset_name(
    data: ResolveNameRequest,
    current_user: User = Depends(get_current_active_user),
):
    """Returns the auto-derived display name for a given module type + metadata."""
    try:
        module = registry.get_module(data.module_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    name = await module.get_display_name(data.metadata)
    return {"name": name}


@router.post("/", response_model=AssetCreateResponse)
async def create_asset(
    asset_data: AssetCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user)
):
    """
    Creates a new asset position or adds a buy transaction to an existing one.

    - If the module has an identifier_key and a matching asset already exists for
      this user, the submission is recorded as a buy transaction and the existing
      asset's metadata is updated via weighted average cost method.
    - If no match exists, a new asset and its first transaction are created.
    - Modules that return None from get_identifier_key() (manual, liability) always
      create a new independent asset.
    """
    try:
        module = registry.get_module(asset_data.module_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    metadata = dict(asset_data.metadata or {})
    purchase_currency = asset_data.currency.strip().upper()
    if asset_data.module_type in YFINANCE_MODULE_TYPES:
        metadata = qualify_yfinance_metadata(metadata, purchase_currency)
    _validate_asset_submission(module, metadata, asset_data.currency)
    identifier_key = module.get_identifier_key(metadata)
    qty, purchase_price = _transaction_amount(asset_data.module_type, metadata)

    if identifier_key is not None:
        stmt = select(Asset).where(
            Asset.user_id == current_user.id,
            Asset.module_type == asset_data.module_type,
            Asset.identifier_key == identifier_key,
        )
        existing = session.exec(stmt).first()

        if existing:
            native_currency = existing.currency
            if asset_data.module_type == "cash":
                new_metadata, tx = await _apply_cash_current_value(
                    existing,
                    purchase_price,
                    purchase_currency,
                    asset_data.note,
                    asset_data.trade_date,
                )
                existing.asset_metadata = new_metadata
                session.add(tx)
                session.add(existing)
                session.commit()
                session.refresh(existing)
                session.refresh(tx)
                return AssetCreateResponse(
                    asset=existing.model_dump(),
                    action="transaction_added",
                )

            tx = await build_transaction_row(
                asset_id=existing.id,
                transaction_type="buy",
                quantity=qty,
                purchase_price=purchase_price,
                purchase_currency=purchase_currency,
                native_currency=native_currency,
                note=asset_data.note,
                trade_date=asset_data.trade_date,
            )
            existing.asset_metadata = _apply_buy(
                existing.asset_metadata, qty, tx.price_per_unit
            )
            session.add(tx)
            session.add(existing)
            session.flush()
            await _auto_apply_splits_after_tx(session, current_user.id, existing)
            session.commit()
            session.refresh(existing)
            return AssetCreateResponse(
                asset=existing.model_dump(),
                action="transaction_added",
            )

    native_currency = await _resolve_native_currency(
        module, asset_data.module_type, metadata, purchase_currency
    )
    tx_row = await build_transaction_row(
        asset_id=0,
        transaction_type="buy",
        quantity=qty,
        purchase_price=purchase_price,
        purchase_currency=purchase_currency,
        native_currency=native_currency,
        note=asset_data.note,
        trade_date=asset_data.trade_date,
    )
    metadata = _apply_native_price_to_metadata(
        asset_data.module_type, metadata, tx_row.price_per_unit
    )
    if asset_data.module_type == "manual":
        current_value = float(asset_data.metadata.get("value", tx_row.price_per_unit))
        metadata["value"] = current_value
        metadata["value_adjustment"] = round(current_value - float(metadata.get("purchase_value", 0.0)), 8)
        metadata["category"] = normalize_manual_category(metadata.get("category"))

    display_name = await module.get_display_name(metadata)
    new_asset = Asset(
        user_id=current_user.id,
        module_type=asset_data.module_type,
        friendly_name=display_name or asset_data.module_type.title(),
        currency=native_currency,
        identifier_key=identifier_key,
        asset_metadata=metadata,
    )
    session.add(new_asset)
    session.flush()

    tx_row.asset_id = new_asset.id
    session.add(tx_row)
    session.flush()
    await _auto_apply_splits_after_tx(session, current_user.id, new_asset)
    session.commit()
    session.refresh(new_asset)
    return AssetCreateResponse(
        asset=new_asset.model_dump(),
        action="asset_created",
    )


@router.get("/", response_model=List[Asset])
async def list_assets(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user)
):
    """Lists all assets belonging to the authenticated user."""
    statement = select(Asset).where(Asset.user_id == current_user.id)
    return session.exec(statement).all()


@router.patch("/{asset_id}", response_model=Asset)
async def update_asset(
    asset_id: int,
    body: AssetUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Update user-editable asset fields such as the display name or manual category."""
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    if body.friendly_name is not None:
        friendly_name = body.friendly_name.strip()
        if not friendly_name:
            raise HTTPException(status_code=422, detail="Display name cannot be empty")
        asset.friendly_name = friendly_name

    if body.category is not None:
        if asset.module_type != "manual":
            raise HTTPException(status_code=400, detail="Category applies to Other assets only")
        normalized = body.category.strip()
        if normalized not in MANUAL_ALLOCATION_CATEGORIES:
            raise HTTPException(status_code=422, detail="Invalid category")
        metadata = dict(asset.asset_metadata or {})
        metadata["category"] = normalized
        asset.asset_metadata = metadata

    session.add(asset)
    session.commit()
    session.refresh(asset)
    return asset


@router.post("/{asset_id}/current-value", response_model=CurrentValueUpdateResponse)
async def update_asset_current_value(
    asset_id: int,
    body: CashCurrentValueUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Update a cash account by setting its current balance; infers deposit or withdraw."""
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.module_type != "cash":
        raise HTTPException(status_code=400, detail="Use /manual-current-value for Other assets")

    purchase_currency = body.currency.strip().upper()
    new_metadata, tx = await _apply_cash_current_value(
        asset,
        body.balance,
        purchase_currency,
        body.note,
        body.trade_date,
    )
    asset.asset_metadata = new_metadata
    session.add(tx)
    session.add(asset)
    session.commit()
    session.refresh(asset)
    session.refresh(tx)
    return CurrentValueUpdateResponse(
        asset=asset.model_dump(),
        transaction=TransactionResponse.model_validate(tx.model_dump()),
        action="transaction_added",
    )


@router.post("/{asset_id}/manual-current-value", response_model=CurrentValueUpdateResponse)
async def update_manual_current_value(
    asset_id: int,
    body: ManualCurrentValueUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Update current value on a manual (Other) asset without changing purchase cost."""
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.module_type != "manual":
        raise HTTPException(status_code=400, detail="Manual current value updates apply to Other assets only")

    metadata = dict(asset.asset_metadata or {})
    remaining = session.exec(
        select(Transaction).where(Transaction.asset_id == asset_id)
    ).all()
    replay = {"purchase_value": 0.0, "value": 0.0}
    for tx in sorted(remaining, key=lambda t: t.timestamp):
        replay, _ = _apply_manual_position_change(
            replay,
            tx.transaction_type,
            tx.quantity * tx.price_per_unit,
        )
    metadata["value"] = round(body.value, 8)
    metadata["value_adjustment"] = round(body.value - replay["value"], 8)
    if body.note:
        metadata["last_value_note"] = body.note.strip()
    asset.asset_metadata = metadata
    session.add(asset)
    session.commit()
    session.refresh(asset)
    return CurrentValueUpdateResponse(
        asset=asset.model_dump(),
        transaction=None,
        action="value_updated",
    )


@router.patch("/{asset_id}/transactions/{tx_id}", response_model=TransactionResponse)
async def update_transaction(
    asset_id: int,
    tx_id: int,
    body: TransactionUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Edit an existing transaction and replay position metadata."""
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    tx = session.exec(
        select(Transaction).where(Transaction.id == tx_id, Transaction.asset_id == asset_id)
    ).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=422, detail="No fields to update")

    tx_type = updates.get("transaction_type", tx.transaction_type)
    quantity = updates.get("quantity", tx.quantity)
    purchase_price = updates.get("price_per_unit", tx.purchase_price or tx.price_per_unit)
    purchase_currency = (updates.get("currency") or tx.purchase_currency or tx.currency).strip().upper()
    trade_date = updates.get("trade_date")
    if trade_date is None and tx.fx_date:
        trade_date = tx.fx_date
    elif trade_date is None and tx.timestamp:
        trade_date = tx.timestamp.date()

    if quantity <= 0 or purchase_price <= 0:
        raise HTTPException(status_code=422, detail="Quantity and price must be greater than zero")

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
        native_currency=asset.currency,
        trade_date=trade_date,
    )

    tx.transaction_type = tx_type
    tx.quantity = quantity
    tx.price_per_unit = native_price
    tx.currency = stored_native
    tx.purchase_currency = orig_ccy
    tx.purchase_price = orig_price
    tx.fx_rate = fx_rate
    tx.fx_date = fx_date
    if "note" in updates:
        tx.note = updates["note"]
    if trade_date is not None:
        tx.timestamp = datetime.combine(trade_date, datetime.min.time(), tzinfo=timezone.utc)

    session.add(tx)
    session.flush()

    remaining = session.exec(
        select(Transaction).where(Transaction.asset_id == asset_id)
    ).all()
    asset.asset_metadata = _sync_asset_metadata_from_transactions(asset, remaining, session)
    session.add(asset)
    session.flush()
    await _auto_apply_splits_after_tx(
        session,
        current_user.id,
        asset,
        as_of=tx.timestamp,
    )
    session.commit()
    session.refresh(tx)
    return tx


@router.get("/current-values", response_model=List[AssetValueResponse])
async def get_asset_current_values(
    display_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user)
):
    """Computes live current values for all user assets, optionally converted for display."""
    statement = select(Asset).where(Asset.user_id == current_user.id)
    assets = session.exec(statement).all()
    display = (display_currency or settings.DEFAULT_CURRENCY).upper()

    # Batch-fetch all crypto prices in one request before the valuation loop
    crypto_coin_ids = [
        a.asset_metadata.get("coin_id", "").strip().lower()
        for a in assets
        if a.module_type == "crypto" and a.asset_metadata.get("coin_id")
    ]
    if crypto_coin_ids:
        await CryptoModule.prefetch_prices(crypto_coin_ids)

    from app.modules.mutual_fund import MutualFundModule
    from app.modules.yfinance_quote import YFINANCE_MODULE_TYPES, YFinanceQuoteModule, valuation_metadata

    yfinance_assets = [a for a in assets if a.module_type in YFINANCE_MODULE_TYPES]
    if yfinance_assets:
        await YFinanceQuoteModule.prefetch_prices([], quotes=[
            (
                str((a.asset_metadata or {}).get("ticker") or a.identifier_key or "").strip(),
                a.currency if a.currency else None,
            )
            for a in yfinance_assets
            if str((a.asset_metadata or {}).get("ticker") or a.identifier_key or "").strip()
        ])

    mf_scheme_codes = [
        str(a.asset_metadata.get("scheme_code", "")).strip()
        for a in assets
        if a.module_type == "mutual_fund" and a.asset_metadata.get("scheme_code")
    ]
    if mf_scheme_codes:
        await MutualFundModule.prefetch_navs(mf_scheme_codes)

    us_mf_assets = [
        a for a in assets
        if a.module_type == "mutual_fund"
        and a.asset_metadata.get("ticker")
        and not a.asset_metadata.get("scheme_code")
    ]
    if us_mf_assets:
        await YFinanceQuoteModule.prefetch_prices([], quotes=[
            (
                str(a.asset_metadata.get("ticker", "")).strip(),
                a.currency if a.currency else None,
            )
            for a in us_mf_assets
        ])

    results = []
    for asset in assets:
        try:
            module = registry.get_module(asset.module_type)
            meta = valuation_metadata(asset.asset_metadata or {}, asset.currency)
            current_value = await module.calculate_value(meta)
            refresh_interval = module.refresh_interval

            metadata = asset.asset_metadata or {}
            invested_amount = get_invested_native(
                asset.module_type,
                metadata,
                current_value,
            )

            native_current = current_value
            native_invested = invested_amount
            native_gain = native_current - native_invested
            gain = native_gain

            if display != asset.currency:
                current_value = await _fx.convert(current_value, asset.currency, display)
                invested_amount = await _fx.convert(invested_amount, asset.currency, display)
                gain = current_value - invested_amount

            gain_pct = (gain / invested_amount * 100) if invested_amount != 0 else 0.0

            if native_current == 0 and native_invested == 0:
                continue

            quantity = float(metadata.get("quantity") or 0.0)
            unit_price = (native_current / quantity) if quantity > 0 else 0.0

            results.append(AssetValueResponse(
                asset_id=asset.id,
                module_type=asset.module_type,
                friendly_name=asset.friendly_name,
                currency=asset.currency,
                current_value=current_value,
                invested_amount=invested_amount,
                gain=gain,
                gain_pct=gain_pct,
                refresh_interval=refresh_interval,
                native_current_value=native_current,
                native_invested_amount=native_invested,
                native_gain=native_gain,
                display_currency=display,
                unit_price=round(unit_price, 6),
            ))
        except Exception:
            logger.exception("Failed to calculate value for asset %s", asset.id)
            metadata = asset.asset_metadata or {}
            invested_amount = get_invested_native(
                asset.module_type,
                metadata,
                0.0,
            )
            if invested_amount <= 0:
                continue
            current_value = 0.0
            invested_amount_display = invested_amount
            gain = -invested_amount
            gain_pct = -100.0 if invested_amount else 0.0
            if display != asset.currency:
                current_value = 0.0
                invested_amount_display = await _fx.convert(
                    invested_amount, asset.currency, display
                )
                gain = -invested_amount_display
            quantity = float(metadata.get("quantity") or 0.0)
            results.append(AssetValueResponse(
                asset_id=asset.id,
                module_type=asset.module_type,
                friendly_name=asset.friendly_name,
                currency=asset.currency,
                current_value=current_value,
                invested_amount=invested_amount_display,
                gain=gain,
                gain_pct=gain_pct,
                refresh_interval=registry.get_module(asset.module_type).refresh_interval,
                native_current_value=0.0,
                native_invested_amount=invested_amount,
                native_gain=-invested_amount,
                display_currency=display,
                unit_price=0.0,
            ))
            continue

    return results


@router.get("/events/prices")
async def price_events(
    request: Request,
    token: str = Query(...),
    session: Session = Depends(get_session),
):
    """SSE endpoint that broadcasts price updates to connected clients."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = session.exec(select(User).where(User.username == username)).first()
    if user is None:
        raise credentials_exception

    queue = asyncio.Queue(maxsize=10)
    await PriceStreamManager.add_client(queue)

    async def generator():
        try:
            while not PriceStreamManager.is_shutting_down():
                if await request.is_disconnected():
                    break
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=1.0)
                    if data is PriceStreamManager.SHUTDOWN:
                        yield f"data: {json.dumps({'type': 'shutdown'})}\n\n"
                        break
                    yield f"data: {json.dumps(data)}\n\n"
                except asyncio.TimeoutError:
                    if PriceStreamManager.is_shutting_down() or await request.is_disconnected():
                        break
                    yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"
                except asyncio.CancelledError:
                    break
        finally:
            await PriceStreamManager.remove_client(queue)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{asset_id}/transactions", response_model=List[TransactionResponse])
async def list_transactions(
    asset_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user)
):
    """Returns the full transaction history for a single asset."""
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    txs = session.exec(
        select(Transaction).where(Transaction.asset_id == asset_id)
        .order_by(Transaction.timestamp)
    ).all()
    return txs


@router.post("/{asset_id}/transactions", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def record_transaction(
    asset_id: int,
    body: TransactionCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user)
):
    """
    Records a buy or sell transaction against an existing asset.
    Updates position metadata and computes realised P&L on sells where applicable.
    """
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    if body.quantity <= 0 or body.price_per_unit <= 0:
        raise HTTPException(status_code=422, detail="Quantity and price must be greater than zero")

    purchase_currency = body.currency.strip().upper()
    tx_row = await build_transaction_row(
        asset_id=asset.id,
        transaction_type=body.transaction_type,
        quantity=body.quantity,
        purchase_price=body.price_per_unit,
        purchase_currency=purchase_currency,
        native_currency=asset.currency,
        note=body.note,
        trade_date=body.trade_date,
    )

    metadata = asset.asset_metadata or {}
    new_metadata, realised_pnl = _apply_position_change(
        asset.module_type,
        metadata,
        body.transaction_type,
        body.quantity,
        tx_row.price_per_unit,
    )
    tx_row.realised_pnl = realised_pnl
    asset.asset_metadata = new_metadata

    session.add(tx_row)
    session.add(asset)
    session.flush()
    await _auto_apply_splits_after_tx(
        session,
        current_user.id,
        asset,
        as_of=tx_row.timestamp,
    )
    session.commit()
    session.refresh(tx_row)
    return tx_row


@router.post("/{asset_id}/transactions/batch", response_model=BatchTransactionResponse)
async def record_transactions_batch(
    asset_id: int,
    body: BatchTransactionCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Mass-insert transactions for one asset; skips rows whose import hash already exists."""
    if body.asset_id != asset_id:
        raise HTTPException(status_code=400, detail="asset_id in body must match URL")
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    existing_hashes = get_user_import_hashes(session, current_user.id)
    created = 0
    dupes = 0
    errors: List[str] = []
    items: List[BatchTransactionResultItem] = []

    for idx, item in enumerate(body.items):
        if item.quantity <= 0 or item.price_per_unit <= 0:
            errors.append(f"Item {idx}: quantity and price must be positive")
            items.append(BatchTransactionResultItem(index=idx, status="error", error="Invalid quantity or price"))
            continue

        trade_date = item.trade_date or date.today()
        meta = asset.asset_metadata or {}
        ident = str(meta.get("ticker") or meta.get("coin_id") or asset.identifier_key or asset.friendly_name)
        import_hash = compute_transaction_import_hash(
            module_type=asset.module_type,
            identifier=ident,
            transaction_type=item.transaction_type,
            quantity=item.quantity,
            price_per_unit=item.price_per_unit,
            currency=item.currency,
            trade_date=trade_date,
            note=item.note,
        )
        if import_hash in existing_hashes:
            dupes += 1
            items.append(
                BatchTransactionResultItem(
                    index=idx,
                    status="duplicate_skipped",
                    import_hash=import_hash,
                )
            )
            continue

        try:
            purchase_currency = item.currency.strip().upper()
            tx_row = await build_transaction_row(
                asset_id=asset.id,
                transaction_type=item.transaction_type,
                quantity=item.quantity,
                purchase_price=item.price_per_unit,
                purchase_currency=purchase_currency,
                native_currency=asset.currency,
                note=item.note,
                trade_date=item.trade_date,
            )
            metadata = asset.asset_metadata or {}
            new_metadata, realised_pnl = _apply_position_change(
                asset.module_type,
                metadata,
                item.transaction_type,
                item.quantity,
                tx_row.price_per_unit,
            )
            tx_row.realised_pnl = realised_pnl
            tx_row.import_hash = import_hash
            asset.asset_metadata = new_metadata
            session.add(tx_row)
            session.add(asset)
            session.flush()
            created += 1
            items.append(
                BatchTransactionResultItem(
                    index=idx,
                    status="created",
                    transaction_id=tx_row.id,
                    import_hash=import_hash,
                )
            )
        except Exception as exc:
            errors.append(f"Item {idx}: {exc}")
            items.append(BatchTransactionResultItem(index=idx, status="error", error=str(exc)))

    if created > 0:
        session.flush()
        await _auto_apply_splits_after_tx(session, current_user.id, asset)
    session.commit()
    return BatchTransactionResponse(
        created=created,
        duplicates_skipped=dupes,
        errors=errors,
        items=items,
    )


@router.delete("/{asset_id}/transactions/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    asset_id: int,
    tx_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user)
):
    """
    Deletes a transaction and recomputes the asset position from remaining transactions.
    If no transactions remain, the asset position is zeroed out (quantity=0).
    """
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    tx = session.exec(
        select(Transaction).where(Transaction.id == tx_id, Transaction.asset_id == asset_id)
    ).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    session.delete(tx)
    session.flush()  # remove from DB before re-querying

    # Recompute position from all remaining transactions
    remaining = session.exec(
        select(Transaction).where(Transaction.asset_id == asset_id)
    ).all()
    asset.asset_metadata = _sync_asset_metadata_from_transactions(asset, remaining, session)
    session.add(asset)
    session.commit()
    return None


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user)
):
    """Deletes a specific asset if it belongs to the user."""
    asset = session.exec(
        select(Asset).where(Asset.id == asset_id, Asset.user_id == current_user.id)
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    from app.services.asset_deletion import delete_asset_cascade

    delete_asset_cascade(session, asset)
    session.commit()
    return None


@router.post("/import/analyze", response_model=CsvImportAnalyzeResponse)
async def import_analyze_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
):
    """Upload a CSV and infer column-to-field mapping from headers and sample values."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")
    content = await file.read()
    if not content.strip():
        raise HTTPException(status_code=400, detail="CSV file is empty")
    try:
        return analyze_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/import/preview", response_model=CsvImportPreviewResponse)
async def import_preview_csv(
    body: CsvImportMappingRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Preview portfolio changes for mapped CSV rows before committing."""
    mapping = {col: field for col, field in body.mapping.items() if field != "skip"}
    if not mapping:
        raise HTTPException(status_code=400, detail="At least one column must be mapped")
    return await build_preview_rows(
        session,
        current_user.id,
        body.rows,
        body.mapping,
        default_module_type=body.default_module_type,
        default_currency=body.default_currency,
    )


@router.post("/import/commit", response_model=CsvImportCommitResponse)
async def import_commit_csv(
    body: CsvImportMappingRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Import mapped CSV rows as assets and transactions."""
    mapping = {col: field for col, field in body.mapping.items() if field != "skip"}
    if not mapping:
        raise HTTPException(status_code=400, detail="At least one column must be mapped")
    return await commit_import(
        session,
        current_user,
        body.rows,
        body.mapping,
        default_module_type=body.default_module_type,
        default_currency=body.default_currency,
    )


@router.post("/import/studio/analyze", response_model=CsvImportStudioAnalyzeResponse)
async def import_studio_analyze(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
):
    """Smart rule-based CSV analysis with Yahoo name→ticker resolution."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")
    content = await file.read()
    if not content.strip():
        raise HTTPException(status_code=400, detail="CSV file is empty")
    try:
        return await analyze_import_studio(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/import/studio/analyze/stream")
async def import_studio_analyze_stream(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
):
    """SSE stream for CSV analyze with incremental progress events."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")
    content = await file.read()
    if not content.strip():
        raise HTTPException(status_code=400, detail="CSV file is empty")

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        def on_progress(event: dict) -> None:
            queue.put_nowait(event)

        async def run_analyze() -> None:
            try:
                result = await analyze_import_studio(content, on_progress=on_progress)
                await queue.put({
                    "type": "complete",
                    "data": json.loads(result.model_dump_json()),
                })
            except ValueError as exc:
                await queue.put({"type": "error", "message": str(exc)})
            except Exception as exc:
                logger.exception("CSV analyze stream failed")
                await queue.put({"type": "error", "message": str(exc)})

        task = asyncio.create_task(run_analyze())

        try:
            while True:
                if await request.is_disconnected():
                    task.cancel()
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("type") in ("complete", "error"):
                        break
                except asyncio.TimeoutError:
                    if task.done() and queue.empty():
                        break
        finally:
            if not task.done():
                task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/import/studio/preview", response_model=CsvImportStudioPreviewResponse)
async def import_studio_preview(
    body: CsvImportStudioRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Refresh studio rows and import preview after user edits."""
    try:
        return await preview_import_studio(session, current_user.id, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/import/studio/commit", response_model=CsvImportCommitResponse)
async def import_studio_commit(
    body: CsvImportStudioRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Commit customized studio import selections."""
    try:
        return await commit_import_studio(session, current_user, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/import/studio/commit/stream")
async def import_studio_commit_stream(
    request: Request,
    body: CsvImportStudioRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """SSE stream for studio commit with incremental progress events."""
    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        def on_progress(event: dict) -> None:
            queue.put_nowait(event)

        async def run_commit() -> None:
            try:
                result = await commit_import_studio(
                    session, current_user, body, on_progress=on_progress
                )
                await queue.put({
                    "type": "complete",
                    "data": json.loads(result.model_dump_json()),
                })
            except ValueError as exc:
                await queue.put({"type": "error", "message": str(exc)})
            except Exception as exc:
                logger.exception("CSV commit stream failed")
                await queue.put({"type": "error", "message": str(exc)})

        task = asyncio.create_task(run_commit())

        try:
            while True:
                if await request.is_disconnected():
                    task.cancel()
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("type") in ("complete", "error"):
                        break
                except asyncio.TimeoutError:
                    if task.done() and queue.empty():
                        break
        finally:
            if not task.done():
                task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/import/batches/{batch_id}/undo", response_model=CsvImportCommitResponse)
async def undo_import_batch_route(
    batch_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Undo a CSV import batch — removes imported transactions and created assets."""
    result, err = await undo_import_batch(session, current_user, batch_id)
    if err == "not_found":
        raise HTTPException(status_code=404, detail="Import batch not found")
    if err == "already_undone":
        raise HTTPException(status_code=409, detail="Import batch was already undone")
    if err == "snapshot_busy":
        raise HTTPException(
            status_code=409,
            detail="Snapshot sync is still running — try undo again in a moment",
        )
    return result


@router.post("/import/batches/{batch_id}/finalize", response_model=ImportBatchFinalizeResponse)
async def finalize_import_batch_route(
    batch_id: int,
    body: ImportBatchFinalizeRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
):
    """Accept an import batch and optionally sync portfolio history snapshots."""
    result, err = finalize_import_batch(
        session,
        current_user,
        batch_id,
        rebuild_snapshots=body.rebuild_snapshots,
    )
    if err == "not_found":
        raise HTTPException(status_code=404, detail="Import batch not found")
    if err == "undone":
        raise HTTPException(status_code=409, detail="Import batch was undone")
    return ImportBatchFinalizeResponse(**result)
