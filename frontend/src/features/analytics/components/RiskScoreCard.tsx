import React, { useMemo } from 'react';
import { Zap } from 'lucide-react';
import { FlowNumber } from '@components/shared/FlowNumber';
import AnalyticsWidgetShell from './AnalyticsWidgetShell';
import { computeRiskInsight } from '../utils/riskScore';
import type { AnalyticsSummary } from '../services/analyticsService';
import type { ProfileResponse } from '@features/onboarding/services/onboardingService';

interface RiskScoreCardProps {
  summary?: AnalyticsSummary;
  profile?: ProfileResponse;
  isLoading?: boolean;
  compact?: boolean;
}

const RiskScoreCard: React.FC<RiskScoreCardProps> = ({ summary, profile, isLoading, compact = false }) => {
  const insight = useMemo(() => {
    if (!summary) return null;
    return computeRiskInsight(summary, profile?.preference_vector ?? null);
  }, [summary, profile]);

  const isEmpty = !isLoading && !summary;

  return (
    <AnalyticsWidgetShell
      title="Risk-Adjusted Score"
      subtitle="How snapshot volatility and drawdown match your risk profile"
      icon={Zap}
      color="#d4a84a"
      isLoading={isLoading}
      isEmpty={isEmpty}
      emptyTitle="No portfolio metrics"
      emptyMessage="Add assets and snapshots to compute risk alignment."
      compact={compact}
    >
      {insight && summary && (
        <div className={`flex flex-col ${compact ? 'gap-3' : 'gap-5'}`}>
          <div>
            <p className={`font-bold tracking-tight ${compact ? 'text-3xl' : 'text-4xl'}`} style={{ color: insight.color }}>
              <FlowNumber value={insight.score} format={{ maximumFractionDigits: 0 }} />
            </p>
            <p className="text-sm font-semibold mt-1" style={{ color: 'var(--text-primary)' }}>{insight.label}</p>
            <p className={`leading-relaxed mt-1.5 sm:mt-2 ${compact ? 'text-[11px] line-clamp-3 sm:line-clamp-none sm:text-xs' : 'text-xs'}`} style={{ color: 'var(--text-secondary)' }}>
              {insight.explanation}
            </p>
          </div>

          <div className="h-1.5 sm:h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--bg-input)' }}>
            <div
              className="h-full rounded-full transition-all duration-500"
              style={{ width: `${insight.score}%`, backgroundColor: insight.color }}
            />
          </div>

          <ul className={`space-y-2 ${compact ? 'hidden sm:block' : ''}`}>
            {insight.bullets.map(bullet => (
              <li key={bullet} className="text-xs leading-relaxed flex gap-2" style={{ color: 'var(--text-secondary)' }}>
                <span style={{ color: insight.color }}>•</span>
                <span>{bullet}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </AnalyticsWidgetShell>
  );
};

export default RiskScoreCard;
