import { create } from 'zustand';
import type { QueryClient } from '@tanstack/react-query';
import {
  streamNewsInsights,
  type AiStreamProgress,
  type NewsActionableInsightsResponse,
} from '../services/newsService';
import { newsInsightsQueryKeys } from '../newsInsightsKeys';

interface RunGenerationParams {
  token: string;
  currency: string;
  categoryId: string;
  model: string;
}

interface NewsInsightsGenerationState {
  isGenerating: boolean;
  progress: AiStreamProgress | null;
  generateError: string | null;
  generatingCategoryId: string | null;
  registerQueryClient: (client: QueryClient) => void;
  runGeneration: (params: RunGenerationParams) => Promise<NewsActionableInsightsResponse>;
  clearError: () => void;
}

let queryClientRef: QueryClient | null = null;
const activeByCategory = new Map<string, Promise<NewsActionableInsightsResponse>>();

const useNewsInsightsGenerationStore = create<NewsInsightsGenerationState>((set) => ({
  isGenerating: false,
  progress: null,
  generateError: null,
  generatingCategoryId: null,

  registerQueryClient: (client) => {
    queryClientRef = client;
  },

  clearError: () => set({ generateError: null }),

  runGeneration: async ({ token, currency, categoryId, model }) => {
    const existing = activeByCategory.get(categoryId);
    if (existing) {
      return existing;
    }

    set({
      isGenerating: true,
      generateError: null,
      generatingCategoryId: categoryId,
      progress: { phase: 'preparing', progress: 2, message: 'Connecting…' },
    });

    const promise = streamNewsInsights(
      token,
      categoryId,
      currency,
      true,
      (progress) => set({ progress }),
      model,
    );
    activeByCategory.set(categoryId, promise);

    try {
      const data = await promise;
      queryClientRef?.setQueryData(
        newsInsightsQueryKeys.insights(categoryId, currency),
        data,
      );
      set({
        progress: {
          phase: 'complete',
          progress: 100,
          message: 'Insights ready',
        },
      });
      return data;
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to generate insights';
      set({ generateError: message });
      throw error;
    } finally {
      activeByCategory.delete(categoryId);
      set({
        isGenerating: false,
        generatingCategoryId: null,
        progress: null,
      });
    }
  },
}));

export default useNewsInsightsGenerationStore;
