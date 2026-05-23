import { useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useLocation } from 'react-router-dom';
import { isAxiosError } from 'axios';
import aiInsightsService from '@features/analytics/services/aiInsightsService';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import useAuthStore from '@store/useAuthStore';
import useAiModelStore from '@store/useAiModelStore';
import useDailyBriefGenerationStore from '@store/useDailyBriefGenerationStore';
import { dailyBriefQueryKeys } from '../dailyBriefKeys';

export { dailyBriefQueryKeys };

export function useDailyBrief() {
  const location = useLocation();
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const dailyBriefModel = useAiModelStore((s) => s.dailyBriefModel);
  const setDailyBriefModel = useAiModelStore((s) => s.setDailyBriefModel);
  const token = useAuthStore((s) => s.token);
  const queryClient = useQueryClient();

  const isGenerating = useDailyBriefGenerationStore((s) => s.isGenerating);
  const progress = useDailyBriefGenerationStore((s) => s.progress);
  const generateError = useDailyBriefGenerationStore((s) => s.generateError);
  const runGeneration = useDailyBriefGenerationStore((s) => s.runGeneration);
  const clearError = useDailyBriefGenerationStore((s) => s.clearError);
  const registerQueryClient = useDailyBriefGenerationStore((s) => s.registerQueryClient);

  useEffect(() => {
    registerQueryClient(queryClient);
  }, [queryClient, registerQueryClient]);

  const modelsQuery = useQuery({
    queryKey: dailyBriefQueryKeys.models(),
    queryFn: () => aiInsightsService.listModels(),
    staleTime: 60_000,
    enabled: Boolean(token),
  });

  const briefQuery = useQuery({
    queryKey: dailyBriefQueryKeys.brief(displayCurrency),
    queryFn: async () => {
      try {
        return await aiInsightsService.getCachedDailyBrief(displayCurrency);
      } catch (error) {
        if (isAxiosError(error) && (error.response?.status === 404 || error.code === 'ECONNABORTED')) {
          return null;
        }
        throw error;
      }
    },
    staleTime: Infinity,
    gcTime: 24 * 60 * 60_000,
    refetchOnMount: true,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    retry: false,
    enabled: Boolean(token),
  });

  // Pick up cache written while the user was on another tab/page.
  useEffect(() => {
    if (location.pathname !== '/' || isGenerating) return;
    void queryClient.refetchQueries({ queryKey: dailyBriefQueryKeys.brief(displayCurrency) });
  }, [location.pathname, isGenerating, displayCurrency, queryClient]);

  const generateBrief = async () => {
    if (!token) {
      throw new Error('Not authenticated');
    }
    clearError();
    return runGeneration({
      token,
      currency: displayCurrency,
      model: dailyBriefModel,
    });
  };

  const selectModel = (modelId: string) => {
    if (modelId === dailyBriefModel) return;
    setDailyBriefModel(modelId);
    clearError();
  };

  const brief = briefQuery.data ?? null;

  return {
    brief,
    hasCachedBrief: Boolean(brief),
    progress,
    isLoadingCache: briefQuery.isFetching && briefQuery.data === undefined && !isGenerating,
    isGenerating,
    isError: briefQuery.isError,
    generateError,
    generateBrief,
    dailyBriefModel,
    selectModel,
    modelOptions: modelsQuery.data?.models ?? [],
    modelsLoading: modelsQuery.isLoading,
    modelMismatch: Boolean(brief?.model && brief.model !== dailyBriefModel),
  };
};
