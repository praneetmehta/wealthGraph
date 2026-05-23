import {
  LIQUID_MODULE_TYPES,
  INVESTED_MODULE_TYPES,
  getModuleColor,
  getModuleLabel,
  resolveAllocationCategory,
  rollupByClassGroup,
  type ModuleMeta,
} from '@/constants/assetTaxonomy';

export interface CategoryBreakdown {
  type: string;
  value: number;
  pct: number;
  color: string;
  label: string;
}

export interface HoldingRow {
  id: number;
  name: string;
  moduleType: string;
  value: number;
  pctOfNetWorth: number;
  pctOfGrossAssets: number;
  gain: number;
  gainPct: number;
  color: string;
  label: string;
}

export type ConcentrationLevel = 'balanced' | 'moderate' | 'high';

export interface PortfolioComposition {
  grossAssets: number;
  totalLiabilities: number;
  netWorth: number;
  liabilityRatioPct: number;
  assetCategories: CategoryBreakdown[];
  classGroups: ReturnType<typeof rollupByClassGroup>;
  liabilityCategory: CategoryBreakdown | null;
  categories: CategoryBreakdown[];
  topHoldings: HoldingRow[];
  top3ConcentrationPct: number;
  largestHoldingPct: number;
  concentrationLevel: ConcentrationLevel;
  concentrationMessage: string;
  totalUnrealizedGain: number;
  totalInvested: number;
  unrealizedGainPct: number;
  liquidValue: number;
  liquidPct: number;
  investedPct: number;
}

interface AssetWithLive {
  id?: number;
  friendly_name?: string;
  module_type: string;
  asset_metadata?: Record<string, unknown>;
  live?: {
    current_value?: number;
    gain?: number;
    gain_pct?: number;
    invested_amount?: number;
  };
}

function groupByModuleType(assetsWithValues: AssetWithLive[]): Record<string, number> {
  return assetsWithValues.reduce<Record<string, number>>((acc, asset) => {
    const val = asset.live?.current_value ?? 0;
    const category = resolveAllocationCategory(asset.module_type, asset.asset_metadata);
    acc[category] = (acc[category] ?? 0) + val;
    return acc;
  }, {});
}

/** Percent of gross assets — assets use positive value, liabilities use absolute debt. */
export function pctOfGrossAssets(value: number, grossAssets: number): number {
  if (grossAssets <= 0) return 0;
  return (Math.abs(value) / grossAssets) * 100;
}

/** Sum positive live values across all assets. */
export function computeGrossAssets(assetsWithValues: AssetWithLive[]): number {
  return assetsWithValues.reduce(
    (sum, asset) => sum + Math.max(0, asset.live?.current_value ?? 0),
    0,
  );
}

/**
 * Asset categories are % of gross assets (positive values only).
 * Liability ratio is total debt as % of gross assets — shown separately.
 */
export function splitAllocation(
  categoryGroups: Record<string, number>,
  moduleMeta?: Record<string, ModuleMeta>,
) {
  const grossAssets = Object.values(categoryGroups)
    .filter(value => value > 0)
    .reduce((sum, value) => sum + value, 0);
  const totalLiabilities = Object.values(categoryGroups)
    .filter(value => value < 0)
    .reduce((sum, value) => sum + Math.abs(value), 0);
  const liabilityRatioPct = grossAssets > 0 ? (totalLiabilities / grossAssets) * 100 : 0;

  const assetCategories = Object.entries(categoryGroups)
    .filter(([, value]) => value > 0)
    .map(([type, value]) => ({
      type,
      value,
      pct: pctOfGrossAssets(value, grossAssets),
      color: getModuleColor(type, moduleMeta),
      label: getModuleLabel(type, moduleMeta),
    }))
    .sort((a, b) => b.pct - a.pct);

  const liabilityCategory = totalLiabilities > 0
    ? {
        type: 'liability',
        value: -totalLiabilities,
        pct: liabilityRatioPct,
        color: getModuleColor('liability', moduleMeta),
        label: getModuleLabel('liability', moduleMeta),
      }
    : null;

  const categories = liabilityCategory
    ? [...assetCategories, liabilityCategory]
    : assetCategories;

  return {
    grossAssets,
    totalLiabilities,
    liabilityRatioPct,
    assetCategories,
    liabilityCategory,
    categories,
  };
}

/** Category mix from live positions — used by Wealth allocation bar. */
export function computeAllocationBreakdown(
  assetsWithValues: AssetWithLive[],
  moduleMeta?: Record<string, ModuleMeta>,
) {
  return splitAllocation(groupByModuleType(assetsWithValues), moduleMeta);
}

export type AllocationViewMode = 'detailed' | 'summary';

export interface AllocationDisplaySlice {
  type: string;
  pct: number;
  value: number;
  color: string;
  label: string;
}

/** Bar + legend slices for module-level or taxonomy class-group allocation views. */
export function getAllocationDisplay(
  assetsWithValues: AssetWithLive[],
  view: AllocationViewMode,
  moduleMeta?: Record<string, ModuleMeta>,
): { bar: AllocationDisplaySlice[]; legend: AllocationDisplaySlice[] } {
  const breakdown = computeAllocationBreakdown(assetsWithValues, moduleMeta);

  if (view === 'detailed') {
    return {
      bar: breakdown.assetCategories,
      legend: breakdown.categories.map((category) => ({
        type: category.type,
        pct: category.pct,
        value: category.value,
        color: category.color,
        label: category.type === 'liability' ? 'Debt / Assets' : category.label,
      })),
    };
  }

  const classGroups = rollupByClassGroup(breakdown.assetCategories, moduleMeta);
  const bar = classGroups.map((group) => ({
    type: group.type,
    pct: group.pct,
    value: group.value,
    color: group.color,
    label: group.label,
  }));

  const legend: AllocationDisplaySlice[] = [...bar];
  if (breakdown.liabilityCategory) {
    legend.push({
      type: 'liability',
      pct: breakdown.liabilityCategory.pct,
      value: breakdown.liabilityCategory.value,
      color: breakdown.liabilityCategory.color,
      label: 'Debt / Assets',
    });
  }

  return { bar, legend };
}

