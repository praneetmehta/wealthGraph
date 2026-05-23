import React, { useMemo } from 'react';
import { PieChart } from 'lucide-react';
import { FlowNumber } from '@components/shared/FlowNumber';
import AnalyticsWidgetShell from './AnalyticsWidgetShell';
import { computeDiversificationInsight } from '../utils/diversificationInsight';
import type { AnalyticsSummary, PnLResponse } from '../services/analyticsService';

interface DiversificationCardProps {
  summary?: AnalyticsSummary;
  pnl?: PnLResponse;
  isLoading?: boolean;
  compact?: boolean;
}

const DiversificationCard: React.FC<DiversificationCardProps> = ({ summary, pnl, isLoading, compact = false }) => {
  const insight = useMemo(() => {
    if (!summary) return null;
    return computeDiversificationInsight(summary.diversification_score, pnl?.assets ?? []);
  }, [summary, pnl?.assets]);

  const isEmpty = !isLoading && !summary;

  return (
    <AnalyticsWidgetShell
      title="Diversification"
      subtitle="Herfindahl-based spread across asset modules"
      icon={PieChart}
      color="#7aaad4"
      isLoading={isLoading}
      isEmpty={isEmpty}
      emptyTitle="No portfolio metrics"
      emptyMessage="Add assets to compute diversification."
      compact={compact}
    >
      {insight && summary && (
        <div className={`flex flex-col ${compact ? 'gap-3' : 'gap-5'}`}>
          <div>
            <p className={`font-bold tracking-tight ${compact ? 'text-3xl' : 'text-4xl'}`} style={{ color: insight.color }}>
              <FlowNumber value={insight.score} format={{ maximumFractionDigits: 0 }} />
            </p>
            <p className="text-sm font-semibold mt-1" style={{ color: 'var(--text-primary)' }}>
              {insight.label}
            </p>
            <p className={`mt-1 ${compact ? 'hidden sm:block text-xs' : 'text-xs'}`} style={{ color: 'var(--text-dimmed)' }}>
              Rule-based score · 0–100
            </p>
          </div>

          <div className="h-1.5 sm:h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--bg-input)' }}>
            <div
              className="h-full rounded-full transition-all duration-500"
              style={{ width: `${insight.score}%`, backgroundColor: insight.color }}
            />
          </div>

          <p className={`leading-relaxed ${compact ? 'text-[11px] line-clamp-3 sm:line-clamp-none sm:text-xs' : 'text-xs'}`} style={{ color: 'var(--text-secondary)' }}>
            {insight.summary}
          </p>

          <ul className={`space-y-2 ${compact ? 'hidden sm:block' : ''}`}>
            {insight.bullets.map((bullet) => (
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

export default DiversificationCard;
