import api from '@api/apiClient';
import type { AxiosResponse } from 'axios';

export type ImportField =
  | 'skip'
  | 'module_type'
  | 'transaction_type'
  | 'ticker'
  | 'security_name'
  | 'coin_id'
  | 'quantity'
  | 'buy_price'
  | 'currency'
  | 'trade_date'
  | 'note';

export type RowKind = 'trade' | 'fee' | 'cash' | 'dividend' | 'unknown';
export type DetectionMethod = 'rule' | 'pattern' | 'heuristic' | 'unmapped';

export interface ColumnProfile {
  column: string;
  sample_values: string[];
  unique_count: number;
  non_empty_count: number;
}

export interface CsvImportPreviewRow {
  row_number: number;
  module_type: string;
  transaction_type: string;
  identifier: string;
  friendly_name: string;
  quantity: number;
  price_per_unit: number;
  currency: string;
  trade_date: string | null;
  note: string | null;
  action: string;
  existing_asset_id: number | null;
  error: string | null;
  warning: string | null;
  import_hash?: string | null;
}

export interface ImportBatchItemResponse {
  row_number: number | null;
  action: string;
  asset_id: number | null;
  transaction_id: number | null;
  asset_created: boolean;
  identifier: string;
  friendly_name: string;
  module_type: string;
  transaction_type: string;
  quantity: number;
  price_per_unit: number;
  currency: string;
  trade_date: string | null;
}

export interface CsvImportCommitResponse {
  created_assets: number;
  added_transactions: number;
  total_transactions?: number;
  skipped: number;
  duplicates_skipped: number;
  errors: string[];
  preview: CsvImportPreviewRow[];
  batch_id: number | null;
  undone: boolean;
  recomputed_assets: number;
  applied_items: ImportBatchItemResponse[];
  snapshot_rebuild_scheduled?: boolean;
  snapshot_rebuild_recommended?: boolean;
  snapshot_rebuild_auto?: boolean;
  snapshot_impact?: 'none' | 'minor' | 'substantial';
}

export interface CsvImportPreviewResponse {
  preview: CsvImportPreviewRow[];
  summary: Record<string, number>;
  errors: string[];
}

export interface StudioColumnMapping {
  column: string;
  field: ImportField;
  confidence: number;
  reason: string;
  detection_method: DetectionMethod;
  rule_based: boolean;
}

export interface StudioParsedFields {
  module_type: string | null;
  transaction_type: string | null;
  identifier: string | null;
  identifier_display: string | null;
  identifier_source: string | null;
  identifier_confidence: number;
  quantity: number | null;
  price_per_unit: number | null;
  currency: string | null;
  trade_date: string | null;
  note: string | null;
  issues: string[];
  field_rules?: Record<string, string>;
}

export interface ImportStudioRow {
  row_number: number;
  original: Record<string, string>;
  parsed: StudioParsedFields;
  row_kind: RowKind;
  included: boolean;
  exclude_reason: string | null;
  similar_group_id: string | null;
  fingerprint: string | null;
}

export interface BulkActionSuggestion {
  id: string;
  label: string;
  description: string;
  action_type: 'exclude_rows' | 'hide_column' | 'exclude_similar';
  affected_row_numbers: number[];
  affected_columns: string[];
  anchor_row_number?: number | null;
}

export interface CsvImportStudioAnalyzeResponse {
  columns: string[];
  column_profiles: ColumnProfile[];
  suggested_mapping: StudioColumnMapping[];
  rows: ImportStudioRow[];
  row_count: number;
  default_currency: string | null;
  default_module_type: string | null;
  bulk_suggestions: BulkActionSuggestion[];
  warnings: string[];
}

export interface StudioRowOverride {
  included?: boolean;
  identifier?: string;
  quantity?: number;
  price_per_unit?: number;
  currency?: string;
  trade_date?: string;
  module_type?: string;
  transaction_type?: string;
  note?: string;
}

export interface CsvImportStudioRequest {
  mapping: Record<string, ImportField>;
  rows: Record<string, string>[];
  excluded_row_numbers?: number[];
  hidden_columns?: string[];
  row_overrides?: Record<string, StudioRowOverride>;
  default_module_type?: string;
  default_currency?: string;
  default_trade_date?: string;
}

export interface CsvImportStudioPreviewResponse {
  studio_rows: ImportStudioRow[];
  bulk_suggestions: BulkActionSuggestion[];
  import_preview: CsvImportPreviewResponse;
  warnings: string[];
}

export interface CsvAnalyzeProgress {
  phase: string;
  progress: number;
  message: string;
  current?: number;
  total?: number;
  lookup_label?: string;
  resolved_label?: string;
  resolved_ticker?: string | null;
}

export interface CsvAnalyzeResolution {
  label: string;
  ticker: string | null;
}

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

async function readSseStream<T>(
  response: Response,
  onEvent: (payload: Record<string, unknown>) => void,
  options?: {
    incompleteMessage?: string;
    errorDefaultMessage?: string;
  },
): Promise<T> {
  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('Streaming not supported in this browser');
  }

  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (value) {
      buffer += decoder.decode(value, { stream: true });
    }
    if (done && !buffer) break;

    let boundary = buffer.indexOf('\n\n');
    while (boundary >= 0) {
      const chunk = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const result = parseSseChunk<T>(chunk, onEvent, options);
      if (result !== undefined) return result;
      boundary = buffer.indexOf('\n\n');
    }

    if (done) {
      if (buffer.trim()) {
        const result = parseSseChunk<T>(buffer, onEvent, options);
        if (result !== undefined) return result;
      }
      break;
    }
  }

  throw new Error(options?.incompleteMessage ?? 'Stream ended before completion');
}

