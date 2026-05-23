import {
  getModuleColor,
  getModuleLabel,
  isDebtModule,
  moduleOrderFromTaxonomy,
  type ModuleMeta,
} from '@/constants/assetTaxonomy';
import type { AssetPnLItem } from '../services/analyticsService';

export interface CategoryPnLRow {
  type: string;
  label: string;
  color: string;
  currentValue: number;
  costBasis: number;
  unrealisedGain: number;
  realisedGain: number;
  totalGain: number;
  returnPct: number;
}

function emptyRow(moduleType: string, moduleMeta?: Record<string, ModuleMeta>): CategoryPnLRow {
  return {
    type: moduleType,
    label: getModuleLabel(moduleType, moduleMeta),
    color: getModuleColor(moduleType, moduleMeta),
    currentValue: 0,
    costBasis: 0,
    unrealisedGain: 0,
    realisedGain: 0,
    totalGain: 0,
    returnPct: 0,
  };
}

/** Roll asset-level P&L up to module types (debt excluded). */
export function computeModuleCategoryPnL(
  assets: AssetPnLItem[],
  moduleMeta?: Record<string, ModuleMeta>,
  taxonomyOrder?: string[],
): CategoryPnLRow[] {
  const buckets = new Map<string, CategoryPnLRow>();

  for (const asset of assets) {
    if (isDebtModule(asset.module_type, moduleMeta)) continue;

    const moduleType = asset.allocation_category ?? asset.module_type;
    const row = buckets.get(moduleType) ?? emptyRow(moduleType, moduleMeta);

    row.currentValue += Math.max(0, asset.current_value);
    row.costBasis += Math.max(0, asset.invested_amount);
    row.unrealisedGain += asset.unrealised_gain;
    row.realisedGain += asset.realised_gain;
    row.totalGain += asset.total_gain;
    buckets.set(moduleType, row);
  }

  const order = taxonomyOrder?.length
    ? taxonomyOrder
    : [...buckets.keys()].sort((a, b) => getModuleLabel(a, moduleMeta).localeCompare(getModuleLabel(b, moduleMeta)));

  const ordered = order
    .filter((moduleType) => buckets.has(moduleType))
    .map((moduleType) => buckets.get(moduleType)!);

  const extras = [...buckets.values()].filter((row) => !order.includes(row.type));

  return [...ordered, ...extras]
    .map((row) => ({
      ...row,
      returnPct: row.costBasis > 0 ? (row.totalGain / row.costBasis) * 100 : 0,
    }))
    .sort((a, b) => Math.abs(b.totalGain) - Math.abs(a.totalGain));
}

export function sumCategoryPnL(rows: CategoryPnLRow[]) {
  return rows.reduce(
    (acc, row) => ({
      costBasis: acc.costBasis + row.costBasis,
      unrealisedGain: acc.unrealisedGain + row.unrealisedGain,
      realisedGain: acc.realisedGain + row.realisedGain,
      totalGain: acc.totalGain + row.totalGain,
    }),
    { costBasis: 0, unrealisedGain: 0, realisedGain: 0, totalGain: 0 },
  );
}

/** @deprecated use computeModuleCategoryPnL */
export const computeClassGroupPnL = computeModuleCategoryPnL;

/** @deprecated use sumCategoryPnL */
export const sumClassGroupPnL = sumCategoryPnL;

export type ClassGroupPnLRow = CategoryPnLRow;
