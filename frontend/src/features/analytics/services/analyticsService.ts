import api from '@api/apiClient';
import type { AxiosResponse } from 'axios';

export interface AssetPnLItem {
  asset_id: number;
  module_type: string;
  allocation_category?: string;
  friendly_name: string;
  currency: string;
  current_value: number;
  invested_amount: number;
  unrealised_gain: number;
  realised_gain: number;
  total_gain: number;
}

export interface PnLResponse {
  currency: string;
  assets: AssetPnLItem[];
  total_current_value: number;
  total_invested: number;
  total_unrealised_gain: number;
  total_realised_gain: number;
  total_gain: number;
  gross_assets: number;
  total_liabilities: number;
  investment_cost_basis: number;
  investment_unrealised_gain: number;
  investment_realised_gain: number;
  investment_gain: number;
  investment_return_pct: number;
}

export interface AllocationSnapshot {
  timestamp: string;
  total_value: number;
  gross_assets: number;
  total_liabilities: number;
  liability_ratio_pct: number;
  categories: Record<string, number>;
  values: Record<string, number>;
}

export interface AllocationHistoryResponse {
  currency: string;
  data: AllocationSnapshot[];
  count: number;
}

export interface CashFlowMonth {
  month: string;
  invested: number;
  realised: number;
  realised_pnl: number;
  net_flow: number;
  net_worth: number | null;
  net_worth_change: number | null;
  market_change: number | null;
}

export interface CashFlowResponse {
  currency: string;
  months: CashFlowMonth[];
  months_window: number;
  total_invested: number;
  total_realised: number;
  total_realised_pnl: number;
  total_market_change: number;
  current_net_worth: number;
  current_total_liabilities: number;
  current_investment_cost_basis: number;
  current_investment_gain: number;
  current_investment_unrealised_gain: number;
  current_investment_realised_gain: number;
  current_unrealised_gain: number;
  current_realised_gain: number;
}

export interface AnalyticsSummary {
  currency: string;
  net_worth: number;
  total_invested: number;
  total_unrealised_gain: number;
  total_realised_gain: number;
  gross_assets: number;
  total_liabilities: number;
  investment_cost_basis: number;
  investment_unrealised_gain: number;
  investment_realised_gain: number;
  investment_gain: number;
  investment_return_pct: number;
  period_return_pct: number | null;
  max_drawdown_pct: number | null;
  volatility_pct: number | null;
  diversification_score: number;
  snapshot_count: number;
}

const withDisplayCurrency = (displayCurrency?: string) =>
  displayCurrency ? { display_currency: displayCurrency } : undefined;

const analyticsService = {
  getPnL: async (displayCurrency?: string): Promise<PnLResponse> => {
    const res: AxiosResponse<PnLResponse> = await api.get('/analytics/pnl', {
      params: withDisplayCurrency(displayCurrency),
    });
    return res.data;
  },

  getAllocationHistory: async (displayCurrency?: string, limit = 100): Promise<AllocationHistoryResponse> => {
    const res: AxiosResponse<AllocationHistoryResponse> = await api.get('/analytics/allocation-history', {
      params: { limit, ...withDisplayCurrency(displayCurrency) },
    });
    return res.data;
  },

  getCashflow: async (displayCurrency?: string, months = 12): Promise<CashFlowResponse> => {
    const res: AxiosResponse<CashFlowResponse> = await api.get('/analytics/cashflow', {
      params: { months, ...withDisplayCurrency(displayCurrency) },
    });
    return res.data;
  },

  getSummary: async (displayCurrency?: string): Promise<AnalyticsSummary> => {
    const res: AxiosResponse<AnalyticsSummary> = await api.get('/analytics/summary', {
      params: withDisplayCurrency(displayCurrency),
    });
    return res.data;
  },
};

export default analyticsService;