function parseSseChunk<T>(
  chunk: string,
  onEvent: (payload: Record<string, unknown>) => void,
  options?: {
    incompleteMessage?: string;
    errorDefaultMessage?: string;
  },
): T | undefined {
  for (const line of chunk.split('\n')) {
    if (!line.startsWith('data: ')) continue;
    const payload = JSON.parse(line.slice(6)) as Record<string, unknown>;
    onEvent(payload);
    if (payload.type === 'complete' && payload.data) {
      return payload.data as T;
    }
    if (payload.type === 'error') {
      throw new Error(String(payload.message ?? options?.errorDefaultMessage ?? 'Operation failed'));
    }
  }
  return undefined;
}

const csvImportService = {
  analyzeStudio: async (file: File): Promise<CsvImportStudioAnalyzeResponse> => {
    const form = new FormData();
    form.append('file', file);
    const response: AxiosResponse<CsvImportStudioAnalyzeResponse> = await api.post(
      '/assets/import/studio/analyze',
      form,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    );
    return response.data;
  },

  analyzeStudioWithProgress: async (
    file: File,
    onProgress: (progress: CsvAnalyzeProgress) => void,
  ): Promise<CsvImportStudioAnalyzeResponse> => {
    const token = localStorage.getItem('auth_token');
    const form = new FormData();
    form.append('file', file);
    const response = await fetch(`${API_BASE_URL}/assets/import/studio/analyze/stream`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    });
    if (!response.ok) {
      let detail = 'Failed to analyze CSV';
      try {
        const body = await response.json() as { detail?: string };
        if (body.detail) detail = body.detail;
      } catch {
        // ignore parse errors
      }
      throw new Error(detail);
    }
    return readSseStream<CsvImportStudioAnalyzeResponse>(response, (payload) => {
      if (payload.type !== 'progress') return;
      if (payload.message == null || payload.progress == null) return;
      onProgress({
        phase: String(payload.phase ?? 'parsing'),
        progress: Number(payload.progress),
        message: String(payload.message),
        current: payload.current == null ? undefined : Number(payload.current),
        total: payload.total == null ? undefined : Number(payload.total),
        lookup_label: payload.lookup_label == null ? undefined : String(payload.lookup_label),
        resolved_label: payload.resolved_label == null ? undefined : String(payload.resolved_label),
        resolved_ticker: payload.resolved_ticker == null
          ? undefined
          : String(payload.resolved_ticker),
      });
    });
  },

  previewStudio: async (payload: CsvImportStudioRequest): Promise<CsvImportStudioPreviewResponse> => {
    const response: AxiosResponse<CsvImportStudioPreviewResponse> = await api.post(
      '/assets/import/studio/preview',
      payload,
    );
    return response.data;
  },

  commitStudio: async (payload: CsvImportStudioRequest): Promise<CsvImportCommitResponse> => {
    const response: AxiosResponse<CsvImportCommitResponse> = await api.post(
      '/assets/import/studio/commit',
      payload,
    );
    return response.data;
  },

  commitStudioWithProgress: async (
    payload: CsvImportStudioRequest,
    onProgress: (progress: CsvAnalyzeProgress) => void,
  ): Promise<CsvImportCommitResponse> => {
    const token = localStorage.getItem('auth_token');
    const response = await fetch(`${API_BASE_URL}/assets/import/studio/commit/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      let detail = 'Failed to import CSV';
      try {
        const body = await response.json() as { detail?: string };
        if (body.detail) detail = body.detail;
      } catch {
        // ignore parse errors
      }
      throw new Error(detail);
    }
    return readSseStream<CsvImportCommitResponse>(response, (payload) => {
      if (payload.type !== 'progress') return;
      if (payload.message == null || payload.progress == null) return;
      onProgress({
        phase: String(payload.phase ?? 'validating'),
        progress: Number(payload.progress),
        message: String(payload.message),
        current: payload.current == null ? undefined : Number(payload.current),
        total: payload.total == null ? undefined : Number(payload.total),
        lookup_label: payload.lookup_label == null ? undefined : String(payload.lookup_label),
        resolved_label: payload.resolved_label == null ? undefined : String(payload.resolved_label),
        resolved_ticker: payload.resolved_ticker == null
          ? undefined
          : String(payload.resolved_ticker),
      });
    }, {
      incompleteMessage: 'CSV import stream ended before completion',
      errorDefaultMessage: 'CSV import failed',
    });
  },

  undoImportBatch: async (batchId: number): Promise<CsvImportCommitResponse> => {
    const response: AxiosResponse<CsvImportCommitResponse> = await api.post(
      `/assets/import/batches/${batchId}/undo`,
    );
    return response.data;
  },

  finalizeImportBatch: async (
    batchId: number,
    options?: { rebuild_snapshots?: boolean },
  ): Promise<{
    snapshot_rebuild_scheduled: boolean;
    already_finalized: boolean;
    snapshot_impact?: 'none' | 'minor' | 'substantial';
  }> => {
    const response = await api.post<{
      snapshot_rebuild_scheduled: boolean;
      already_finalized: boolean;
      snapshot_impact?: 'none' | 'minor' | 'substantial';
    }>(
      `/assets/import/batches/${batchId}/finalize`,
      { rebuild_snapshots: options?.rebuild_snapshots ?? false },
    );
    return response.data;
  },
};

export default csvImportService;
