import api from '@api/apiClient';
import type { AxiosResponse } from 'axios';

export type BenchmarkId = 'sp500' | 'btc' | 'gold';

export const SIMULATION_BENCHMARKS: SimulationBenchmarkInfo[] = [
  { id: 'sp500', label: 'S&P 500 (SPY)', symbol: 'SPY', color: '#6eb5ff' },
  { id: 'btc', label: 'Bitcoin', symbol: 'BTC-USD', color: '#a87ec8' },
  { id: 'gold', label: 'Gold', symbol: 'GLD', color: '#d4af37' },
];

export function getBenchmarkInfo(id: BenchmarkId): SimulationBenchmarkInfo {
  return SIMULATION_BENCHMARKS.find(b => b.id === id) ?? SIMULATION_BENCHMARKS[0];
}

export interface SimulationBenchmarkInfo {
  id: BenchmarkId;
  label: string;
  symbol: string;
  color: string;
}

export interface SimulationEventPoint {
  timestamp: string;
  event_type: 'buy' | 'sell' | 'mixed';
  asset_id: number;
  asset_name: string;
  module_type: string;
  notional: number;
  buy_notional: number;
  sell_notional: number;
  trade_count: number;
  portfolio_value: number;
  benchmark_value: number;
  benchmark_buy_amount: number | null;
}

export interface SimulationSeriesPoint {
  timestamp: string;
  portfolio_value: number;
  benchmark_value: number;
}

export interface SimulationSummary {
  portfolio_final: number;
  benchmark_final: number;
  portfolio_return_pct: number;
  benchmark_return_pct: number;
  alpha_pct: number;
  total_buys: number;
  event_count: number;
}

export interface SimulationResponse {
  currency: string;
  benchmark: SimulationBenchmarkInfo;
  method: string;
  scope: string;
  events: SimulationEventPoint[];
  series: SimulationSeriesPoint[];
  summary: SimulationSummary;
}

const simulationService = {
  getSimulation: async (
    benchmark: BenchmarkId = 'sp500',
    displayCurrency?: string,
  ): Promise<SimulationResponse> => {
    const params: Record<string, string> = { benchmark };
    if (displayCurrency) params.display_currency = displayCurrency;
    const res: AxiosResponse<SimulationResponse> = await api.get('/analytics/simulation', { params });
    return res.data;
  },
};

export default simulationService;
