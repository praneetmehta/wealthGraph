import api from '@api/apiClient';
import type { Asset, AssetCreate, AssetTypesResponse } from '@app-types/asset';
import type { AxiosResponse } from 'axios';

export interface AssetValue {
  asset_id: number;
  module_type: string;
  friendly_name: string;
  currency: string;
  current_value: number;
  invested_amount: number;
  gain: number;
  gain_pct: number;
  refresh_interval: number;
  native_current_value: number;
  native_invested_amount: number;
  native_gain: number;
  display_currency: string;
  unit_price?: number;
}

export interface AssetCreateResponse {
  asset: Asset;
  action: 'asset_created' | 'transaction_added';
}

export interface Transaction {
  id: number;
  asset_id: number;
  transaction_type: 'buy' | 'sell';
  quantity: number;
  price_per_unit: number;
  currency: string;
  purchase_currency: string | null;
  purchase_price: number | null;
  fx_rate: number | null;
  fx_date: string | null;
  timestamp: string;
  realised_pnl: number | null;
  note: string | null;
}

export interface TransactionCreate {
  transaction_type: 'buy' | 'sell';
  quantity: number;
  price_per_unit: number;
  currency?: string;
  note?: string;
  trade_date?: string;
}

export interface TransactionUpdate {
  transaction_type?: 'buy' | 'sell';
  quantity?: number;
  price_per_unit?: number;
  currency?: string;
  note?: string;
  trade_date?: string;
}

export interface ManualCurrentValueUpdate {
  value: number;
  currency?: string;
  note?: string;
}

export interface CashCurrentValueUpdate {
  balance: number;
  currency?: string;
  note?: string;
  trade_date?: string;
}

export interface CashCurrentValueResponse {
  asset: Asset;
  transaction: Transaction;
  action: 'transaction_added';
}

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const assetService = {
  getPriceStreamUrl: (token: string): string => {
    return `${API_BASE_URL}/assets/events/prices?token=${encodeURIComponent(token)}`;
  },
  /**
   * Retrieves the input schemas and refresh intervals for all registered asset modules.
   */
  getAssetTypes: async (): Promise<AssetTypesResponse> => {
    const response: AxiosResponse<AssetTypesResponse> = await api.get('/assets/asset-types');
    return response.data;
  },

  /**
   * Creates a new asset position or adds a buy transaction to an existing one.
   * Returns the asset and an action tag indicating what happened.
   */
  createAsset: async (assetData: AssetCreate): Promise<AssetCreateResponse> => {
    const response: AxiosResponse<AssetCreateResponse> = await api.post('/assets/', assetData);
    return response.data;
  },

  /**
   * Lists all assets belonging to the authenticated user.
   */
  listAssets: async (): Promise<Asset[]> => {
    const response: AxiosResponse<Asset[]> = await api.get('/assets/');
    return response.data;
  },

  /**
   * Computes live current values for all user assets.
   */
  getCurrentValues: async (displayCurrency?: string): Promise<AssetValue[]> => {
    const params = displayCurrency ? { display_currency: displayCurrency } : undefined;
    const response: AxiosResponse<AssetValue[]> = await api.get('/assets/current-values', { params });
    return response.data;
  },

  resolveNativeCurrency: async (moduleType: string, metadata: Record<string, unknown>): Promise<string> => {
    const response = await api.post('/assets/resolve-native-currency', {
      module_type: moduleType,
      metadata,
    });
    return response.data.native_currency as string;
  },

  /**
   * Returns the full transaction history for a single asset.
   */
  getTransactions: async (assetId: number): Promise<Transaction[]> => {
    const response: AxiosResponse<Transaction[]> = await api.get(`/assets/${assetId}/transactions`);
    return response.data;
  },

  /**
   * Records a buy or sell transaction against an existing asset.
   */
  recordTransaction: async (assetId: number, body: TransactionCreate): Promise<Transaction> => {
    const response: AxiosResponse<Transaction> = await api.post(`/assets/${assetId}/transactions`, body);
    return response.data;
  },

  updateTransaction: async (assetId: number, txId: number, body: TransactionUpdate): Promise<Transaction> => {
    const response: AxiosResponse<Transaction> = await api.patch(`/assets/${assetId}/transactions/${txId}`, body);
    return response.data;
  },

  updateManualCurrentValue: async (assetId: number, body: ManualCurrentValueUpdate): Promise<CashCurrentValueResponse> => {
    const response = await api.post(`/assets/${assetId}/manual-current-value`, body);
    return response.data;
  },

  updateCashCurrentValue: async (assetId: number, body: CashCurrentValueUpdate): Promise<CashCurrentValueResponse> => {
    const response: AxiosResponse<CashCurrentValueResponse> = await api.post(`/assets/${assetId}/current-value`, body);
    return response.data;
  },

  /**
   * Deletes a specific transaction and recomputes the asset position.
   */
  deleteTransaction: async (assetId: number, txId: number): Promise<void> => {
    await api.delete(`/assets/${assetId}/transactions/${txId}`);
  },

  /**
   * Updates user-editable asset fields (e.g. display name).
   */
  updateAsset: async (
    assetId: number,
    data: { friendly_name?: string; category?: string },
  ): Promise<Asset> => {
    const response: AxiosResponse<Asset> = await api.patch(`/assets/${assetId}`, data);
    return response.data;
  },

  /**
   * Deletes a specific asset (admin/internal use — not exposed in normal UI).
   */
  deleteAsset: async (assetId: number): Promise<void> => {
    await api.delete(`/assets/${assetId}`);
  },

  /**
   * Resolves the auto-derived display name for a given module type + partial metadata.
   * Used in the form to preview the asset name before submitting.
   */
  resolveName: async (moduleType: string, metadata: Record<string, any>): Promise<string> => {
    const response = await api.post('/assets/resolve-name', { module_type: moduleType, metadata });
    return response.data.name as string;
  },
};

export default assetService;
