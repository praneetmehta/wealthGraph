import React, { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import { FlowCompactCurrency, FLOW_STATIC } from '@components/shared/FlowNumber';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import { computePortfolioComposition } from '@features/analytics/utils/portfolioMetrics';

interface PortfolioHealthTeaserProps {
  assetsWithValues: Array<{
    id?: number;
    friendly_name?: string;
    module_type: string;
    live?: { current_value?: number; gain?: number; gain_pct?: number; invested_amount?: number };
  }>;
  /** Shorter labels and full-width layout for narrow screens. */
  compact?: boolean;
  className?: string;
}

/** Compact Wealth-page link into full composition on Analytics. */
const PortfolioHealthTeaser: React.FC<PortfolioHealthTeaserProps> = ({
  assetsWithValues,
  compact = false,
  className = '',
}) => {
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const metrics = useMemo(
    () => (assetsWithValues.length > 0 ? computePortfolioComposition(assetsWithValues) : null),
    [assetsWithValues],
  );

  if (!metrics) return null;

  const top = metrics.topHoldings[0];
  const topLabel = top
    ? compact
      ? `${top.name} ${top.pctOfNetWorth.toFixed(0)}%`
      : `Top: ${top.name} (${top.pctOfNetWorth.toFixed(0)}%)`
    : 'View composition';

  return (
    <Link
      to="/analytics"
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium transition-opacity hover:opacity-80 min-w-0 ${
        compact ? 'max-w-full' : 'mt-3'
      } ${className}`}
      style={{
        backgroundColor: 'var(--bg-input)',
        color: 'var(--text-secondary)',
        border: '1px solid var(--glass-border)',
      }}
    >
      <span className="inline-flex items-center gap-1.5 min-w-0 truncate">
        <span className="shrink-0 whitespace-nowrap tabular">
          <FlowCompactCurrency {...FLOW_STATIC} value={metrics.netWorth} currency={displayCurrency} />
        </span>
        <span className="shrink-0" style={{ color: 'var(--text-dimmed)' }}>·</span>
        <span className="truncate whitespace-nowrap">{topLabel}</span>
      </span>
      <ChevronRight className="w-3 h-3 shrink-0" style={{ color: 'var(--text-dimmed)' }} />
    </Link>
  );
};

export default PortfolioHealthTeaser;
