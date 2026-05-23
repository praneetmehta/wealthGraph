import React, { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { TrendingDown, TrendingUp } from 'lucide-react';
import {
  FlowCompactCurrency, FlowNumberGroup, FlowPercent, FlowSignedCurrency,
} from '@components/shared/FlowNumber';
import { PERIODS, type Period } from '../constants';
import { fmtValue, createAxisDateFormatter } from '../utils/formatters';
import {
  CHART_CURSOR_CROSSHAIR,
  CHART_TOOLTIP_WRAPPER,
  ChartTooltipShell,
} from './chartPrimitives';
import type { Snapshot } from '@features/snapshots/services/snapshotService';

interface NetWorthChartProps {
  history: Snapshot[];
  currentNetWorth: number;
  latestSnapshot: Snapshot | null;
  currency: string;
  isLoading: boolean;
}

function filterByPeriod(snapshots: Snapshot[], period: Period): Snapshot[] {
  const p = PERIODS.find(item => item.key === period);
  if (!p?.days) return snapshots;
  const cutoff = Date.now() - p.days * 86_400_000;
  return snapshots.filter(s => new Date(s.timestamp).getTime() >= cutoff);
}

const ChartTooltip = ({
  active,
  payload,
  currency,
}: {
  active?: boolean;
  payload?: { value: number; payload: { timestamp: string } }[];
  currency: string;
}) => {
  if (!active || !payload?.length) return null;
  const point = payload[0];
  return (
    <ChartTooltipShell
      title={new Date(point.payload.timestamp).toLocaleDateString('en-US', {
        month: 'short', day: 'numeric', year: 'numeric',
      })}
    >
      <p className="font-bold tabular text-sm">{fmtValue(point.value, currency)}</p>
    </ChartTooltipShell>
  );
};

const NetWorthChart: React.FC<NetWorthChartProps> = ({
  history,
  currentNetWorth,
  latestSnapshot,
  currency,
  isLoading,
}) => {
  const [period, setPeriod] = useState<Period>('all');

  const chartData = useMemo(() => {
    const ordered = [...history].reverse();
    const filtered = filterByPeriod(ordered, period);
    const points = filtered.map(s => ({ timestamp: s.timestamp, total_value: s.total_value }));
    points.push({ timestamp: new Date().toISOString(), total_value: currentNetWorth });
    return points;
  }, [history, period, currentNetWorth]);

  const axisDateFormatter = useMemo(
    () => createAxisDateFormatter(chartData.map(d => d.timestamp)),
    [chartData],
  );

  const firstValue = chartData[0]?.total_value ?? 0;
  const lastValue = chartData[chartData.length - 1]?.total_value ?? 0;
  const highValue = chartData.reduce((m, d) => Math.max(m, d.total_value), 0);
  const lowValue = chartData.reduce((m, d) => Math.min(m, d.total_value), Infinity) || 0;
  const delta = lastValue - firstValue;
  const deltaPct = firstValue > 0 ? (delta / firstValue) * 100 : 0;
  const isUp = delta >= 0;
  const hasData = chartData.length >= 2;

  return (
    <div className="finance-card p-4 sm:p-6 mb-3 sm:mb-5">
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 sm:gap-4 mb-4 sm:mb-5">
        <div className="min-w-0">
          <p className="text-[11px] font-medium uppercase tracking-widest mb-1" style={{ color: 'var(--text-dimmed)' }}>
            Net Worth Over Time
          </p>
          {hasData ? (
            <div className="flex flex-wrap items-end gap-2 sm:gap-3">
              <FlowNumberGroup>
                <span className="text-2xl sm:text-3xl font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
                  <FlowCompactCurrency value={lastValue} currency={currency} />
                </span>
              </FlowNumberGroup>
              <span
                className="flex items-center gap-1 text-xs sm:text-sm font-semibold px-2 sm:px-2.5 py-1 rounded-full mb-0.5"
                style={{
                  backgroundColor: isUp ? 'var(--chip-pos-bg)' : 'var(--chip-neg-bg)',
                  color: isUp ? 'var(--chip-pos-text)' : 'var(--chip-neg-text)',
                  border: `1px solid ${isUp ? 'var(--chip-pos-border)' : 'var(--chip-neg-border)'}`,
                }}
              >
                {isUp ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                <FlowPercent value={deltaPct} maximumFractionDigits={2} />
              </span>
            </div>
          ) : (
            <p className="text-sm" style={{ color: 'var(--text-dimmed)' }}>No snapshots yet</p>
          )}
        </div>

        <div
          className="grid grid-cols-6 gap-0.5 p-1 rounded-full w-full sm:inline-flex sm:w-auto sm:gap-1 shrink-0"
          style={{ backgroundColor: 'var(--segment-ctrl-bg)' }}
        >
          {PERIODS.map(p => (
            <button
              key={p.key}
              onClick={() => setPeriod(p.key)}
              data-active={period === p.key}
              className="analytics-period-btn relative px-1.5 sm:px-3 py-1.5 rounded-full text-[10px] font-semibold tracking-wide whitespace-nowrap text-center"
              style={{ color: period === p.key ? 'var(--text-primary)' : 'var(--nav-inactive-icon)' }}
            >
              {period === p.key && (
                <motion.div
                  layoutId="analytics-period-active"
                  className="absolute inset-0 rounded-full"
                  style={{ backgroundColor: 'var(--bg-surface)', boxShadow: '0 1px 4px rgba(0,0,0,0.35)' }}
                  transition={{ type: 'spring', bounce: 0.2, duration: 0.4 }}
                />
              )}
              <span className="relative z-10">{p.label}</span>
            </button>
          ))}
        </div>
      </div>

      {hasData && (
        <div
          className="grid grid-cols-3 sm:flex sm:flex-wrap sm:items-center gap-x-4 gap-y-2 mb-4 sm:mb-5 pb-3 sm:pb-4"
          style={{ borderBottom: '1px solid var(--glass-border)' }}
        >
          {[
            {
              label: 'Change',
              node: (
                <FlowSignedCurrency
                  value={delta}
                  currency={currency}
                  maximumFractionDigits={0}
                  style={{ color: isUp ? 'var(--color-gain)' : 'var(--color-loss)' }}
                />
              ),
            },
            {
              label: 'High',
              node: <FlowCompactCurrency value={highValue} currency={currency} style={{ color: 'var(--text-primary)' }} />,
            },
            {
              label: 'Low',
              node: <FlowCompactCurrency value={lowValue} currency={currency} style={{ color: 'var(--text-primary)' }} />,
            },
            { label: 'Points', node: <span style={{ color: 'var(--text-primary)' }}>{chartData.length}</span>, desktopOnly: true },
          ].map(stat => (
            <div key={stat.label} className={stat.desktopOnly ? 'hidden sm:block' : undefined}>
              <p className="text-[10px] uppercase tracking-wide mb-0.5" style={{ color: 'var(--text-dimmed)' }}>{stat.label}</p>
              <p className="text-sm font-semibold">{stat.node}</p>
            </div>
          ))}
          {latestSnapshot && (
            <div className="hidden sm:block sm:ml-auto">
              <p className="text-[10px] uppercase tracking-wide mb-0.5" style={{ color: 'var(--text-dimmed)' }}>Last Saved</p>
              <p className="text-sm tabular" style={{ color: 'var(--text-secondary)' }}>
                {new Date(latestSnapshot.timestamp).toLocaleString('en-US', {
                  month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
                })}
              </p>
            </div>
          )}
        </div>
      )}

      {hasData ? (
        <div className="h-[220px] sm:h-[280px]">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="nwGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#52c07a" stopOpacity={0.2} />
                <stop offset="95%" stopColor="#52c07a" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
            <XAxis
              dataKey="timestamp"
              tickFormatter={axisDateFormatter}
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              interval={chartData.length > 12 ? Math.ceil(chartData.length / 12) - 1 : 0}
            />
            <YAxis
              tickFormatter={v => fmtValue(v, currency)}
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              width={56}
              domain={['auto', 'auto']}
            />
            <Tooltip
              content={<ChartTooltip currency={currency} />}
              cursor={CHART_CURSOR_CROSSHAIR}
              animationDuration={120}
              wrapperStyle={CHART_TOOLTIP_WRAPPER}
            />
            <Area
              type="monotone"
              dataKey="total_value"
              stroke="#52c07a"
              strokeWidth={2}
              fill="url(#nwGradient)"
              dot={false}
              activeDot={{ r: 5, fill: '#52c07a', stroke: 'var(--bg-surface)', strokeWidth: 2 }}
            />
          </AreaChart>
        </ResponsiveContainer>
        </div>
      ) : !isLoading ? (
        <div className="flex flex-col items-center justify-center py-20 gap-4">
          <p className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>No snapshot history yet</p>
          <p className="text-xs" style={{ color: 'var(--text-dimmed)' }}>Save a snapshot to start tracking trends</p>
        </div>
      ) : (
        <div className="h-[280px] shimmer rounded-xl" />
      )}
    </div>
  );
};

export default NetWorthChart;
