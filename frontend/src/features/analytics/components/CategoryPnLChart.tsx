import React, { useMemo } from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { Layers } from 'lucide-react';
import {
  FLOW_STATIC,
  FlowCurrency,
  FlowPercent,
  FlowSignedCurrency,
} from '@components/shared/FlowNumber';
import type { ModuleMeta } from '@/constants/assetTaxonomy';
import AnalyticsWidgetShell from './AnalyticsWidgetShell';
import {
  CHART_ACTIVE_BAR,
  CHART_CURSOR_BAR_ROW,
  CHART_TOOLTIP_WRAPPER,
  ChartTooltipRow,
  ChartTooltipShell,
} from './chartPrimitives';
import { fmtCurrency, fmtValue } from '../utils/formatters';
import { computeModuleCategoryPnL, sumCategoryPnL } from '../utils/categoryPnL';
import type { PnLResponse } from '../services/analyticsService';

interface CategoryPnLChartProps {
  data?: PnLResponse;
  moduleMeta?: Record<string, ModuleMeta>;
  moduleOrder?: string[];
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

const CategoryPnLChart: React.FC<CategoryPnLChartProps> = ({
  data,
  moduleMeta,
  moduleOrder,
  isLoading,
  compact = false,
}) => {
  const rows = useMemo(
    () => (data?.assets ? computeModuleCategoryPnL(data.assets, moduleMeta, moduleOrder) : []),
    [data?.assets, moduleMeta, moduleOrder],
  );

  const totals = useMemo(() => sumCategoryPnL(rows), [rows]);
  const totalReturnPct = totals.costBasis > 0 ? (totals.totalGain / totals.costBasis) * 100 : 0;

  const chartRows = useMemo(
    () => rows.map((row) => ({
      name: row.label,
      color: row.color,
      unrealised: row.unrealisedGain,
      realised: row.realisedGain,
      total: row.totalGain,
      returnPct: row.returnPct,
      costBasis: row.costBasis,
    })),
    [rows],
  );

  const isEmpty = !isLoading && chartRows.length === 0;

  return (
    <AnalyticsWidgetShell
      title="P&L by module"
      subtitle="Profit and loss by asset module — Stocks, Crypto, ETFs, etc. (debt excluded)"
      icon={Layers}
      color="#e8a838"
      isLoading={isLoading}
      isEmpty={isEmpty}
      emptyTitle="No module breakdown"
      emptyMessage="Add holdings across asset modules to see module-level returns."
      compact={compact}
    >
      <>
        {data && rows.length > 0 ? (
          <div className={`grid grid-cols-2 lg:grid-cols-4 gap-2 sm:gap-3 mb-3 sm:mb-4 ${compact ? 'mb-3' : ''}`}>
            {[
              { label: 'Cost basis', value: totals.costBasis, signed: false, pct: null },
              { label: 'Unrealised', value: totals.unrealisedGain, signed: true, pct: null },
              { label: 'Realised', value: totals.realisedGain, signed: true, pct: null },
              {
                label: 'Total return',
                value: totals.totalGain,
                signed: true,
                pct: totalReturnPct,
              },
            ].map((item) => (
              <div
                key={item.label}
                className="analytics-stat-tile px-3 py-2"
              >
                <p
                  className="text-[10px] uppercase tracking-wide mb-0.5"
                  style={{ color: 'var(--text-dimmed)' }}
                >
                  {item.label}
                </p>
                <p
                  className="text-sm font-semibold tabular"
                  style={{
                    color: item.signed
                      ? (item.value >= 0 ? 'var(--color-gain)' : 'var(--color-loss)')
                      : 'var(--text-primary)',
                  }}
                >
                  {item.signed ? (
                    <FlowSignedCurrency
                      {...FLOW_STATIC}
                      value={item.value}
                      currency={data.currency}
                      maximumFractionDigits={0}
                    />
                  ) : (
                    <FlowCurrency
                      {...FLOW_STATIC}
                      value={item.value}
                      currency={data.currency}
                      maximumFractionDigits={0}
                    />
                  )}
                </p>
                {item.pct != null ? (
                  <p className="text-[10px] mt-0.5 tabular" style={{ color: 'var(--text-dimmed)' }}>
                    <FlowPercent {...FLOW_STATIC} value={item.pct} maximumFractionDigits={1} /> ROI
                  </p>
                ) : null}
              </div>
            ))}
          </div>
        ) : null}

        <div className={`${compact ? 'hidden md:grid' : 'grid'} grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3 mb-4`}>
          {rows.map((row) => (
            <div key={row.type} className="analytics-stat-tile px-3 py-2.5">
              <div className="flex items-center justify-between gap-3 mb-1.5">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: row.color }} />
                  <span className="text-xs font-semibold truncate" style={{ color: 'var(--text-primary)' }}>
                    {row.label}
                  </span>
                </div>
                <div className="text-right shrink-0">
                  <p
                    className="text-xs font-semibold tabular"
                    style={{ color: row.totalGain >= 0 ? 'var(--color-gain)' : 'var(--color-loss)' }}
                  >
                    <FlowSignedCurrency
                      {...FLOW_STATIC}
                      value={row.totalGain}
                      currency={data?.currency ?? 'USD'}
                      maximumFractionDigits={0}
                    />
                  </p>
                  <p className="text-[10px] tabular" style={{ color: 'var(--text-dimmed)' }}>
                    <FlowPercent {...FLOW_STATIC} value={row.returnPct} maximumFractionDigits={1} />
                  </p>
                </div>
              </div>
              <div className="flex justify-between text-[10px] tabular" style={{ color: 'var(--text-dimmed)' }}>
                <span>
                  Unrealised{' '}
                  <FlowSignedCurrency
                    {...FLOW_STATIC}
                    value={row.unrealisedGain}
                    currency={data?.currency ?? 'USD'}
                    maximumFractionDigits={0}
                  />
                </span>
                <span>
                  Realised{' '}
                  <FlowSignedCurrency
                    {...FLOW_STATIC}
                    value={row.realisedGain}
                    currency={data?.currency ?? 'USD'}
                    maximumFractionDigits={0}
                  />
                </span>
              </div>
            </div>
          ))}
        </div>

        <div className="flex items-center gap-4 mb-3 text-[10px]" style={{ color: 'var(--text-dimmed)' }}>
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-sm" style={{ backgroundColor: GAIN_MUTED }} />
            Unrealised
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-sm" style={{ backgroundColor: GAIN }} />
            Realised
          </span>
        </div>

        <ResponsiveContainer width="100%" height={compact ? Math.max(140, chartRows.length * 44) : Math.max(160, chartRows.length * 52)}>
          <BarChart data={chartRows} layout="vertical" margin={{ top: 0, right: 8, left: 4, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" horizontal={false} />
            <XAxis
              type="number"
              tickFormatter={(v) => fmtValue(v, data?.currency ?? 'USD')}
              tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              type="category"
              dataKey="name"
              width={108}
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
                        className="pt-1.5 mt-1.5 space-y-1"
                        style={{ borderTop: '1px solid var(--glass-border)' }}
                      >
                        <ChartTooltipRow
                          label="Total"
                          value={fmtCurrency(row.total, currency)}
                          color={gainColor(row.total)}
                        />
                        <ChartTooltipRow
                          label="ROI"
                          value={`${row.returnPct.toFixed(1)}%`}
                          color="var(--text-secondary)"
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

export default CategoryPnLChart;