function buildConcentrationInsight(
  topHoldings: HoldingRow[],
  largestHoldingPct: number,
  top3ConcentrationPct: number,
): { level: ConcentrationLevel; message: string } {
  if (topHoldings.length === 0) {
    return { level: 'balanced', message: 'Add positions to see concentration.' };
  }

  const top = topHoldings[0];
  if (largestHoldingPct >= 40) {
    return {
      level: 'high',
      message: `${top.name} is ${largestHoldingPct.toFixed(0)}% of net worth — a single-name bet.`,
    };
  }
  if (top3ConcentrationPct >= 70) {
    return {
      level: 'high',
      message: `Top 3 holdings are ${top3ConcentrationPct.toFixed(0)}% of net worth — heavily clustered.`,
    };
  }
  if (largestHoldingPct >= 25 || top3ConcentrationPct >= 55) {
    return {
      level: 'moderate',
      message: `Top 3 = ${top3ConcentrationPct.toFixed(0)}% of net worth. Largest: ${top.name} (${largestHoldingPct.toFixed(0)}%).`,
    };
  }
  return {
    level: 'balanced',
    message: `Holdings are spread — top 3 = ${top3ConcentrationPct.toFixed(0)}% of net worth.`,
  };
}

/** Snapshot of balance-sheet structure: where wealth sits, debt load,
 * concentration, and unrealized P&L. Distinct from risk-adjusted scoring.
 */
export function computePortfolioComposition(
  assetsWithValues: AssetWithLive[],
  moduleMeta?: Record<string, ModuleMeta>,
): PortfolioComposition {
  const allocation = computeAllocationBreakdown(assetsWithValues, moduleMeta);
  const netWorth = allocation.grossAssets - allocation.totalLiabilities;
  const netWorthBase = Math.max(Math.abs(netWorth), allocation.grossAssets, 1);

  const positiveHoldings = assetsWithValues
    .map((asset, index) => {
      const value = asset.live?.current_value ?? 0;
      if (value <= 0) return null;

      const moduleType = resolveAllocationCategory(asset.module_type, asset.asset_metadata);
      return {
        id: asset.id ?? index,
        name: asset.friendly_name ?? getModuleLabel(moduleType, moduleMeta),
        moduleType,
        value,
        pctOfNetWorth: (value / netWorthBase) * 100,
        pctOfGrossAssets: pctOfGrossAssets(value, allocation.grossAssets),
        gain: asset.live?.gain ?? 0,
        gainPct: asset.live?.gain_pct ?? 0,
        color: getModuleColor(moduleType, moduleMeta),
        label: getModuleLabel(moduleType, moduleMeta),
      } satisfies HoldingRow;
    })
    .filter((row): row is HoldingRow => row !== null)
    .sort((a, b) => b.value - a.value);

  const topHoldings = positiveHoldings.slice(0, 3);
  const top3ConcentrationPct = topHoldings.reduce((sum, row) => sum + row.pctOfNetWorth, 0);
  const largestHoldingPct = topHoldings[0]?.pctOfNetWorth ?? 0;
  const concentration = buildConcentrationInsight(topHoldings, largestHoldingPct, top3ConcentrationPct);

  const investedAssets = assetsWithValues.filter(
    asset => INVESTED_MODULE_TYPES.has(asset.module_type),
  );
  const liquidAssets = assetsWithValues.filter(asset => LIQUID_MODULE_TYPES.has(asset.module_type));

  const totalUnrealizedGain = investedAssets.reduce((sum, asset) => sum + (asset.live?.gain ?? 0), 0);
  const totalInvested = investedAssets.reduce(
    (sum, asset) => sum + Math.max(0, asset.live?.invested_amount ?? 0),
    0,
  );
  const unrealizedGainPct = totalInvested > 0 ? (totalUnrealizedGain / totalInvested) * 100 : 0;

  const liquidValue = liquidAssets.reduce(
    (sum, asset) => sum + Math.max(0, asset.live?.current_value ?? 0),
    0,
  );
  const liquidPct = pctOfGrossAssets(liquidValue, allocation.grossAssets);
  const investedPct = Math.max(0, 100 - liquidPct);

  return {
    ...allocation,
    netWorth,
    classGroups: rollupByClassGroup(allocation.assetCategories, moduleMeta),
    topHoldings,
    top3ConcentrationPct,
    largestHoldingPct,
    concentrationLevel: concentration.level,
    concentrationMessage: concentration.message,
    totalUnrealizedGain,
    totalInvested,
    unrealizedGainPct,
    liquidValue,
    liquidPct,
    investedPct,
  };
}

/** @deprecated Use computePortfolioComposition or computeAllocationBreakdown. */
export function computePortfolioHealth(assetsWithValues: AssetWithLive[]): PortfolioComposition {
  return computePortfolioComposition(assetsWithValues);
}

export type PortfolioHealthMetrics = PortfolioComposition;
