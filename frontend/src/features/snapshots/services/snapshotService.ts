import api from '@api/apiClient';
import type { AxiosResponse } from 'axios';

export interface Snapshot {
  id: number;
  user_id: number;
  total_value: number;
  currency: string;
  timestamp: string;
}

export interface SnapshotHistoryPoint {
  timestamp: string;
  total_value: number;
}

export interface SnapshotHistoryResponse {
  data: SnapshotHistoryPoint[];
  count: number;
}

export type SnapshotInterval = 'monthly' | 'yearly';

export interface SnapshotBackfillRequest {
  interval: SnapshotInterval;
  span: number;
}

export interface SnapshotBackfillResponse {
  interval: SnapshotInterval;
  span: number;
  created: number;
}

export interface SnapshotRebuildStatus {
  status: 'idle' | 'running' | 'complete' | 'error';
  phase: string;
  progress: number;
  message: string;
  current?: number | null;
  total?: number | null;
  snapshots_created: number;
  error?: string | null;
}

const snapshotService = {
  triggerSnapshot: async (): Promise<Snapshot> => {
    const response: AxiosResponse<Snapshot> = await api.post('/snapshots/');
    return response.data;
  },

  getHistory: async (displayCurrency?: string, limit = 500): Promise<Snapshot[]> => {
    const params: Record<string, string | number> = { limit };
    if (displayCurrency) params.display_currency = displayCurrency;
    const response: AxiosResponse<Snapshot[]> = await api.get('/snapshots/history', { params });
    return response.data;
  },

  getChartData: async (displayCurrency?: string): Promise<SnapshotHistoryResponse> => {
    const params = displayCurrency ? { display_currency: displayCurrency } : undefined;
    const response: AxiosResponse<SnapshotHistoryResponse> = await api.get('/snapshots/chart', { params });
    return response.data;
  },

  deleteSnapshot: async (snapshotId: number): Promise<void> => {
    await api.delete(`/snapshots/${snapshotId}`);
  },

  backfillSnapshots: async (body: SnapshotBackfillRequest): Promise<SnapshotBackfillResponse> => {
    const response: AxiosResponse<SnapshotBackfillResponse> = await api.post('/snapshots/backfill', body);
    return response.data;
  },

  getRebuildStatus: async (): Promise<SnapshotRebuildStatus> => {
    const response: AxiosResponse<SnapshotRebuildStatus> = await api.get('/snapshots/rebuild/status');
    return response.data;
  },
};

export default snapshotService;
