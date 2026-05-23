export {
  CLASS_GROUP_COLORS,
  CLASS_GROUP_LABELS,
  FALLBACK_MODULE_META,
  getModuleColor,
  getModuleLabel,
  getModuleMeta,
  rollupByClassGroup,
  type AssetClassGroup,
  type CategorySlice,
  type ClassGroupSlice,
  type ModuleMeta,
} from '../../constants/assetTaxonomy';

import { FALLBACK_MODULE_META } from '../../constants/assetTaxonomy';

/** @deprecated Prefer getModuleLabel() with API module metadata. */
export const MODULE_COLORS: Record<string, string> = Object.fromEntries(
  Object.entries(FALLBACK_MODULE_META).map(([k, v]) => [k, v.color]),
);

/** @deprecated Prefer getModuleLabel() with API module metadata. */
export const MODULE_LABELS: Record<string, string> = Object.fromEntries(
  Object.entries(FALLBACK_MODULE_META).map(([k, v]) => [k, v.label]),
);

export type Period = 'all' | '1y' | '6m' | '3m' | '1m' | '1w';

export const PERIODS: { key: Period; label: string; days?: number }[] = [
  { key: 'all', label: 'All' },
  { key: '1y', label: '1Y', days: 365 },
  { key: '6m', label: '6M', days: 180 },
  { key: '3m', label: '3M', days: 90 },
  { key: '1m', label: '1M', days: 30 },
  { key: '1w', label: '1W', days: 7 },
];
