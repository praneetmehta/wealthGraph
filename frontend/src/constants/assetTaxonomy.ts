/** Asset class hierarchy — mirrors backend `app/constants/asset_taxonomy.py`. */

export interface AssetClassGroup {
  id: string;
  label: string;
  description: string;
  modules: string[];
}

export interface ModuleMeta {
  label: string;
  color: string;
  description?: string;
  class_group?: string | null;
}

export const CLASS_GROUP_COLORS: Record<string, string> = {
  liquid: '#5bc0de',
  market: '#52c07a',
  alternatives: '#e8a838',
  retirement: '#818cf8',
  debt: '#c87878',
};

export const CLASS_GROUP_LABELS: Record<string, string> = {
  liquid: 'Liquid',
  market: 'Market',
  alternatives: 'Alternatives',
  retirement: 'Retirement',
  debt: 'Debt',
};

/** Fallback labels/colors when API metadata is unavailable. */
export const FALLBACK_MODULE_META: Record<string, ModuleMeta> = {
  cash: { label: 'Cash & Deposits', color: '#5bc0de', class_group: 'liquid' },
  stock: { label: 'Stocks', color: '#52c07a', class_group: 'market' },
  etf: { label: 'ETFs', color: '#34d399', class_group: 'market' },
  mutual_fund: { label: 'Mutual Funds', color: '#2dd4bf', class_group: 'market' },
  crypto: { label: 'Crypto', color: '#a87ec8', class_group: 'market' },
  commodities: { label: 'Commodities', color: '#d4af37', class_group: 'market' },
  bonds: { label: 'Bonds', color: '#6db3f2', class_group: 'market' },
  real_estate: { label: 'Real Estate', color: '#e8a838', class_group: 'alternatives' },
  private: { label: 'Private Equity', color: '#c084fc', class_group: 'alternatives' },
  manual: { label: 'Other', color: '#94a3b8', class_group: 'alternatives' },
  retirement: { label: 'Retirement', color: '#818cf8', class_group: 'retirement' },
  liability: { label: 'Liabilities', color: '#c87878', class_group: 'debt' },
};

export const LIQUID_MODULE_TYPES = new Set(['cash']);
export const INVESTED_MODULE_TYPES = new Set([
  'stock', 'etf', 'mutual_fund', 'crypto', 'commodities', 'bonds',
  'real_estate', 'private', 'manual', 'retirement',
]);

export const QUANTITY_TICKER_MODULE_TYPES = new Set([
  'stock', 'etf', 'mutual_fund', 'commodities',
]);

/** Module types priced via Yahoo Finance — mirrors backend `YFINANCE_MODULE_TYPES`. */
export const YFINANCE_MODULE_TYPES = new Set(['stock', 'etf', 'commodities']);

export const BALANCE_TX_MODULE_TYPES = new Set([
  'manual', 'cash', 'real_estate', 'liability', 'bonds', 'retirement', 'private',
]);

/** Categories a manual (Other) asset can roll up into for allocation tracking. */
export const MANUAL_ALLOCATION_CATEGORIES = [
  'stock',
  'etf',
  'mutual_fund',
  'crypto',
  'commodities',
  'bonds',
  'cash',
  'real_estate',
  'private',
  'retirement',
  'manual',
] as const;

export const FALLBACK_TAXONOMY: AssetClassGroup[] = [
  { id: 'liquid', label: 'Liquid', description: 'Cash and near-cash reserves', modules: ['cash'] },
  {
    id: 'market',
    label: 'Market',
    description: 'Publicly priced market assets',
    modules: ['stock', 'etf', 'mutual_fund', 'crypto', 'commodities'],
  },
  {
    id: 'alternatives',
    label: 'Alternatives',
    description: 'Illiquid and non-market holdings',
    modules: ['real_estate', 'manual'],
  },
  { id: 'debt', label: 'Debt', description: 'Loans, mortgages, and credit', modules: ['liability'] },
];

