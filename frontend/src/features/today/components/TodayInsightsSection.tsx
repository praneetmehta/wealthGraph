import React, { useMemo } from 'react';
import { useAnalytics } from '@features/analytics/hooks/useAnalytics';
import { useAiInsights } from '@features/analytics/hooks/useAiInsights';
import { useAssets } from '@features/assets/hooks/useAssets';
import { buildTodayStatsContext } from '../utils/buildTodayStatsContext';
import { useDailyBrief } from '../hooks/useDailyBrief';
import { useMediaQuery } from '../hooks/useMediaQuery';
import { useRotatingTodayInsights } from '../hooks/useRotatingTodayInsights';
import FixedStatCards from './FixedStatCards';
import DynamicInsightCarousel from './DynamicInsightCarousel';
import AiSuggestionsPanel from './AiSuggestionsPanel';

const TodayInsightsSection: React.FC = () => {
  const isWide = useMediaQuery('(min-width: 1024px)');
  const { summary, pnl, isSummaryLoading, isPnLLoading } = useAnalytics();
  const { moduleMeta } = useAssets();
  const {
    brief,
    progress,
    isLoadingCache,
    isGenerating,
    generateBrief,
    generateError,
    dailyBriefModel,
    selectModel,
    modelOptions,
    modelMismatch,
  } = useDailyBrief();
  const { status, isOffline } = useAiInsights();

  const stats = useMemo(
    () => buildTodayStatsContext(summary, pnl, moduleMeta),
    [summary, pnl, moduleMeta],
  );

  const statsLoading = isSummaryLoading || isPnLLoading;

  const hasAiResults = (brief?.items.length ?? 0) > 0;
  const useAiBanner = hasAiResults || isGenerating;
  const heuristicTarget = hasAiResults ? 3 : (isWide ? 6 : 3);
  const { heuristicCards, heuristicPoolSize } = useRotatingTodayInsights(stats, heuristicTarget);

  const aiPanelProps = {
    brief,
    isGenerating,
    isLoadingCache,
    progress,
    generateError,
    dailyBriefModel,
    modelOptions,
    modelMismatch,
    isOffline,
    offlineMessage: status?.message,
    onSelectModel: selectModel,
    onGenerate: () => void generateBrief(),
  };

  const insightsBlock = heuristicCards.length > 0 ? (
    <DynamicInsightCarousel
      cards={heuristicCards}
      poolSize={heuristicPoolSize}
      title="Portfolio insights"
    />
  ) : stats && !statsLoading ? (
    <div className="finance-card p-5">
      <p className="text-sm" style={{ color: 'var(--text-dimmed)' }}>
        Add assets to unlock rotating portfolio insight cards.
      </p>
    </div>
  ) : null;

  return (
    <div className="space-y-6 lg:space-y-8">
      <FixedStatCards stats={stats} isLoading={statsLoading} />

      {useAiBanner ? (
        <div className="space-y-6 lg:space-y-8">
          <AiSuggestionsPanel {...aiPanelProps} layout="banner" />
          {insightsBlock}
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-start">
          <div className="lg:col-span-7 space-y-3">
            {insightsBlock}
          </div>

          <div className="lg:col-span-5 lg:sticky lg:top-6">
            <AiSuggestionsPanel {...aiPanelProps} layout="sidebar" />
          </div>
        </div>
      )}
    </div>
  );
};

export default TodayInsightsSection;
