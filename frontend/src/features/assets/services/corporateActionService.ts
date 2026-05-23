import api from '@api/apiClient';
import type { AxiosResponse } from 'axios';

export interface SplitTransactionPreview {
  transaction_id: number;
  timestamp: string;
  transaction_type: string;
  quantity_before: number;
  price_before: number;
  quantity_after: number;
  price_after: number;
}

export interface StockSplitPreviewResponse {
  asset_id: number;
  ticker: string;
  action_type: string;
  effective_at: string;
  ratio_label: string;
  multiplier: number;
  affected_count: number;
  transactions: SplitTransactionPreview[];
}

export interface CorporateAction {
  id: number;
  asset_id: number;
  action_type: string;
  effective_at: string;
  ratio_numerator: number;
  ratio_denominator: number;
  ratio_label: string;
  ticker: string;
  source: string;
  note?: string | null;
  created_at: string;
  undone_at?: string | null;
  affected_transactions: number;
}

export interface StockSplitRequest {
  effective_at: string;
  ratio_numerator: number;
  ratio_denominator?: number;
  note?: string;
}

const corporateActionService = {
  listSplits: async (assetId: number): Promise<CorporateAction[]> => {
    const response: AxiosResponse<CorporateAction[]> = await api.get(`/assets/${assetId}/splits`);
    return response.data;
  },

  previewSplit: async (assetId: number, body: StockSplitRequest): Promise<StockSplitPreviewResponse> => {
    const response: AxiosResponse<StockSplitPreviewResponse> = await api.post(
      `/assets/${assetId}/splits/preview`,
      body,
    );
    return response.data;
  },

  applySplit: async (assetId: number, body: StockSplitRequest): Promise<CorporateAction> => {
    const response: AxiosResponse<CorporateAction> = await api.post(
      `/assets/${assetId}/splits/apply`,
      body,
    );
    return response.data;
  },

  undoSplit: async (actionId: number): Promise<CorporateAction> => {
    const response: AxiosResponse<CorporateAction> = await api.post(`/assets/splits/${actionId}/undo`);
    return response.data;
  },

  autoApplySplits: async (): Promise<{ applied: number; skipped: number; actions: CorporateAction[] }> => {
    const response = await api.post('/assets/splits/auto-apply');
    return response.data;
  },
};

export default corporateActionService;