export function getModuleMeta(
  moduleType: string,
  modules?: Record<string, ModuleMeta>,
): ModuleMeta {
  const fromApi = modules?.[moduleType];
  if (fromApi) return fromApi;
  return FALLBACK_MODULE_META[moduleType] ?? {
    label: moduleType.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()),
    color: '#6b7280',
    class_group: null,
  };
}

export function getModuleLabel(moduleType: string, modules?: Record<string, ModuleMeta>): string {
  return getModuleMeta(moduleType, modules).label;
}

export function getModuleColor(moduleType: string, modules?: Record<string, ModuleMeta>): string {
  return getModuleMeta(moduleType, modules).color;
}

export function getClassGroup(
  moduleType: string,
  modules?: Record<string, ModuleMeta>,
): string | null {
  return getModuleMeta(moduleType, modules).class_group ?? null;
}

export function isDebtModule(
  moduleType: string,
  modules?: Record<string, ModuleMeta>,
): boolean {
  return getClassGroup(moduleType, modules) === 'debt';
}

export function isInvestmentModule(
  moduleType: string,
  modules?: Record<string, ModuleMeta>,
): boolean {
  const group = getClassGroup(moduleType, modules);
  return group != null && group !== 'debt';
}

/** Allocation bucket for manual (Other) assets; falls back to module type. */
export function resolveAllocationCategory(
  moduleType: string,
  metadata?: Record<string, unknown> | null,
): string {
  if (moduleType !== 'manual') return moduleType;
  const category = metadata?.category;
  if (typeof category === 'string' && category.trim()) {
    return category.trim();
  }
  return 'manual';
}

export interface CategorySlice {
  type: string;
  value: number;
  pct: number;
  color?: string;
  label?: string;
}

export interface ClassGroupSlice {
  type: string;
  label: string;
  value: number;
  pct: number;
  color: string;
  modules: string[];
}

/** Roll module-level allocation slices up to taxonomy class groups. */
export function rollupByClassGroup(
  categories: CategorySlice[],
  modules?: Record<string, ModuleMeta>,
): ClassGroupSlice[] {
  const buckets = new Map<string, ClassGroupSlice>();

  for (const category of categories) {
    if (isDebtModule(category.type, modules)) continue;
    const groupId = getClassGroup(category.type, modules) ?? 'alternatives';
    const existing = buckets.get(groupId);
    if (existing) {
      existing.value += category.value;
      existing.pct += category.pct;
      existing.modules.push(category.type);
    } else {
      buckets.set(groupId, {
        type: groupId,
        label: CLASS_GROUP_LABELS[groupId] ?? groupId,
        value: category.value,
        pct: category.pct,
        color: CLASS_GROUP_COLORS[groupId] ?? '#6b7280',
        modules: [category.type],
      });
    }
  }

  const order = ['liquid', 'market', 'alternatives', 'retirement'];
  return order
    .filter(id => buckets.has(id))
    .map(id => buckets.get(id)!)
    .concat(
      [...buckets.values()].filter(slice => !order.includes(slice.type)),
    );
}

/** Module display order derived from taxonomy groups. */
export function moduleOrderFromTaxonomy(taxonomy: AssetClassGroup[]): string[] {
  return taxonomy.flatMap(group => group.modules);
}

/** Group module types under their taxonomy class for section headers. */
export function groupModulesByClass(
  moduleTypes: string[],
  taxonomy: AssetClassGroup[],
): Array<{ group: AssetClassGroup; moduleTypes: string[] }> {
  const remaining = new Set(moduleTypes);
  const result: Array<{ group: AssetClassGroup; moduleTypes: string[] }> = [];

  for (const group of taxonomy) {
    const matched = group.modules.filter(m => remaining.has(m));
    matched.forEach(m => remaining.delete(m));
    if (matched.length) result.push({ group, moduleTypes: matched });
  }

  if (remaining.size) {
    result.push({
      group: {
        id: 'other',
        label: 'Other',
        description: '',
        modules: [...remaining],
      },
      moduleTypes: [...remaining],
    });
  }

  return result;
}
