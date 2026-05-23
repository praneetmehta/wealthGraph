"""
Asset class hierarchy for WealthGraph.

Groups (taxonomy):
  liquid       — cash and near-cash
  market       — publicly priced assets
  alternatives — illiquid / manual holdings
  retirement   — tax-advantaged accounts (future module)
  debt         — liabilities
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, FrozenSet, List, Optional, Tuple


@dataclass(frozen=True)
class ModuleDefinition:
    module_type: str
    label: str
    color: str
    description: str
    class_group: str


@dataclass(frozen=True)
class AssetClassGroup:
    id: str
    label: str
    description: str
    modules: Tuple[str, ...]


ASSET_CLASS_GROUPS: Tuple[AssetClassGroup, ...] = (
    AssetClassGroup(
        "liquid",
        "Liquid",
        "Cash and near-cash reserves",
        ("cash",),
    ),
    AssetClassGroup(
        "market",
        "Market",
        "Publicly priced market assets",
        ("stock", "etf", "mutual_fund", "crypto", "commodities", "bonds"),
    ),
    AssetClassGroup(
        "alternatives",
        "Alternatives",
        "Illiquid and non-market holdings",
        ("real_estate", "private", "manual"),
    ),
    AssetClassGroup(
        "retirement",
        "Retirement",
        "Tax-advantaged retirement accounts",
        ("retirement",),
    ),
    AssetClassGroup(
        "debt",
        "Debt",
        "Loans, mortgages, and credit",
        ("liability",),
    ),
)

MODULE_DEFINITIONS: Dict[str, ModuleDefinition] = {
    "cash": ModuleDefinition(
        "cash", "Cash & Deposits", "#5bc0de",
        "Bank accounts, savings, and currency holdings", "liquid",
    ),
    "stock": ModuleDefinition(
        "stock", "Stocks", "#52c07a",
        "Publicly traded equities", "market",
    ),
    "etf": ModuleDefinition(
        "etf", "ETFs", "#34d399",
        "Exchange-traded fund positions", "market",
    ),
    "mutual_fund": ModuleDefinition(
        "mutual_fund", "Mutual Funds", "#2dd4bf",
        "Mutual fund and index fund holdings", "market",
    ),
    "crypto": ModuleDefinition(
        "crypto", "Crypto", "#a87ec8",
        "Digital asset positions", "market",
    ),
    "commodities": ModuleDefinition(
        "commodities", "Commodities", "#d4af37",
        "Gold, silver, and commodity ETFs or futures", "market",
    ),
    "bonds": ModuleDefinition(
        "bonds", "Bonds", "#6db3f2",
        "Fixed income and CDs", "market",
    ),
    "real_estate": ModuleDefinition(
        "real_estate", "Real Estate", "#e8a838",
        "Property, land, and home equity", "alternatives",
    ),
    "private": ModuleDefinition(
        "private", "Private Equity", "#c084fc",
        "Startup equity and business stakes", "alternatives",
    ),
    "manual": ModuleDefinition(
        "manual", "Other", "#94a3b8",
        "Collectibles, custom assets, and one-offs", "alternatives",
    ),
    "retirement": ModuleDefinition(
        "retirement", "Retirement", "#818cf8",
        "401(k), IRA, and pension balances", "retirement",
    ),
    "liability": ModuleDefinition(
        "liability", "Liabilities", "#c87878",
        "Loans, mortgages, and debts", "debt",
    ),
}

QUANTITY_MODULE_TYPES: FrozenSet[str] = frozenset({
    "stock", "etf", "mutual_fund", "crypto", "commodities", "bonds",
})

# Fixed-balance modules map to a single metadata numeric field.
VALUE_FIELDS: Dict[str, str] = {
    "manual": "value",
    "cash": "balance",
    "real_estate": "estimated_value",
    "liability": "amount",
    "bonds": "estimated_value",
    "retirement": "balance",
    "private": "estimated_value",
}

BALANCE_MODULE_TYPES: FrozenSet[str] = frozenset(VALUE_FIELDS.keys())

LIQUID_MODULE_TYPES: FrozenSet[str] = frozenset({"cash"})

MARKET_MODULE_TYPES: FrozenSet[str] = frozenset({
    "stock", "etf", "mutual_fund", "crypto", "commodities", "bonds",
})

INVESTED_MODULE_TYPES: FrozenSet[str] = frozenset(
    module
    for group in ASSET_CLASS_GROUPS
    if group.id in ("market", "alternatives", "retirement")
    for module in group.modules
)

DEBT_CLASS_GROUP = "debt"

# Manual (Other) assets can roll up into any investable module bucket for allocation.
MANUAL_ALLOCATION_CATEGORIES: Tuple[str, ...] = (
    "stock",
    "etf",
    "mutual_fund",
    "crypto",
    "commodities",
    "bonds",
    "cash",
    "real_estate",
    "private",
    "retirement",
    "manual",
)


def is_debt_module(module_type: str) -> bool:
    """True when the module belongs to the debt taxonomy group."""
    return get_class_group(module_type) == DEBT_CLASS_GROUP


def is_investment_module(module_type: str) -> bool:
    """True for every asset class except debt (liquid, market, alternatives, retirement)."""
    group = get_class_group(module_type)
    return group is not None and group != DEBT_CLASS_GROUP


def get_value_field(module_type: str) -> Optional[str]:
    """Metadata field holding the fixed balance for non-quantity modules."""
    return VALUE_FIELDS.get(module_type)


def is_quantity_module(module_type: str) -> bool:
    return module_type in QUANTITY_MODULE_TYPES


def is_balance_module(module_type: str) -> bool:
    return module_type in BALANCE_MODULE_TYPES


def get_class_group(module_type: str) -> Optional[str]:
    definition = MODULE_DEFINITIONS.get(module_type)
    return definition.class_group if definition else None


def normalize_manual_category(category: Optional[str]) -> str:
    """Return a valid allocation bucket for manual assets; defaults to manual."""
    if not category:
        return "manual"
    normalized = str(category).strip()
    if normalized in MANUAL_ALLOCATION_CATEGORIES:
        return normalized
    return "manual"


def resolve_allocation_category(module_type: str, metadata: Optional[dict] = None) -> str:
    """Module type used for allocation, P&L rollups, and diversification."""
    if module_type == "manual":
        return normalize_manual_category((metadata or {}).get("category"))
    return module_type


def get_module_label(module_type: str) -> str:
    definition = MODULE_DEFINITIONS.get(module_type)
    return definition.label if definition else module_type.replace("_", " ").title()


def get_module_color(module_type: str) -> str:
    definition = MODULE_DEFINITIONS.get(module_type)
    return definition.color if definition else "#6b7280"


def get_taxonomy_payload(registered_types: List[str]) -> List[dict]:
    """Serialize hierarchy, omitting unregistered module types from each group."""
    registered = set(registered_types)
    payload: List[dict] = []
    for group in ASSET_CLASS_GROUPS:
        modules = [m for m in group.modules if m in registered]
        if not modules:
            continue
        payload.append({
            "id": group.id,
            "label": group.label,
            "description": group.description,
            "modules": modules,
        })
    return payload


def get_invested_native(
    module_type: str,
    metadata: dict,
    current_value_native: float,
) -> float:
    """Cost basis or fixed balance used for gain calculations."""
    if is_quantity_module(module_type):
        quantity = float(metadata.get("quantity", 0.0))
        buy_price = float(metadata.get("buy_price", 0.0))
        if buy_price and quantity:
            return buy_price * quantity
        return current_value_native
    if module_type == "manual":
        if metadata.get("purchase_value") is not None:
            return float(metadata.get("purchase_value", 0.0))
        return float(metadata.get("value", 0.0))
    field = get_value_field(module_type)
    if field:
        return float(metadata.get(field, 0.0))
    return current_value_native


def get_modules_payload(registered_types: List[str]) -> Dict[str, dict]:
    """Module metadata keyed by type for API consumers."""
    payload: Dict[str, dict] = {}
    for module_type in registered_types:
        definition = MODULE_DEFINITIONS.get(module_type)
        payload[module_type] = {
            "label": definition.label if definition else module_type,
            "color": definition.color if definition else "#6b7280",
            "description": definition.description if definition else "",
            "class_group": definition.class_group if definition else None,
        }
    return payload
