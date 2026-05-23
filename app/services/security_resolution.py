"""Module-aware security identifier resolution for CSV import and studio."""

from __future__ import annotations

from typing import Callable, Optional, Tuple

ProgressFn = Callable[[dict], None]

from app.services.csv_import_service import IMPORTABLE_MODULES
from app.services.mf_scheme_resolution import (
    needs_scheme_resolution,
    prefetch_scheme_identifiers,
    resolve_scheme_from_cache,
    resolve_scheme_identifier,
    resolve_scheme_local,
)
from app.services.ticker_resolution import (
    needs_external_resolution,
    prefetch_security_identifiers as prefetch_yahoo_identifiers,
    resolve_identifier_from_cache as resolve_yahoo_from_cache,
    resolve_identifier_local as resolve_yahoo_local,
    resolve_security_identifier as resolve_yahoo_identifier,
)

YAHOO_MODULE_TYPES = frozenset({"stock", "etf", "commodities"})


def metadata_for_identifier(module_type: str, identifier: str) -> dict:
    """Build module metadata dict from a resolved identifier (same shape as manual entry)."""
    ident = (identifier or "").strip()
    meta: dict = {}
    if module_type == "crypto":
        meta["coin_id"] = ident.lower()
    elif module_type == "mutual_fund":
        if ident.isdigit():
            meta["scheme_code"] = ident
        else:
            meta["ticker"] = ident.upper()
    else:
        meta["ticker"] = ident.upper()
    return meta


async def display_name_for_identifier(module_type: str, identifier: str) -> str:
    """Resolve human-readable name from identifier (commit-time / manual entry)."""
    ident = (identifier or "").strip()
    if not ident or module_type not in IMPORTABLE_MODULES:
        return ident
    if module_type in YAHOO_MODULE_TYPES:
        from app.services.csv_import_field_mappers import is_likely_ticker_symbol

        if not is_likely_ticker_symbol(ident):
            return ident
    elif module_type == "mutual_fund":
        if not ident.isdigit():
            from app.services.csv_import_field_mappers import is_likely_ticker_symbol

            if not is_likely_ticker_symbol(ident):
                return ident
    try:
        from app.services.registry import registry

        module = registry.get_module(module_type)
        name = await module.get_display_name(metadata_for_identifier(module_type, ident))
        cleaned = (name or ident).strip()
        return cleaned or ident
    except Exception:
        return ident


async def resolve_identifier_for_module(
    value: str,
    *,
    module_type: str,
) -> Tuple[str, str, str, float]:
    """Resolve identifier using the pricing source appropriate for module_type."""
    if module_type == "mutual_fund":
        return await resolve_scheme_identifier(value)
    if module_type == "crypto":
        return resolve_yahoo_local(value, module_type_hint="crypto")
    return await resolve_yahoo_identifier(value, module_type_hint=module_type)


def resolve_from_cache(
    value: str,
    *,
    module_type: str,
) -> Optional[Tuple[str, str, str, float]]:
    if module_type == "mutual_fund":
        return resolve_scheme_from_cache(value)
    return resolve_yahoo_from_cache(value)


def resolve_local(value: str, *, module_type: str) -> Tuple[str, str, str, float]:
    if module_type == "mutual_fund":
        return resolve_scheme_local(value)
    return resolve_yahoo_local(value, module_type_hint=module_type)


def needs_resolution(value: str, *, module_type: str) -> bool:
    if module_type == "mutual_fund":
        return needs_scheme_resolution(value)
    return needs_external_resolution(value)


async def prefetch_for_module(
    values: list[str],
    *,
    module_type: str,
    on_progress: Optional[ProgressFn] = None,
) -> None:
    if module_type == "mutual_fund":
        await prefetch_scheme_identifiers(values, on_progress=on_progress)
    elif module_type in YAHOO_MODULE_TYPES:
        await prefetch_yahoo_identifiers(values, on_progress=on_progress)


async def prefetch_studio_securities(
    items: list[tuple[str, str]],
    *,
    on_progress: Optional[ProgressFn] = None,
) -> None:
    """
    Warm resolution caches grouped by module type.

    items: list of (module_type, raw_cell_value)
    """
    grouped: dict[str, list[str]] = {}
    for module_type, value in items:
        if module_type not in IMPORTABLE_MODULES:
            continue
        grouped.setdefault(module_type, []).append(value)

    ordered_types = [mt for mt in ("mutual_fund", "stock", "etf", "commodities") if mt in grouped]
    for module_type in ordered_types:
        await prefetch_for_module(grouped[module_type], module_type=module_type, on_progress=on_progress)
