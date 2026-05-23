import React, { useMemo } from 'react';
import { RefreshCw } from 'lucide-react';
import { useSnapshots } from '@features/snapshots/hooks/useSnapshots';
import { useAssets } from '@features/assets/hooks/useAssets';
import { useAnalytics } from '@features/analytics/hooks/useAnalytics';
import { computePortfolioComposition } from '@features/analytics/utils/portfolioMetrics';
import {
  areCurrentValuesInDisplayCurrency,
  mergePnLIntoPortfolioComposition,
} from '@features/analytics/utils/displayCurrencyConsistency';
import NetWorthChart from '@features/analytics/components/NetWorthChart';
import PLWaterfallChart from '@features/analytics/components/PLWaterfallChart';
import PortfolioHealthPanel from '@features/analytics/components/PortfolioHealthPanel';
import AllocationStackChart from '@features/analytics/components/AllocationStackChart';
import DiversificationCard from '@features/analytics/components/DiversificationCard';
import RiskScoreCard from '@features/analytics/components/RiskScoreCard';
import CategoryPnLChart from '@features/analytics/components/CategoryPnLChart';
import CashFlowChart from '@features/analytics/components/CashFlowChart';
import PlannedWidgetsRow from '@features/analytics/components/PlannedWidgetsRow';
import AnalyticsMoreSection from '@features/analytics/components/AnalyticsMoreSection';
import { moduleOrderFromTaxonomy } from '@/constants/assetTaxonomy';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';

const AnalyticsPage: React.FC = () => {
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const { history, latestSnapshot, isLoading: snapshotsLoading, isSavingSnapshot, saveSnapshot } = useSnapshots();
  const { assetsWithValues, isLoading: assetsLoading, moduleMeta, taxonomy, currentValues } = useAssets();
  const {
    pnl,
    allocation,
    cashflow,
    summary,
    profile,
    isPnLLoading,
    isAllocationLoading,
    isCashflowLoading,
    isSummaryLoading,
  } = useAnalytics();

  const moduleOrder = useMemo(
    () => moduleOrderFromTaxonomy(taxonomy ?? []),
    [taxonomy],
  );

  const portfolioComposition = useMemo(() => {
    if (assetsWithValues.length === 0) return null;
    const valuesReady = areCurrentValuesInDisplayCurrency(
      currentValues,
      displayCurrency,
    );
    const base = computePortfolioComposition(assetsWithValues, moduleMeta);
    return mergePnLIntoPortfolioComposition(base, pnl, displayCurrency, valuesReady);
  }, [assetsWithValues, moduleMeta, pnl, displayCurrency, currentValues]);

  const currentNetWorth = useMemo(() => {
    if (pnl && pnl.currency === displayCurrency) {
      return pnl.total_current_value;
    }
    if (!areCurrentValuesInDisplayCurrency(currentValues, displayCurrency)) {
      return summary?.net_worth ?? 0;
    }
    return assetsWithValues.reduce((sum, asset) => sum + (asset.live?.current_value ?? 0), 0);
  }, [assetsWithValues, currentValues, displayCurrency, pnl, summary]);

  const analyticsCurrency = pnl?.currency ?? summary?.currency ?? displayCurrency;

  return (
    <div className="max-w-6xl mx-auto pb-2">
      <div className="flex items-center justify-between gap-3 mb-4 lg:mb-6">
        <h1 className="text-2xl lg:text-4xl font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
          Analytics
        </h1>
        <button
          onClick={() => saveSnapshot()}
          disabled={isSavingSnapshot}
          className="flex items-center gap-1.5 sm:gap-2 text-xs sm:text-sm font-semibold px-3 py-1.5 sm:px-4 sm:py-2 rounded-full transition-all disabled:opacity-40 hover:brightness-110 active:scale-[0.98] shrink-0"
          style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
        >
          <RefreshCw className={`w-3.5 h-3.5 sm:w-4 sm:h-4 ${isSavingSnapshot ? 'animate-spin' : ''}`} />
          {isSavingSnapshot ? 'Saving…' : 'Save'}
        </button>
      </div>

      <NetWorthChart
        history={history}
        currentNetWorth={currentNetWorth}
        latestSnapshot={latestSnapshot}
        currency={analyticsCurrency}
        isLoading={snapshotsLoading}
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 lg:gap-4 mb-3 lg:mb-4">
        <PortfolioHealthPanel
          metrics={portfolioComposition}
          currency={analyticsCurrency}
          isLoading={assetsLoading}
          compact
        />
        <div className="hidden lg:block">
          <PLWaterfallChart data={pnl} isLoading={isPnLLoading} />
        </div>
      </div>

      <div className="mb-3 lg:mb-4">
        <CategoryPnLChart
          data={pnl}
          moduleMeta={moduleMeta}
          moduleOrder={moduleOrder}
          isLoading={isPnLLoading}
          compact
        />
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-2 gap-3 lg:gap-4 mb-3 lg:mb-4">
        <RiskScoreCard summary={summary} profile={profile} isLoading={isSummaryLoading} compact />
        <DiversificationCard summary={summary} pnl={pnl} isLoading={isSummaryLoading || isPnLLoading} compact />
      </div>

      <AnalyticsMoreSection>
        <div className="lg:hidden">
          <PLWaterfallChart data={pnl} isLoading={isPnLLoading} compact />
        </div>
        <AllocationStackChart data={allocation} isLoading={isAllocationLoading} compact />
        <CashFlowChart data={cashflow} isLoading={isCashflowLoading} compact />
      </AnalyticsMoreSection>

      <PlannedWidgetsRow compact />
    </div>
  );
};

export default AnalyticsPage;
