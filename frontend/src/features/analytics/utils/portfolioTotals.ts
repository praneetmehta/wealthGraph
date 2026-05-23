import { isDebtModule, type ModuleMeta } from '@/constants/assetTaxonomy';

export interface PortfolioValueRow {
  module_type: string;
  current_value: number;
  invested_amount?: number;
  gain?: number;
  /** Set by /assets/current-values — required for multi-currency rollups. */
  display_currency?: string;
}

export interface PortfolioTotals {
  netWorth: number;
  grossAssets: number;
  totalLiabilities: number;
  investmentCostBasis: number;
  investmentGain: number;
  investmentReturnPct: number;
}

/** Portfolio rollups — debt class excluded from cost basis and ROI (taxonomy-driven). */
export function computePortfolioTotals(
  rows: PortfolioValueRow[],
  moduleMeta?: Record<string, ModuleMeta>,
): PortfolioTotals {
  const netWorth = rows.reduce((sum, row) => sum + row.current_value, 0);
  const grossAssets = rows.reduce(
    (sum, row) => sum + Math.max(0, row.current_value),
    0,
  );
  const totalLiabilities = rows.reduce(
    (sum, row) => sum + (row.current_value < 0 ? Math.abs(row.current_value) : 0),
    0,
  );

  const nonDebtRows = rows.filter((row) => !isDebtModule(row.module_type, moduleMeta));
  const investmentCostBasis = nonDebtRows.reduce(
    (sum, row) => sum + Math.max(0, row.invested_amount ?? 0),
    0,
  );
  const investmentGain = nonDebtRows.reduce(
    (sum, row) => sum + (row.gain ?? 0),
    0,
  );
  const investmentReturnPct = investmentCostBasis > 0
    ? (investmentGain / investmentCostBasis) * 100
    : 0;

  return {
    netWorth,
    grossAssets,
    totalLiabilities,
    investmentCostBasis,
    investmentGain,
    investmentReturnPct,
  };
}
