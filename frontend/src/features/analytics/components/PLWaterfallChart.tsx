import React, { useMemo } from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import { FLOW_STATIC, FlowSignedCurrency } from '@components/shared/FlowNumber';
import AnalyticsWidgetShell from './AnalyticsWidgetShell';
import {
  CHART_ACTIVE_BAR,
  CHART_CURSOR_BAR_ROW,
  CHART_TOOLTIP_WRAPPER,
  ChartTooltipRow,
  ChartTooltipShell,
} from './chartPrimitives';
import { fmtCurrency, fmtValue } from '../utils/formatters';
import type { PnLResponse } from '../services/analyticsService';

interface PLWaterfallChartProps {
  data?: PnLResponse;
  isLoading?: boolean;
  compact?: boolean;
}

const GAIN = '#52c07a';
const LOSS = '#c87878';
const GAIN_MUTED = '#3d9960';
const LOSS_MUTED = '#a85f5f';

function gainColor(value: number, muted = false): string {
  if (value >= 0) return muted ? GAIN_MUTED : GAIN;
  return muted ? LOSS_MUTED : LOSS;
}

const PLWaterfallChart: React.FC<PLWaterfallChartProps> = ({ data, isLoading, compact = false }) => {
  const chartRows = useMemo(() => {
    if (!data?.assets.length) return [];
    return [...data.assets]
      .sort((a, b) => Math.abs(b.total_gain) - Math.abs(a.total_gain))
      .slice(0, 8)
      .map(asset => ({
        name: asset.friendly_name.length > 14 ? `${asset.friendly_name.slice(0, 14)}…` : asset.friendly_name,
        unrealised: asset.unrealised_gain,
        realised: asset.realised_gain,
        total: asset.total_gain,
      }));
  }, [data]);

  const isEmpty = !isLoading && chartRows.length === 0;

  return (
    <AnalyticsWidgetShell
      title="P&L Waterfall"
      subtitle="Realised and unrealised gains by asset"
      icon={BarChart3}
      color="#52c07a"
      isLoading={isLoading}
      isEmpty={isEmpty}
      emptyTitle="No positions yet"
      emptyMessage="Add assets with cost basis to see gain breakdowns."
      compact={compact}
    >
      <>
        {data && (
          <div className="grid grid-cols-3 gap-3 mb-4">
            {[
              { label: 'Unrealised', value: data.total_unrealised_gain },
              { label: 'Realised', value: data.total_realised_gain },
              { label: 'Total', value: data.total_gain },
            ].map(item => (
              <div key={item.label} className="analytics-stat-tile px-3 py-2">
                <p className="text-[10px] uppercase tracking-wide mb-0.5" style={{ color: 'var(--text-dimmed)' }}>{item.label}</p>
                <p
                  className="text-sm font-semibold"
                  style={{ color: item.value >= 0 ? 'var(--color-gain)' : 'var(--color-loss)' }}
                >
                  <FlowSignedCurrency {...FLOW_STATIC} value={item.value} currency={data.currency} maximumFractionDigits={0} />
                </p>
              </div>
            ))}
          </div>
        )}

        <div className="flex items-center gap-4 mb-3 text-[10px]" style={{ color: 'var(--text-dimmed)' }}>
          <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-sm" style={{ backgroundColor: GAIN }} /> Gain</span>
          <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-sm" style={{ backgroundColor: LOSS }} /> Loss</span>
        </div>

        <ResponsiveContainer width="100%" height={compact ? 200 : 240}>
          <BarChart data={chartRows} layout="vertical" margin={{ top: 0, right: 8, left: 4, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" horizontal={false} />
            <XAxis
              type="number"
              tickFormatter={v => fmtValue(v, data?.currency ?? 'USD')}
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              type="category"
              dataKey="name"
              width={88}
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              animationDuration={120}
              wrapperStyle={CHART_TOOLTIP_WRAPPER}
              cursor={CHART_CURSOR_BAR_ROW}
              content={({ active, payload, label }) => {
                if (!active || !payload?.length) return null;
                const row = payload[0]?.payload as (typeof chartRows)[number];
                const currency = data?.currency ?? 'USD';
                return (
                  <ChartTooltipShell title={label}>
                    <div className="space-y-1">
                      <ChartTooltipRow
                        label="Unrealised"
                        value={fmtCurrency(row.unrealised, currency)}
                        color={gainColor(row.unrealised, true)}
                        dotColor={gainColor(row.unrealised, true)}
                      />
                      <ChartTooltipRow
                        label="Realised"
                        value={fmtCurrency(row.realised, currency)}
                        color={gainColor(row.realised)}
                        dotColor={gainColor(row.realised)}
                      />
                      <div
                        className="pt-1.5 mt-1.5"
                        style={{ borderTop: '1px solid var(--glass-border)' }}
                      >
                        <ChartTooltipRow
                          label="Total"
                          value={fmtCurrency(row.total, currency)}
                          color={gainColor(row.total)}
                        />
                      </div>
                    </div>
                  </ChartTooltipShell>
                );
              }}
            />
            <Bar dataKey="unrealised" radius={[0, 2, 2, 0]} activeBar={CHART_ACTIVE_BAR}>
              {chartRows.map((row, index) => (
                <Cell key={`u-${index}`} fill={gainColor(row.unrealised, true)} />
              ))}
            </Bar>
            <Bar dataKey="realised" radius={[0, 2, 2, 0]} activeBar={CHART_ACTIVE_BAR}>
              {chartRows.map((row, index) => (
                <Cell key={`r-${index}`} fill={gainColor(row.realised)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </>
    </AnalyticsWidgetShell>
  );
};

export default PLWaterfallChart;
