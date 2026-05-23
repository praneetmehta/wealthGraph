import { useQuery } from '@tanstack/react-query';
import aiInsightsService from '../services/aiInsightsService';

export const aiInsightsQueryKeys = {
  status: ['ai', 'status'] as const,
};

/** Ollama status for the home daily brief (not used for analytics diversification). */
export function useAiInsights() {
  const statusQuery = useQuery({
    queryKey: aiInsightsQueryKeys.status,
    queryFn: () => aiInsightsService.getStatus(),
    refetchInterval: 30_000,
    staleTime: 15_000,
  });

  const isAvailable = statusQuery.data?.available === true;

  return {
    status: statusQuery.data,
    isStatusLoading: statusQuery.isLoading,
    isAvailable,
    isOffline: statusQuery.isSuccess && !isAvailable,
    refetchStatus: statusQuery.refetch,
  };
}
