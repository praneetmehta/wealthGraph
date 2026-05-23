import api from '@api/apiClient';
import type { AxiosResponse } from 'axios';
import type {
  AiDailyBriefItem,
  AiStreamProgress,
} from '@features/analytics/services/aiInsightsService';

export type { AiStreamProgress };

export interface NewsCategory {
  id: string;
  label: string;
  color: string;
  description: string;
}

export interface NewsArticle {
  id: string;
  title: string;
  url: string;
  source: string | null;
  summary: string | null;
  thumbnail_url: string | null;
  published_at: string | null;
  category_id: string;
}

export interface NewsFeedResponse {
  category: NewsCategory;
  articles: NewsArticle[];
  fetched_at: string;
  cache_ttl_seconds: number;
  personalized: boolean;
  holdings_queried: string[];
}

export interface NewsOverviewResponse {
  categories: NewsCategory[];
  default_category_id: string;
}

export interface NewsActionableInsightsResponse {
  category_id: string;
  currency: string;
  headline: string;
  items: AiDailyBriefItem[];
  model: string;
  source: 'ai' | 'fallback';
  generated_at?: string | null;
}

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function buildInsightsStreamUrl(
  token: string,
  categoryId: string,
  displayCurrency?: string,
  refresh = true,
  model?: string,
): string {
  const params = new URLSearchParams({ token, category: categoryId });
  if (displayCurrency) params.set('display_currency', displayCurrency);
  if (refresh) params.set('refresh', 'true');
  if (model) params.set('model', model);
  return `${API_BASE_URL}/news/insights/stream?${params.toString()}`;
}

export function streamNewsInsights(
  token: string,
  categoryId: string,
  displayCurrency: string | undefined,
  refresh: boolean,
  onProgress: (progress: AiStreamProgress) => void,
  model?: string,
): Promise<NewsActionableInsightsResponse> {
  return new Promise((resolve, reject) => {
    const es = new EventSource(
      buildInsightsStreamUrl(token, categoryId, displayCurrency, refresh, model),
    );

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
          data?: NewsActionableInsightsResponse;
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
          finish(() => reject(new Error((payload as { message?: string }).message ?? 'Insight generation failed')));
        }
      } catch (err) {
        finish(() => reject(err instanceof Error ? err : new Error('Invalid stream event')));
      }
    };

    es.onerror = () => {
      finish(() => reject(new Error('Connection lost while generating insights')));
    };
  });
}

export const newsService = {
  getOverview: async (): Promise<NewsOverviewResponse> => {
    const res: AxiosResponse<NewsOverviewResponse> = await api.get('/news/overview');
    return res.data;
  },

  getFeed: async (categoryId: string, refresh = false): Promise<NewsFeedResponse> => {
    const res: AxiosResponse<NewsFeedResponse> = await api.get('/news/feed', {
      params: { category: categoryId, refresh },
    });
    return res.data;
  },

  getCachedInsights: async (
    categoryId: string,
    displayCurrency?: string,
  ): Promise<NewsActionableInsightsResponse | null> => {
    const params: Record<string, string | boolean> = { category: categoryId, cache_only: true };
    if (displayCurrency) params.display_currency = displayCurrency;
    const res: AxiosResponse<NewsActionableInsightsResponse> = await api.get('/news/insights', {
      params,
      timeout: 5000,
      validateStatus: (status) => status === 200 || status === 404,
    });
    if (res.status === 404) {
      return null;
    }
    return res.data;
  },

  getInsights: async (
    categoryId: string,
    displayCurrency?: string,
    refresh = false,
    model?: string,
  ): Promise<NewsActionableInsightsResponse> => {
    const params: Record<string, string | boolean> = { category: categoryId };
    if (displayCurrency) params.display_currency = displayCurrency;
    if (refresh) params.refresh = true;
    if (model) params.model = model;
    const res: AxiosResponse<NewsActionableInsightsResponse> = await api.get('/news/insights', {
      params,
    });
    return res.data;
  },
};
