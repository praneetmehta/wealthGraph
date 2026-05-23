import type { AnalyticsSummary, PnLResponse } from '@features/analytics/services/analyticsService';
import {
  FALLBACK_MODULE_META,
  INVESTED_MODULE_TYPES,
  LIQUID_MODULE_TYPES,
  getModuleLabel,
  type ModuleMeta,
} from '@/constants/assetTaxonomy';
import { PRIVACY_MASK, isPrivacyModeActive } from '@/utils/privacyDisplay';

export interface ModuleSlice {
  type: string;
  label: string;
  value: number;
  pct: number;
  gain: number;
}

export interface HoldingSlice {
  name: string;
  moduleType: string;
  value: number;
  pct: number;
  gain: number;
  gainPct: number;
}

export function formatMoney(value: number, currency: string): string {
  if (isPrivacyModeActive()) return PRIVACY_MASK;
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    maximumFractionDigits: Math.abs(value) >= 1000 ? 0 : 2,
  }).format(value);
}

export function formatPct(value: number, decimals = 1): string {
  return `${value.toFixed(decimals)}%`;
}

export interface TodayStatsContext {
  currency: string;
  netWorth: number;
  investmentCostBasis: number;
  totalLiabilities: number;
  totalUnrealisedGain: number;
  totalRealisedGain: number;
  investmentGain: number;
  investmentReturnPct: number;
  periodReturnPct: number | null;
  maxDrawdownPct: number | null;
  volatilityPct: number | null;
  diversificationScore: number;
  snapshotCount: number;
  assetCount: number;
  moduleCount: number;
  grossAssets: number;
  liquidValue: number;
  liquidPct: number;
  investedPct: number;
  topModule: ModuleSlice | null;
  secondModule: ModuleSlice | null;
  top3ModulePct: number;
  top3ModuleGain: number;
  top3ModuleGainSharePct: number;
  moduleGapPct: number;
  largestHolding: HoldingSlice | null;
  top3HoldingsPct: number;
  top3HoldingsGain: number;
  top3HoldingsGainSharePct: number;
  holdingsInProfitPct: number;
  holdingsInLossCount: number;
  bestPerformer: HoldingSlice | null;
  worstPerformer: HoldingSlice | null;
  avgHoldingGainPct: number;
  unrealisedToInvestedPct: number;
  realisedToTotalGainPct: number;
  investedToNetWorthPct: number;
  modules: ModuleSlice[];
  holdings: HoldingSlice[];
}

function moduleLabel(type: string, moduleMeta?: Record<string, ModuleMeta>): string {
  return getModuleLabel(type, moduleMeta ?? FALLBACK_MODULE_META);
}

