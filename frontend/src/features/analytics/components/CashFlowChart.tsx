import React, { useMemo } from 'react';
import {
  Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { GitBranch, CircleHelp } from 'lucide-react';
import { FlowCurrency, FlowSignedCurrency } from '@components/shared/FlowNumber';
import AnalyticsWidgetShell from './AnalyticsWidgetShell';
import {
  CHART_CURSOR_COLUMN,
  CHART_TOOLTIP_WRAPPER,
  ChartTooltipRow,
  ChartTooltipShell,
} from './chartPrimitives';
import { fmtCurrency, fmtMonthLabel, fmtValue } from '../utils/formatters';
import type { CashFlowResponse } from '../services/analyticsService';

interface CashFlowChartProps {
  data?: CashFlowResponse;
  isLoading?: boolean;
  compact?: boolean;
}

const GAIN = '#52c07a';
const LOSS = '#c87878';
const ACCENT = '#7aaad4';
const PURPLE = '#a87ec8';

function signedColor(value: number): string {
  return value >= 0 ? GAIN : LOSS;
}

interface StatTileProps {
  label: string;
  hint: string;
  value: number;
  currency: string;
  signed?: boolean;
  color?: string;
}

function StatTile({ label, hint, value, currency, signed = false, color }: StatTileProps) {
  const valueColor = color ?? (signed ? signedColor(value) : 'var(--text-primary)');
  return (
    <div
      className="analytics-stat-tile px-3 py-2 relative group/stat cursor-help"
      title={hint}
      tabIndex={0}
    >
      <div
        className="pointer-events-none absolute z-30 bottom-[calc(100%+8px)] left-0 right-0 mx-auto w-[min(240px,100%)] px-3 py-2 rounded-xl text-[11px] leading-relaxed shadow-2xl opacity-0 invisible group-hover/stat:opacity-100 group-hover/stat:visible group-focus-within/stat:opacity-100 group-focus-within/stat:visible transition-opacity duration-150"
        style={{
          backgroundColor: 'var(--bg-elevated)',
          border: '1px solid var(--glass-border)',
          color: 'var(--text-secondary)',
          backdropFilter: 'blur(12px)',
        }}
        role="tooltip"
      >
        {hint}
      </div>
      <div className="flex items-center gap-1 mb-0.5 min-w-0">
        <p
          className="text-[10px] uppercase tracking-wide truncate"
          style={{ color: 'var(--text-dimmed)' }}
        >
          {label}
        </p>
        <CircleHelp
          className="w-3 h-3 shrink-0 opacity-40 group-hover/stat:opacity-70 transition-opacity"
          style={{ color: 'var(--text-dimmed)' }}
          aria-hidden
        />
      </div>
      <p className="text-sm font-semibold" style={{ color: valueColor }}>
        {signed ? (
          <FlowSignedCurrency value={value} currency={currency} maximumFractionDigits={0} />
        ) : (
          <FlowCurrency value={value} currency={currency} maximumFractionDigits={0} />
        )}
      </p>
    </div>
  );
}

const CURRENT_METRIC_HINTS = {
  netWorth:
    'Total portfolio value right now — all assets minus liabilities. Matches the Net Worth figure on Wealth.',
  costBasis:
    'What you paid for current investment holdings (debt excluded). From asset metadata — e.g. buy price × quantity — not transaction totals.',
  investmentPnl:
    'Total gain or loss on investments — unrealised plus realised, debt excluded. Matches Investment P&L on Wealth.',
  debt:
    'Total liabilities such as loans and mortgages. Shown separately; not included in investment returns.',
} as const;

function periodMetricHints(monthsWindow: number) {
  return {
    buys:
      `Sum of buy transaction amounts over the last ${monthsWindow} months. Differs from cost basis if you entered holdings without logging every purchase.`,
    sellProceeds:
      'Cash received from sell transactions in the period (quantity × price). This is proceeds, not profit.',
    realisedPnl:
      'Profit or loss locked in from sells during the period — proceeds minus the cost basis of shares sold.',
    marketChange:
      'Net-worth change from saved snapshots minus net capital flows (buys − sell proceeds). Captures price moves, valuation updates, and liabilities.',
  } as const;
}

const CashFlowChart: React.FC<CashFlowChartProps> = ({ data, isLoading, compact = false }) => {
  const chartRows = useMemo(
    () => data?.months.map(row => ({ ...row, label: fmtMonthLabel(row.month) })) ?? [],
    [data],
  );

  const isEmpty = !isLoading && chartRows.length === 0;
  const monthsWindow = data?.months_window ?? 12;
  const periodHints = periodMetricHints(monthsWindow);

  return (
    <AnalyticsWidgetShell
      title="Portfolio Activity Timeline"
      subtitle={`Current portfolio matches Wealth · monthly bars are capital flows over the last ${monthsWindow} months`}
      icon={GitBranch}
      color="#7aaad4"
      isLoading={isLoading}
      isEmpty={isEmpty}
      emptyTitle="No activity yet"
      emptyMessage="Record transactions and save snapshots to see portfolio activity."
      className="mb-3 lg:mb-5"
      compact={compact}
    >
      <>
        {data && (
          <>
            <div className="mb-3 sm:mb-4">
              <p className="text-[10px] font-semibold uppercase tracking-widest mb-2" style={{ color: 'var(--text-dimmed)' }}>
                Current portfolio
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2 sm:gap-3">
                <StatTile
                  label="Net worth"
                  hint={CURRENT_METRIC_HINTS.netWorth}
                  value={data.current_net_worth}
                  currency={data.currency}
                />
                <StatTile
                  label="Cost basis"
                  hint={CURRENT_METRIC_HINTS.costBasis}
                  value={data.current_investment_cost_basis}
                  currency={data.currency}
                />
                <StatTile
                  label="Investment P&L"
                  hint={CURRENT_METRIC_HINTS.investmentPnl}
                  value={data.current_investment_gain}
                  currency={data.currency}
                  signed
                />
                {data.current_total_liabilities > 0 ? (
                  <StatTile
                    label="Debt"
                    hint={CURRENT_METRIC_HINTS.debt}
                    value={data.current_total_liabilities}
                    currency={data.currency}
                    color="var(--text-secondary)"
                  />
                ) : null}
              </div>
            </div>

            <div className={`mb-3 sm:mb-4 ${compact ? 'hidden sm:block' : ''}`}>
              <p className="text-[10px] font-semibold uppercase tracking-widest mb-2" style={{ color: 'var(--text-dimmed)' }}>
                Last {monthsWindow} months (transactions)
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-3">
                <StatTile
                  label="Buys"
                  hint={periodHints.buys}
                  value={data.total_invested}
                  currency={data.currency}
                  color={GAIN}
                />
                <StatTile
                  label="Sell proceeds"
                  hint={periodHints.sellProceeds}
                  value={data.total_realised}
                  currency={data.currency}
                  color={PURPLE}
                />
                <StatTile
                  label="Realised P&L"
                  hint={periodHints.realisedPnl}
                  value={data.total_realised_pnl}
                  currency={data.currency}
                  signed
                />
                <StatTile
                  label="Market change"
                  hint={periodHints.marketChange}
                  value={data.total_market_change}
                  currency={data.currency}
                  signed
                />
              </div>
            </div>
          </>
        )}

        <ResponsiveContainer width="100%" height={compact ? 240 : 300}>
          <ComposedChart data={chartRows} margin={{ top: compact ? 0 : 8, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
            <XAxis
              dataKey="label"
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              yAxisId="left"
              tickFormatter={v => fmtValue(v, data?.currency ?? 'USD')}
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              width={56}
            />
            <YAxis
              yAxisId="right"
              orientation="right"
              tickFormatter={v => fmtValue(v, data?.currency ?? 'USD')}
              tick={{ fill: ACCENT, fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              width={56}
            />
            <Tooltip
              animationDuration={120}
              wrapperStyle={CHART_TOOLTIP_WRAPPER}
              cursor={CHART_CURSOR_COLUMN}
              content={({ active, payload, label }) => {
                if (!active || !payload?.length) return null;
                const row = payload[0]?.payload as Record<string, number | string | null>;
                const currency = data?.currency ?? 'USD';
                const fmt = (v: unknown) => fmtCurrency(Number(v ?? 0), currency);

                return (
                  <ChartTooltipShell title={label}>
                    <div className="space-y-1">
                      <ChartTooltipRow label="Buys" value={fmt(row.invested)} dotColor={GAIN} />
                      <ChartTooltipRow label="Sell proceeds" value={fmt(row.realised)} dotColor={PURPLE} />
                      <ChartTooltipRow
                        label="Realised P&L"
                        value={fmt(row.realised_pnl)}
                        color={signedColor(Number(row.realised_pnl ?? 0))}
                        dotColor={ACCENT}
                      />
                      {row.net_worth != null && (
                        <ChartTooltipRow label="Net worth (snap)" value={fmt(row.net_worth)} dotColor={ACCENT} />
                      )}
                      {row.net_worth_change != null && (
                        <ChartTooltipRow
                          label="NW change"
                          value={fmt(row.net_worth_change)}
                          color={signedColor(Number(row.net_worth_change ?? 0))}
                        />
                      )}
                      {row.market_change != null && (
                        <ChartTooltipRow
                          label="Market change"
                          value={fmt(row.market_change)}
                          color={signedColor(Number(row.market_change ?? 0))}
                          dotColor="#d4a84a"
                        />
                      )}
                    </div>
                  </ChartTooltipShell>
                );
              }}
            />
            <Legend
              verticalAlign="top"
              height={compact ? 28 : 36}
              wrapperStyle={{ fontSize: compact ? 10 : 11, color: 'var(--text-dimmed)' }}
            />
            <Bar yAxisId="left" dataKey="invested" name="Buys" fill={GAIN} radius={[3, 3, 0, 0]} activeBar={{ stroke: 'rgba(255,255,255,0.22)', strokeWidth: 1 }} />
            <Bar yAxisId="left" dataKey="realised" name="Sell proceeds" fill={PURPLE} radius={[3, 3, 0, 0]} activeBar={{ stroke: 'rgba(255,255,255,0.22)', strokeWidth: 1 }} />
            <Bar yAxisId="left" dataKey="realised_pnl" name="Realised P&L" fill={ACCENT} radius={[3, 3, 0, 0]} activeBar={{ stroke: 'rgba(255,255,255,0.22)', strokeWidth: 1 }} />
            <Bar yAxisId="left" dataKey="market_change" name="Market change" fill="#d4a84a" radius={[3, 3, 0, 0]} activeBar={{ stroke: 'rgba(255,255,255,0.22)', strokeWidth: 1 }} />
            <Line
              yAxisId="right"
              type="monotone"
              dataKey="net_worth"
              name="Net worth (snap)"
              stroke={ACCENT}
              strokeWidth={2}
              dot={{ r: 3, fill: ACCENT }}
              activeDot={{ r: 5, fill: ACCENT, stroke: 'var(--bg-surface)', strokeWidth: 2 }}
              connectNulls
            />
          </ComposedChart>
        </ResponsiveContainer>
      </>
    </AnalyticsWidgetShell>
  );
};

export default CashFlowChart;
