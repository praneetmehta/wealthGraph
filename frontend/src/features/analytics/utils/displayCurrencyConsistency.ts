import type { ModuleMeta } from '@/constants/assetTaxonomy';
import type { AnalyticsSummary, PnLResponse } from '../services/analyticsService';
import { computePortfolioTotals, type PortfolioValueRow } from './portfolioTotals';

/** True when live value rows were converted to the active display currency. */
export function areCurrentValuesInDisplayCurrency(
  values: Array<{ display_currency?: string }>,
  displayCurrency: string,
): boolean {
  if (values.length === 0) return true;
  return values.every((row) => row.display_currency === displayCurrency);
}

/** Format live API amounts in the user's display currency; show native line when different. */
export function resolveAssetLiveCurrency(
  live: { display_currency?: string } | undefined,
  assetNativeCurrency: string,
  displayCurrency: string,
  valuesReady: boolean,
): { displayCurrency: string; showNative: boolean } {
  const display = valuesReady
    ? (live?.display_currency ?? displayCurrency)
    : displayCurrency;
  return {
    displayCurrency: display,
    showNative: Boolean(live && valuesReady && display !== assetNativeCurrency),
  };
}

export interface InvestmentGainTotals {
  investmentCostBasis: number;
  investmentGain: number;
  investmentReturnPct: number;
  totalUnrealisedGain: number;
  totalRealisedGain: number;
  currency: string;
  /** Live rows are still from a previous display-currency fetch. */
  isLiveStale: boolean;
}

/**
 * Portfolio gain rollups must come from analytics (FX-normalised, includes realised).
 * Fall back to live values only when analytics is unavailable and rows match display currency.
 */
export function resolveInvestmentGainTotals(options: {
  displayCurrency: string;
  currentValues: PortfolioValueRow[];
  summary?: AnalyticsSummary;
  moduleMeta?: Record<string, ModuleMeta>;
}): InvestmentGainTotals {
  const { displayCurrency, currentValues, summary, moduleMeta } = options;
  const valuesReady = areCurrentValuesInDisplayCurrency(currentValues, displayCurrency);

  if (summary && summary.currency === displayCurrency) {
    return {
      investmentCostBasis: summary.investment_cost_basis,
      investmentGain: summary.investment_gain,
      investmentReturnPct: summary.investment_return_pct,
      totalUnrealisedGain: summary.investment_unrealised_gain,
      totalRealisedGain: summary.investment_realised_gain,
      currency: summary.currency,
      isLiveStale: !valuesReady,
    };
  }

  if (!valuesReady) {
    return {
      investmentCostBasis: 0,
      investmentGain: 0,
      investmentReturnPct: 0,
      totalUnrealisedGain: 0,
      totalRealisedGain: 0,
      currency: displayCurrency,
      isLiveStale: true,
    };
  }

  const totals = computePortfolioTotals(currentValues, moduleMeta);
  const displayCode = currentValues[0]?.display_currency ?? displayCurrency;
  return {
    investmentCostBasis: totals.investmentCostBasis,
    investmentGain: totals.investmentGain,
    investmentReturnPct: totals.investmentReturnPct,
    totalUnrealisedGain: totals.investmentGain,
    totalRealisedGain: 0,
    currency: displayCode,
    isLiveStale: false,
  };
}

/** Align composition / net-worth widgets with analytics FX rollups when available. */
export function mergePnLIntoPortfolioComposition<T extends {
  netWorth: number;
  grossAssets: number;
  totalLiabilities: number;
  totalUnrealizedGain: number;
  totalInvested: number;
  unrealizedGainPct: number;
}>(
  composition: T,
  pnl: PnLResponse | undefined,
  displayCurrency: string,
  valuesReady: boolean,
): T {
  if (!pnl || pnl.currency !== displayCurrency || !valuesReady) {
    return composition;
  }

  return {
    ...composition,
    netWorth: pnl.total_current_value,
    grossAssets: pnl.gross_assets,
    totalLiabilities: pnl.total_liabilities,
    totalUnrealizedGain: pnl.investment_unrealised_gain,
    totalInvested: pnl.investment_cost_basis,
    unrealizedGainPct: pnl.investment_cost_basis > 0
      ? (pnl.investment_unrealised_gain / pnl.investment_cost_basis) * 100
      : 0,
  };
}
