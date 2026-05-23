import { create } from 'zustand';
import type { QueryClient } from '@tanstack/react-query';
import aiInsightsService, {
  type AiDailyBriefResponse,
  type AiStreamProgress,
} from '@features/analytics/services/aiInsightsService';
import { dailyBriefQueryKeys } from '@features/today/dailyBriefKeys';

interface RunGenerationParams {
  token: string;
  currency: string;
  model: string;
}

interface DailyBriefGenerationState {
  isGenerating: boolean;
  progress: AiStreamProgress | null;
  generateError: string | null;
  generatingModel: string | null;
  generatingCurrency: string | null;
  registerQueryClient: (client: QueryClient) => void;
  runGeneration: (params: RunGenerationParams) => Promise<AiDailyBriefResponse>;
  clearError: () => void;
}

let queryClientRef: QueryClient | null = null;
let activeGeneration: Promise<AiDailyBriefResponse> | null = null;

const useDailyBriefGenerationStore = create<DailyBriefGenerationState>((set) => ({
  isGenerating: false,
  progress: null,
  generateError: null,
  generatingModel: null,
  generatingCurrency: null,

  registerQueryClient: (client) => {
    queryClientRef = client;
  },

  clearError: () => set({ generateError: null }),

  runGeneration: async ({ token, currency, model }) => {
    if (activeGeneration) {
      return activeGeneration;
    }

    set({
      isGenerating: true,
      generateError: null,
      generatingModel: model,
      generatingCurrency: currency,
      progress: { phase: 'preparing', progress: 2, message: 'Connecting…' },
    });

    activeGeneration = aiInsightsService.streamDailyBrief(
      token,
      currency,
      true,
      (progress) => set({ progress }),
      model,
    );

    try {
      const data = await activeGeneration;
      queryClientRef?.setQueryData(dailyBriefQueryKeys.brief(currency), data);
      set({
        progress: {
          phase: 'complete',
          progress: 100,
          message: 'Suggestions ready',
        },
      });
      return data;
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to generate brief';
      set({ generateError: message });
      throw error;
    } finally {
      activeGeneration = null;
      set({
        isGenerating: false,
        generatingModel: null,
        generatingCurrency: null,
        progress: null,
      });
    }
  },
}));

export default useDailyBriefGenerationStore;
