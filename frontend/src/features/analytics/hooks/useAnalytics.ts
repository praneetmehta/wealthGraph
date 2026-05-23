import { useQuery } from '@tanstack/react-query';
import analyticsService from '../services/analyticsService';
import onboardingService from '@features/onboarding/services/onboardingService';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';

export const analyticsQueryKeys = {
  pnl: (currency: string) => ['analytics', 'pnl', currency] as const,
  allocation: (currency: string) => ['analytics', 'allocation-history', currency] as const,
  cashflow: (currency: string) => ['analytics', 'cashflow', currency] as const,
  summary: (currency: string) => ['analytics', 'summary', currency] as const,
  profile: ['profile', 'me'] as const,
};

/** @deprecated use analyticsQueryKeys */
export const ANALYTICS_QUERY_KEYS = {
  pnl: ['analytics', 'pnl'] as const,
  allocation: ['analytics', 'allocation-history'] as const,
  cashflow: ['analytics', 'cashflow'] as const,
  summary: ['analytics', 'summary'] as const,
  profile: ['profile', 'me'] as const,
};

export function useAnalytics() {
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);

  const analyticsQueryDefaults = {
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  } as const;

  const pnlQuery = useQuery({
    ...analyticsQueryDefaults,
    queryKey: analyticsQueryKeys.pnl(displayCurrency),
    queryFn: () => analyticsService.getPnL(displayCurrency),
  });

  const allocationQuery = useQuery({
    ...analyticsQueryDefaults,
    queryKey: analyticsQueryKeys.allocation(displayCurrency),
    queryFn: () => analyticsService.getAllocationHistory(displayCurrency),
  });

  const cashflowQuery = useQuery({
    ...analyticsQueryDefaults,
    queryKey: analyticsQueryKeys.cashflow(displayCurrency),
    queryFn: () => analyticsService.getCashflow(displayCurrency),
  });

  const summaryQuery = useQuery({
    ...analyticsQueryDefaults,
    queryKey: analyticsQueryKeys.summary(displayCurrency),
    queryFn: () => analyticsService.getSummary(displayCurrency),
  });

  const profileQuery = useQuery({
    queryKey: analyticsQueryKeys.profile,
    queryFn: onboardingService.getProfile,
    staleTime: 5 * 60_000,
  });

  const isLoading =
    pnlQuery.isLoading ||
    allocationQuery.isLoading ||
    cashflowQuery.isLoading ||
    summaryQuery.isLoading;

  return {
    pnl: pnlQuery.data,
    allocation: allocationQuery.data,
    cashflow: cashflowQuery.data,
    summary: summaryQuery.data,
    profile: profileQuery.data,
    displayCurrency,
    isLoading,
    isPnLLoading: pnlQuery.isLoading,
    isAllocationLoading: allocationQuery.isLoading,
    isCashflowLoading: cashflowQuery.isLoading,
    isSummaryLoading: summaryQuery.isLoading,
  };
}
