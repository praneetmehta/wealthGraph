import React, { useMemo } from 'react';
import {
  Area, AreaChart, CartesianGrid, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { PieChart } from 'lucide-react';
import { FlowCurrency, FlowNumber } from '@components/shared/FlowNumber';
import AnalyticsWidgetShell from './AnalyticsWidgetShell';
import {
  CHART_CURSOR_CROSSHAIR,
  CHART_TOOLTIP_WRAPPER,
  ChartTooltipShell,
} from './chartPrimitives';
import { MODULE_COLORS, MODULE_LABELS } from '../constants';
import { fmtCurrency, createAxisDateFormatter } from '../utils/formatters';
import type { AllocationHistoryResponse } from '../services/analyticsService';

interface AllocationStackChartProps {
  data?: AllocationHistoryResponse;
  isLoading?: boolean;
  compact?: boolean;
}

const LIABILITY_COLOR = '#c87878';

const AllocationStackChart: React.FC<AllocationStackChartProps> = ({ data, isLoading, compact = false }) => {
  const { chartData, categories, latestPoint } = useMemo(() => {
    if (!data?.data.length) {
      return { chartData: [], categories: [] as string[], latestPoint: null };
    }

    const categorySet = new Set<string>();
    data.data.forEach(point => {
      Object.keys(point.categories).forEach(key => categorySet.add(key));
    });
    const cats = Array.from(categorySet).filter(cat => cat !== 'liability');

    const rows = data.data.map(point => {
      const row: Record<string, string | number> = {
        timestamp: point.timestamp,
        total_value: point.total_value,
        gross_assets: point.gross_assets,
        liability_ratio_pct: point.liability_ratio_pct,
      };
      cats.forEach(cat => {
        row[cat] = point.categories[cat] ?? 0;
      });
      return row;
    });

    return {
      chartData: rows,
      categories: cats,
      latestPoint: data.data[data.data.length - 1],
    };
  }, [data]);

  const axisDateFormatter = useMemo(
    () => createAxisDateFormatter(chartData.map(d => String(d.timestamp))),
    [chartData],
  );

  const isEmpty = !isLoading && chartData.length === 0;

  return (
    <AnalyticsWidgetShell
      title="Allocation Over Time"
      subtitle="Asset mix as % of gross assets — debt shown separately"
      icon={PieChart}
      color="#67e8f9"
      isLoading={isLoading}
      isEmpty={isEmpty}
      emptyTitle="No allocation history"
      emptyMessage="Save at least one snapshot to track category drift."
      className="mb-3 lg:mb-5"
      compact={compact}
    >
      <>
        <div className={`flex flex-wrap gap-2 sm:gap-3 mb-3 ${compact ? 'max-h-12 overflow-hidden' : ''}`}>
          {categories.map(cat => (
            <div key={cat} className="flex items-center gap-1.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: MODULE_COLORS[cat] ?? '#6b7280' }} />
              {MODULE_LABELS[cat] ?? cat}
            </div>
          ))}
          <div className="flex items-center gap-1.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: LIABILITY_COLOR }} />
            Debt / Gross Assets
          </div>
        </div>

        {latestPoint && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-3 mb-3 sm:mb-4">
            {[
              { label: 'Net Worth', value: latestPoint.total_value, kind: 'currency' as const },
              { label: 'Gross Assets', value: latestPoint.gross_assets, kind: 'currency' as const },
              { label: 'Liabilities', value: latestPoint.total_liabilities, kind: 'currency' as const },
              { label: 'Debt Ratio', value: latestPoint.liability_ratio_pct, kind: 'percent' as const },
            ].map(item => (
              <div key={item.label} className="analytics-stat-tile px-3 py-2">
                <p className="text-[10px] uppercase tracking-wide mb-0.5" style={{ color: 'var(--text-dimmed)' }}>{item.label}</p>
                <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                  {item.kind === 'currency' ? (
                    <FlowCurrency value={item.value} currency={data?.currency ?? 'USD'} maximumFractionDigits={0} />
                  ) : (
                    <FlowNumber value={item.value} format={{ maximumFractionDigits: 1 }} suffix="%" />
                  )}
                </p>
              </div>
            ))}
          </div>
        )}

        <ResponsiveContainer width="100%" height={compact ? 220 : 280}>
          <AreaChart data={chartData} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
            <XAxis
              dataKey="timestamp"
              tickFormatter={axisDateFormatter}
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              yAxisId="left"
              tickFormatter={v => `${v}%`}
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              width={40}
              domain={[0, 100]}
            />
            <YAxis
              yAxisId="right"
              orientation="right"
              tickFormatter={v => `${v}%`}
              tick={{ fill: LIABILITY_COLOR, fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              width={40}
            />
            <Tooltip
              animationDuration={120}
              wrapperStyle={CHART_TOOLTIP_WRAPPER}
              cursor={CHART_CURSOR_CROSSHAIR}
              content={({ active, payload, label }) => {
                if (!active || !payload?.length) return null;
                const row = payload[0]?.payload as Record<string, number | string>;
                return (
                  <ChartTooltipShell
                    title={new Date(String(label)).toLocaleDateString('en-US', {
                      month: 'short', day: 'numeric', year: 'numeric',
                    })}
                  >
                    <p className="mb-2 tabular text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                      Net worth {fmtCurrency(Number(row.total_value ?? 0), data?.currency ?? 'USD')}
                    </p>
                    <div className="space-y-0.5">
                      {categories.map(cat => (
                        <p key={cat} className="tabular flex justify-between gap-3" style={{ color: MODULE_COLORS[cat] }}>
                          <span>{MODULE_LABELS[cat] ?? cat}</span>
                          <span className="font-semibold">{Number(row[cat] ?? 0).toFixed(1)}%</span>
                        </p>
                      ))}
                      <p className="tabular flex justify-between gap-3 pt-1 mt-1" style={{ color: LIABILITY_COLOR, borderTop: '1px solid var(--glass-border)' }}>
                        <span>Debt ratio</span>
                        <span className="font-semibold">{Number(row.liability_ratio_pct ?? 0).toFixed(1)}%</span>
                      </p>
                    </div>
                  </ChartTooltipShell>
                );
              }}
            />
            {categories.map((cat, index) => (
              <Area
                key={cat}
                yAxisId="left"
                type="monotone"
                dataKey={cat}
                stackId="allocation"
                stroke={MODULE_COLORS[cat] ?? '#6b7280'}
                fill={MODULE_COLORS[cat] ?? '#6b7280'}
                fillOpacity={0.65}
                strokeWidth={index === categories.length - 1 ? 1.5 : 0}
              />
            ))}
            <Line
              yAxisId="right"
              type="monotone"
              dataKey="liability_ratio_pct"
              stroke={LIABILITY_COLOR}
              strokeWidth={2}
              dot={{ r: 2, fill: LIABILITY_COLOR }}
              activeDot={{ r: 4, fill: LIABILITY_COLOR, stroke: 'var(--bg-surface)', strokeWidth: 2 }}
              name="Debt ratio"
            />
          </AreaChart>
        </ResponsiveContainer>
      </>
    </AnalyticsWidgetShell>
  );
};

export default AllocationStackChart;
