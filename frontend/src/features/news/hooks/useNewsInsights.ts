import { useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import aiInsightsService from '@features/analytics/services/aiInsightsService';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import useAuthStore from '@store/useAuthStore';
import useAiModelStore from '@store/useAiModelStore';
import useNewsInsightsGenerationStore from '../store/useNewsInsightsGenerationStore';
import { newsInsightsQueryKeys } from '../newsInsightsKeys';
import { newsService } from '../services/newsService';

export function useNewsInsights(categoryId: string) {
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const dailyBriefModel = useAiModelStore((s) => s.dailyBriefModel);
  const setDailyBriefModel = useAiModelStore((s) => s.setDailyBriefModel);
  const token = useAuthStore((s) => s.token);
  const queryClient = useQueryClient();

  const isGenerating = useNewsInsightsGenerationStore((s) => s.isGenerating);
  const generatingCategoryId = useNewsInsightsGenerationStore((s) => s.generatingCategoryId);
  const progress = useNewsInsightsGenerationStore((s) => s.progress);
  const generateError = useNewsInsightsGenerationStore((s) => s.generateError);
  const runGeneration = useNewsInsightsGenerationStore((s) => s.runGeneration);
  const clearError = useNewsInsightsGenerationStore((s) => s.clearError);
  const registerQueryClient = useNewsInsightsGenerationStore((s) => s.registerQueryClient);

  useEffect(() => {
    registerQueryClient(queryClient);
  }, [queryClient, registerQueryClient]);

  const modelsQuery = useQuery({
    queryKey: ['ollamaModels'],
    queryFn: () => aiInsightsService.listModels(),
    staleTime: 60_000,
    enabled: Boolean(token),
  });

  const insightsQuery = useQuery({
    queryKey: newsInsightsQueryKeys.insights(categoryId, displayCurrency),
    queryFn: () => newsService.getCachedInsights(categoryId, displayCurrency),
    staleTime: Infinity,
    gcTime: 24 * 60 * 60_000,
    refetchOnMount: true,
    refetchOnWindowFocus: false,
    retry: false,
    enabled: Boolean(token) && Boolean(categoryId),
  });

  const generateInsights = async () => {
    if (!token) {
      throw new Error('Not authenticated');
    }
    clearError();
    return runGeneration({
      token,
      currency: displayCurrency,
      categoryId,
      model: dailyBriefModel,
    });
  };

  const selectModel = (modelId: string) => {
    if (modelId === dailyBriefModel) return;
    setDailyBriefModel(modelId);
    clearError();
  };

  const insights = insightsQuery.data ?? null;
  const isGeneratingThisCategory = isGenerating && generatingCategoryId === categoryId;

  return {
    insights,
    hasCachedInsights: Boolean(insights),
    progress: isGeneratingThisCategory ? progress : null,
    isLoadingCache: insightsQuery.isFetching && insightsQuery.data === undefined && !isGeneratingThisCategory,
    isGenerating: isGeneratingThisCategory,
    generateError: isGeneratingThisCategory ? generateError : null,
    generateInsights,
    dailyBriefModel,
    selectModel,
    modelOptions: modelsQuery.data?.models ?? [],
    modelsLoading: modelsQuery.isLoading,
    modelMismatch: Boolean(insights?.model && insights.model !== dailyBriefModel),
  };
}
