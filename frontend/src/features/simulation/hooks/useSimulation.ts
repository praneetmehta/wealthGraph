import { useQuery } from '@tanstack/react-query';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import simulationService, { type BenchmarkId } from '../services/simulationService';

export const simulationQueryKeys = {
  all: (currency: string, benchmark: BenchmarkId) => ['simulation', currency, benchmark] as const,
};

export function useSimulation(benchmark: BenchmarkId = 'sp500') {
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);

  const query = useQuery({
    queryKey: simulationQueryKeys.all(displayCurrency, benchmark),
    queryFn: () => simulationService.getSimulation(benchmark, displayCurrency),
    staleTime: 5 * 60_000,
  });

  const data = query.data;
  const isReady = data?.benchmark.id === benchmark;

  return {
    data: isReady ? data : undefined,
    isInitialLoading: query.isLoading,
    isFetchingBenchmark: query.isFetching,
    displayCurrency,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}