export function buildTodayStatsContext(
  summary: AnalyticsSummary | undefined,
  pnl: PnLResponse | undefined,
  moduleMeta?: Record<string, ModuleMeta>,
): TodayStatsContext | null {
  if (!summary || !pnl) return null;

  const assets = pnl.assets.filter((asset) => asset.current_value > 0);
  const grossAssets = summary.gross_assets ?? assets.reduce((sum, asset) => sum + asset.current_value, 0);
  const investmentCostBasis = summary.investment_cost_basis;
  const investmentGain = summary.investment_gain;
  const investmentReturnPct = summary.investment_return_pct;
  const totalGain = investmentGain;

  const moduleMap = new Map<string, { value: number; gain: number }>();
  for (const asset of assets) {
    const row = moduleMap.get(asset.module_type) ?? { value: 0, gain: 0 };
    row.value += asset.current_value;
    row.gain += asset.total_gain;
    moduleMap.set(asset.module_type, row);
  }

  const modules: ModuleSlice[] = [...moduleMap.entries()]
    .map(([type, row]) => ({
      type,
      label: moduleLabel(type, moduleMeta),
      value: row.value,
      pct: grossAssets > 0 ? (row.value / grossAssets) * 100 : 0,
      gain: row.gain,
    }))
    .sort((a, b) => b.value - a.value);

  const holdings: HoldingSlice[] = assets
    .map((asset) => ({
      name: asset.friendly_name,
      moduleType: asset.module_type,
      value: asset.current_value,
      pct: grossAssets > 0 ? (asset.current_value / grossAssets) * 100 : 0,
      gain: asset.total_gain,
      gainPct: asset.invested_amount > 0 ? (asset.total_gain / asset.invested_amount) * 100 : 0,
    }))
    .sort((a, b) => b.value - a.value);

  const top3Modules = modules.slice(0, 3);
  const top3ModuleGain = top3Modules.reduce((sum, row) => sum + row.gain, 0);
  const top3Holdings = holdings.slice(0, 3);
  const top3HoldingsGain = top3Holdings.reduce((sum, row) => sum + row.gain, 0);

  const liquidValue = assets
    .filter((asset) => LIQUID_MODULE_TYPES.has(asset.module_type))
    .reduce((sum, asset) => sum + asset.current_value, 0);
  const investedValue = assets
    .filter((asset) => INVESTED_MODULE_TYPES.has(asset.module_type))
    .reduce((sum, asset) => sum + asset.current_value, 0);

  const inProfit = holdings.filter((row) => row.gain > 0).length;
  const avgHoldingGainPct = holdings.length > 0
    ? holdings.reduce((sum, row) => sum + row.gainPct, 0) / holdings.length
    : 0;

  const sortedByGainPct = [...holdings].sort((a, b) => b.gainPct - a.gainPct);

  return {
    currency: summary.currency,
    netWorth: summary.net_worth,
    investmentCostBasis,
    totalLiabilities: summary.total_liabilities,
    totalUnrealisedGain: summary.total_unrealised_gain,
    totalRealisedGain: summary.total_realised_gain,
    investmentGain,
    investmentReturnPct,
    periodReturnPct: summary.period_return_pct,
    maxDrawdownPct: summary.max_drawdown_pct,
    volatilityPct: summary.volatility_pct,
    diversificationScore: summary.diversification_score,
    snapshotCount: summary.snapshot_count,
    assetCount: assets.length,
    moduleCount: modules.length,
    grossAssets,
    liquidValue,
    liquidPct: grossAssets > 0 ? (liquidValue / grossAssets) * 100 : 0,
    investedPct: grossAssets > 0 ? (investedValue / grossAssets) * 100 : 0,
    topModule: modules[0] ?? null,
    secondModule: modules[1] ?? null,
    top3ModulePct: top3Modules.reduce((sum, row) => sum + row.pct, 0),
    top3ModuleGain,
    top3ModuleGainSharePct: totalGain !== 0 ? (top3ModuleGain / totalGain) * 100 : 0,
    moduleGapPct: modules.length >= 2 ? modules[0].pct - modules[1].pct : 0,
    largestHolding: holdings[0] ?? null,
    top3HoldingsPct: top3Holdings.reduce((sum, row) => sum + row.pct, 0),
    top3HoldingsGain,
    top3HoldingsGainSharePct: totalGain !== 0 ? (top3HoldingsGain / totalGain) * 100 : 0,
    holdingsInProfitPct: holdings.length > 0 ? (inProfit / holdings.length) * 100 : 0,
    holdingsInLossCount: holdings.filter((row) => row.gain < 0).length,
    bestPerformer: sortedByGainPct[0] ?? null,
    worstPerformer: sortedByGainPct[sortedByGainPct.length - 1] ?? null,
    avgHoldingGainPct,
    unrealisedToInvestedPct: investmentCostBasis > 0
      ? (summary.total_unrealised_gain / investmentCostBasis) * 100
      : 0,
    realisedToTotalGainPct: totalGain !== 0 ? (summary.total_realised_gain / totalGain) * 100 : 0,
    investedToNetWorthPct: summary.net_worth > 0
      ? (investmentCostBasis / summary.net_worth) * 100
      : 0,
    modules,
    holdings,
  };
}
