import api from '@api/apiClient';
import type { AxiosResponse } from 'axios';

export type DailyBriefModelTier = 'fastest' | 'balanced' | 'smartest';

export interface OllamaModelOption {
  id: string;
  label: string;
  tier: DailyBriefModelTier;
  available: boolean;
}

export interface OllamaModelsResponse {
  default: string;
  models: OllamaModelOption[];
}

export interface OllamaStatusResponse {
  available: boolean;
  model: string;
  base_url: string;
  message?: string | null;
}

export type BriefItemKind = 'trade' | 'tip' | 'insight' | 'action';
export type BriefItemPriority = 'high' | 'medium' | 'low';

export interface AiDailyBriefItem {
  kind: BriefItemKind;
  title: string;
  detail: string;
  priority: BriefItemPriority;
}

export interface AiDailyBriefResponse {
  currency: string;
  headline: string;
  items: AiDailyBriefItem[];
  model: string;
  source: 'ai' | 'fallback';
  snapshot_id?: number | null;
  generated_at?: string | null;
}

export interface AiStreamProgress {
  phase: string;
  progress: number;
  message: string;
  estimated?: boolean;
  approx_tokens?: number;
}

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function buildBriefStreamUrl(
  token: string,
  displayCurrency?: string,
  refresh = false,
  model?: string,
): string {
  const params = new URLSearchParams({ token });
  if (displayCurrency) params.set('display_currency', displayCurrency);
  if (refresh) params.set('refresh', 'true');
  if (model) params.set('model', model);
  return `${API_BASE_URL}/analytics/ai/daily-brief/stream?${params.toString()}`;
}

function streamDailyBrief(
  token: string,
  displayCurrency: string | undefined,
  refresh: boolean,
  onProgress: (progress: AiStreamProgress) => void,
  model?: string,
): Promise<AiDailyBriefResponse> {
  return new Promise((resolve, reject) => {
    const es = new EventSource(buildBriefStreamUrl(token, displayCurrency, refresh, model));

    const finish = (fn: () => void) => {
      es.close();
      fn();
    };

    es.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data as string) as {
          type: string;
          phase?: string;
          progress?: number;
          message?: string;
          estimated?: boolean;
          approx_tokens?: number;
          data?: AiDailyBriefResponse;
        };

        if (payload.type === 'progress' && payload.message != null && payload.progress != null) {
          onProgress({
            phase: payload.phase ?? 'preparing',
            progress: payload.progress,
            message: payload.message,
            estimated: payload.estimated,
            approx_tokens: payload.approx_tokens,
          });
          return;
        }

        if (payload.type === 'complete' && payload.data) {
          finish(() => resolve(payload.data!));
          return;
        }

        if (payload.type === 'error') {
          finish(() => reject(new Error((payload as { message?: string }).message ?? 'Brief generation failed')));
        }
      } catch (err) {
        finish(() => reject(err instanceof Error ? err : new Error('Invalid stream event')));
      }
    };

    es.onerror = () => {
      finish(() => reject(new Error('Connection lost while generating brief')));
    };
  });
}

const aiInsightsService = {
  getStatus: async (): Promise<OllamaStatusResponse> => {
    const res: AxiosResponse<OllamaStatusResponse> = await api.get('/analytics/ai/status');
    return res.data;
  },

  listModels: async (): Promise<OllamaModelsResponse> => {
    const res: AxiosResponse<OllamaModelsResponse> = await api.get('/analytics/ai/models');
    return res.data;
  },

  getDailyBrief: async (
    displayCurrency?: string,
    refresh = false,
    model?: string,
  ): Promise<AiDailyBriefResponse> => {
    const params: Record<string, string | boolean> = {};
    if (displayCurrency) params.display_currency = displayCurrency;
    if (refresh) params.refresh = true;
    if (model) params.model = model;
    const res: AxiosResponse<AiDailyBriefResponse> = await api.get('/analytics/ai/daily-brief', {
      params,
    });
    return res.data;
  },

  getCachedDailyBrief: async (
    displayCurrency?: string,
  ): Promise<AiDailyBriefResponse | null> => {
    const params: Record<string, string | boolean> = { cache_only: true };
    if (displayCurrency) params.display_currency = displayCurrency;
    const res: AxiosResponse<AiDailyBriefResponse> = await api.get('/analytics/ai/daily-brief', {
      params,
      timeout: 5000,
      validateStatus: (status) => status === 200 || status === 404,
    });
    if (res.status === 404) {
      return null;
    }
    return res.data;
  },

  streamDailyBrief,
};

export { streamDailyBrief };
export default aiInsightsService;
