import React from 'react';
import { Layers, TrendingDown, TrendingUp, Wallet } from 'lucide-react';
import {
  FLOW_STATIC,
  FlowCompactCurrency,
  FlowCurrency,
  FlowPercent,
  FlowSignedCurrency,
} from '@components/shared/FlowNumber';
import AnalyticsWidgetShell from './AnalyticsWidgetShell';
import type { PortfolioComposition } from '../utils/portfolioMetrics';

const CONCENTRATION_COLORS: Record<PortfolioComposition['concentrationLevel'], string> = {
  balanced: '#52c07a',
  moderate: '#d4a84a',
  high: '#c87878',
};

interface PortfolioHealthPanelProps {
  metrics: PortfolioComposition | null;
  currency: string;
  isLoading?: boolean;
  compact?: boolean;
}

const PortfolioHealthPanel: React.FC<PortfolioHealthPanelProps> = ({
  metrics,
  currency,
  isLoading,
  compact = false,
}) => {
  const isEmpty = !isLoading && !metrics;

  return (
    <AnalyticsWidgetShell
      title="Portfolio Composition"
      subtitle="Balance sheet snapshot — where wealth sits and how concentrated it is"
      icon={Layers}
      color="#7aaad4"
      isLoading={isLoading}
      isEmpty={isEmpty}
      emptyTitle="No portfolio data"
      emptyMessage="Add assets to see net worth breakdown, holdings, and unrealized gains."
      compact={compact}
    >
      {metrics && (
        <div className={`flex flex-col ${compact ? 'gap-4' : 'gap-5'}`}>
          <div className={compact ? 'hidden sm:block' : undefined}>
            <p className="text-[10px] font-semibold uppercase tracking-widest mb-2" style={{ color: 'var(--text-dimmed)' }}>
              Net worth
            </p>
            <p className="text-3xl font-bold tracking-tight tabular" style={{ color: 'var(--text-primary)' }}>
              <FlowCurrency {...FLOW_STATIC} value={metrics.netWorth} currency={currency} />
            </p>
            <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs" style={{ color: 'var(--text-secondary)' }}>
              <span>
                Gross assets{' '}
                <span className="font-semibold tabular">
                  <FlowCompactCurrency {...FLOW_STATIC} value={metrics.grossAssets} currency={currency} />
                </span>
              </span>
              {metrics.totalLiabilities > 0 && (
                <span>
                  Debt{' '}
                  <span className="font-semibold tabular" style={{ color: '#c87878' }}>
                    <FlowCompactCurrency {...FLOW_STATIC} value={metrics.totalLiabilities} currency={currency} />
                  </span>
                  <span style={{ color: 'var(--text-dimmed)' }}>
                    {' '}({metrics.liabilityRatioPct.toFixed(0)}% of gross)
                  </span>
                </span>
              )}
            </div>
          </div>

          <div>
            <p className="text-[10px] font-semibold uppercase tracking-widest mb-2" style={{ color: 'var(--text-dimmed)' }}>
              Asset classes
            </p>
            <div className="h-2.5 rounded-full overflow-hidden flex" style={{ backgroundColor: 'var(--glass-border)' }}>
              {metrics.classGroups.map(group => (
                <div
                  key={group.type}
                  className="h-full transition-all duration-500"
                  style={{ width: `${group.pct}%`, backgroundColor: group.color }}
                  title={`${group.label} ${group.pct.toFixed(0)}%`}
                />
              ))}
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-1.5 mt-2">
              {metrics.classGroups.map(group => (
                <div key={group.type} className="flex items-center gap-1.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
                  <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: group.color }} />
                  <span>{group.label}</span>
                  <span className="font-semibold tabular">{group.pct.toFixed(0)}%</span>
                </div>
              ))}
            </div>
          </div>

          <div className={`grid grid-cols-1 ${compact ? '' : 'sm:grid-cols-2'} gap-4`}>
            <div
              className="analytics-stat-tile p-3.5"
            >
              <div className="flex items-center gap-2 mb-3">
                <Wallet className="w-3.5 h-3.5" style={{ color: 'var(--text-dimmed)' }} />
                <p className="text-[10px] font-semibold uppercase tracking-widest" style={{ color: 'var(--text-dimmed)' }}>
                  Top holdings
                </p>
              </div>
              <div className="space-y-2.5">
                {metrics.topHoldings.map(holding => (
                  <div key={holding.id} className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>
                        {holding.name}
                      </p>
                      <p className="text-[10px]" style={{ color: 'var(--text-dimmed)' }}>
                        {holding.label} · {holding.pctOfNetWorth.toFixed(0)}% of net worth
                      </p>
                    </div>
                    <div className="text-right shrink-0">
                      <p className="text-sm font-semibold tabular" style={{ color: 'var(--text-primary)' }}>
                        <FlowCompactCurrency {...FLOW_STATIC} value={holding.value} currency={currency} />
                      </p>
                      {holding.gain !== 0 && (
                        <p
                          className="text-[10px] tabular"
                          style={{ color: holding.gain >= 0 ? '#52c07a' : '#c87878' }}
                        >
                          <FlowSignedCurrency {...FLOW_STATIC} value={holding.gain} currency={currency} />
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className={`space-y-3 ${compact ? 'grid grid-cols-2 gap-3 space-y-0' : ''}`}>
              <div
                className="analytics-stat-tile p-3.5"
                style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}
              >
                <div className="flex items-center gap-2 mb-2">
                  {metrics.totalUnrealizedGain >= 0 ? (
                    <TrendingUp className="w-3.5 h-3.5" style={{ color: '#52c07a' }} />
                  ) : (
                    <TrendingDown className="w-3.5 h-3.5" style={{ color: '#c87878' }} />
                  )}
                  <p className="text-[10px] font-semibold uppercase tracking-widest" style={{ color: 'var(--text-dimmed)' }}>
                    Unrealized P&L
                  </p>
                </div>
                <p
                  className="text-xl font-bold tabular"
                  style={{ color: metrics.totalUnrealizedGain >= 0 ? '#52c07a' : '#c87878' }}
                >
                  <FlowSignedCurrency {...FLOW_STATIC} value={metrics.totalUnrealizedGain} currency={currency} />
                </p>
                {metrics.totalInvested > 0 && (
                  <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
                    <FlowPercent {...FLOW_STATIC} value={metrics.unrealizedGainPct} maximumFractionDigits={1} />
                    {' '}on{' '}
                    <FlowCompactCurrency {...FLOW_STATIC} value={metrics.totalInvested} currency={currency} />
                    {' '}cost basis (invested assets)
                  </p>
                )}
              </div>

              <div
                className="analytics-stat-tile p-3.5"
                style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}
              >
                <p className="text-[10px] font-semibold uppercase tracking-widest mb-2" style={{ color: 'var(--text-dimmed)' }}>
                  Liquidity
                </p>
                <p className="text-sm font-semibold tabular" style={{ color: 'var(--text-primary)' }}>
                  {metrics.liquidPct.toFixed(0)}% liquid
                </p>
                <p className="text-xs mt-1 leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                  <FlowCompactCurrency {...FLOW_STATIC} value={metrics.liquidValue} currency={currency} />
                  {' '}liquid · {metrics.investedPct.toFixed(0)}% in market assets
                </p>
              </div>

              <div
                className="analytics-stat-tile p-3.5"
                style={{
                  backgroundColor: `${CONCENTRATION_COLORS[metrics.concentrationLevel]}12`,
                  borderColor: `${CONCENTRATION_COLORS[metrics.concentrationLevel]}40`,
                }}
              >
                <p
                  className="text-[10px] font-semibold uppercase tracking-widest mb-1"
                  style={{ color: CONCENTRATION_COLORS[metrics.concentrationLevel] }}
                >
                  Concentration
                </p>
                <p className={`leading-relaxed ${compact ? 'text-[11px] line-clamp-3' : 'text-xs'}`} style={{ color: 'var(--text-secondary)' }}>
                  {metrics.concentrationMessage}
                </p>
              </div>
            </div>
          </div>
        </div>
      )}
    </AnalyticsWidgetShell>
  );
};

export default PortfolioHealthPanel;
