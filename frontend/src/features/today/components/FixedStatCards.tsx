import React from 'react';
import { TrendingDown, TrendingUp, Wallet, PiggyBank, LineChart } from 'lucide-react';
import { FlowCurrency, FlowPercent, FlowSignedCurrency } from '@components/shared/FlowNumber';
import type { TodayStatsContext } from '../utils/buildTodayStatsContext';

interface FixedStatCardsProps {
  stats: TodayStatsContext | null;
  isLoading?: boolean;
}

interface StatTileProps {
  label: string;
  icon: React.ElementType;
  accent: string;
  children: React.ReactNode;
  sub?: React.ReactNode;
}

const StatTile: React.FC<StatTileProps> = ({ label, icon: Icon, accent, children, sub }) => (
  <div className="finance-card p-4 flex flex-col gap-2 min-h-[108px]">
    <div className="flex items-center justify-between gap-2">
      <p
        className="text-[10px] font-semibold uppercase tracking-widest"
        style={{ color: 'var(--nav-inactive-icon)' }}
      >
        {label}
      </p>
      <div
        className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
        style={{ backgroundColor: `color-mix(in srgb, ${accent} 18%, transparent)` }}
      >
        <Icon className="w-4 h-4" style={{ color: accent }} />
      </div>
    </div>
    <div className="text-xl lg:text-2xl font-bold text-white tracking-tight tabular">{children}</div>
    {sub ? <div className="text-[11px]" style={{ color: 'var(--text-dimmed)' }}>{sub}</div> : null}
  </div>
);

const StatSkeleton: React.FC = () => (
  <div className="finance-card p-4 min-h-[108px] animate-pulse">
    <div className="h-3 w-20 rounded bg-neutral-800 mb-4" />
    <div className="h-7 w-28 rounded bg-neutral-800" />
  </div>
);

const FixedStatCards: React.FC<FixedStatCardsProps> = ({ stats, isLoading }) => {
  if (isLoading || !stats) {
    return (
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 lg:gap-4">
        {Array.from({ length: 4 }).map((_, index) => (
          <StatSkeleton key={index} />
        ))}
      </div>
    );
  }

  const isPositive = stats.investmentGain >= 0;

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 lg:gap-4">
      <StatTile
        label="Net worth"
        icon={Wallet}
        accent="#7aaad4"
        sub={stats.totalLiabilities > 0
          ? <>Debt: <FlowCurrency value={stats.totalLiabilities} currency={stats.currency} maximumFractionDigits={0} /></>
          : undefined}
      >
        <FlowCurrency value={stats.netWorth} currency={stats.currency} maximumFractionDigits={0} />
      </StatTile>

      <StatTile label="Cost basis" icon={PiggyBank} accent="#d4a84a" sub="Assets at cost · debt excluded">
        <FlowCurrency value={stats.investmentCostBasis} currency={stats.currency} maximumFractionDigits={0} />
      </StatTile>

      <StatTile
        label="Investment P&L"
        icon={isPositive ? TrendingUp : TrendingDown}
        accent={isPositive ? '#52c07a' : '#c87878'}
        sub="Unrealised + realised on assets"
      >
        <FlowSignedCurrency value={stats.investmentGain} currency={stats.currency} maximumFractionDigits={0} />
      </StatTile>

      <StatTile label="ROI" icon={LineChart} accent={isPositive ? '#52c07a' : '#c87878'} sub="Return on investment">
        <span className={stats.investmentReturnPct >= 0 ? 'text-[var(--chip-pos-text)]' : 'text-[var(--chip-neg-text)]'}>
          <FlowPercent value={stats.investmentReturnPct} maximumFractionDigits={1} />
        </span>
      </StatTile>
    </div>
  );
};

export default FixedStatCards;
