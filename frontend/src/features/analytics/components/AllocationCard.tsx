import React, { useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { FlowNumber, FLOW_STATIC } from '@components/shared/FlowNumber';
import type { ModuleMeta } from '@/constants/assetTaxonomy';
import {
  getAllocationDisplay,
  type AllocationDisplaySlice,
  type AllocationViewMode,
} from '@features/analytics/utils/portfolioMetrics';
import { ChartTooltipRow, ChartTooltipShell } from './chartPrimitives';
import { fmtCurrency } from '../utils/formatters';

interface AssetWithLive {
  module_type: string;
  asset_metadata?: Record<string, unknown>;
  live?: { current_value?: number };
}

interface AllocationCardProps {
  assetsWithValues: AssetWithLive[];
  moduleMeta?: Record<string, ModuleMeta>;
  currency?: string;
  className?: string;
  /** Hide card chrome — useful when embedded in mobile tab panels. */
  embedded?: boolean;
}

const VIEW_OPTIONS: { id: AllocationViewMode; label: string }[] = [
  { id: 'detailed', label: 'Detailed' },
  { id: 'summary', label: 'Summary' },
];

function segmentCenterPct(categories: AllocationDisplaySlice[], index: number): number {
  let left = 0;
  for (let i = 0; i < index; i += 1) {
    left += categories[i].pct;
  }
  return left + categories[index].pct / 2;
}

const AllocationStackedBar: React.FC<{
  categories: AllocationDisplaySlice[];
  currency: string;
}> = ({ categories, currency }) => {
  const barRef = useRef<HTMLDivElement>(null);
  const [hovered, setHovered] = useState<AllocationDisplaySlice | null>(null);
  const hoveredIndex = hovered
    ? categories.findIndex((category) => category.type === hovered.type)
    : -1;

  return (
    <div className="relative pt-16 -mt-16">
      {hovered && hoveredIndex >= 0 && (
        <div
          className="absolute top-0 z-20 pointer-events-none"
          style={{
            left: `${segmentCenterPct(categories, hoveredIndex)}%`,
            transform: 'translateX(-50%)',
          }}
        >
          <ChartTooltipShell title={hovered.label}>
            <div className="space-y-0.5">
              <ChartTooltipRow
                label="Value"
                value={fmtCurrency(Math.abs(hovered.value), currency)}
                dotColor={hovered.color}
              />
              <ChartTooltipRow
                label="Share"
                value={`${hovered.pct.toFixed(1)}%`}
              />
            </div>
          </ChartTooltipShell>
        </div>
      )}

      <div ref={barRef} className="flex h-2.5 rounded-full overflow-hidden gap-px w-full">
        {categories.map((category) => (
          <div
            key={category.type}
            style={{ width: `${category.pct}%`, backgroundColor: category.color }}
            className={`transition-all duration-200 min-w-[3px] ${
              hovered?.type === category.type ? 'brightness-125 ring-1 ring-white/30' : 'hover:brightness-110'
            }`}
            onMouseEnter={() => setHovered(category)}
            onMouseLeave={() => setHovered(null)}
            onFocus={() => setHovered(category)}
            onBlur={() => setHovered(null)}
            role="img"
            aria-label={`${category.label}: ${fmtCurrency(Math.abs(category.value), currency)}, ${category.pct.toFixed(1)}%`}
            tabIndex={0}
          />
        ))}
        {categories.length === 0 && <div className="flex-1 bg-white/10 rounded-full" />}
      </div>
    </div>
  );
};

const AllocationCard: React.FC<AllocationCardProps> = ({
  assetsWithValues,
  moduleMeta,
  currency = 'USD',
  className = '',
  embedded = false,
}) => {
  const [view, setView] = useState<AllocationViewMode>('detailed');

  const { bar, legend } = useMemo(
    () => getAllocationDisplay(assetsWithValues, view, moduleMeta),
    [assetsWithValues, view, moduleMeta],
  );

  const body = (
    <>
      <AllocationStackedBar categories={bar} currency={currency} />
      {legend.length > 0 ? (
        <div className="grid grid-cols-2 gap-x-3 gap-y-2 mt-3">
          {legend.map((item) => (
            <div key={item.type} className="flex items-center gap-1.5 min-w-0">
              <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: item.color }} />
              <span className="text-xs text-neutral-400 truncate">{item.label}</span>
              <span className="text-xs text-neutral-600 ml-auto tabular shrink-0">
                <FlowNumber {...FLOW_STATIC} value={item.pct} format={{ maximumFractionDigits: 0 }} suffix="%" />
              </span>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-xs mt-3" style={{ color: 'var(--text-dimmed)' }}>
          Add assets to see allocation.
        </p>
      )}
    </>
  );

  if (embedded) {
    return <div className={className}>{body}</div>;
  }

  return (
    <div className={`finance-card p-5 h-full ${className}`}>
      <div className="flex items-center justify-between gap-3 mb-3">
        <h2 className="text-sm font-semibold text-white shrink-0">Allocation</h2>
        <div
          className="flex gap-1 p-1 rounded-full shrink-0"
          style={{ backgroundColor: 'var(--segment-ctrl-bg)' }}
        >
          {VIEW_OPTIONS.map((option) => (
            <button
              key={option.id}
              type="button"
              onClick={() => setView(option.id)}
              className="relative px-2.5 py-1 rounded-full text-[10px] font-semibold tracking-wide transition-colors whitespace-nowrap"
              style={{
                color: view === option.id ? 'var(--text-primary)' : 'var(--nav-inactive-icon)',
              }}
            >
              {view === option.id && (
                <motion.div
                  layoutId="allocation-view-active"
                  className="absolute inset-0 rounded-full"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    boxShadow: '0 1px 3px rgba(0,0,0,0.35)',
                  }}
                  transition={{ type: 'spring', bounce: 0.2, duration: 0.4 }}
                />
              )}
              <span className="relative z-10">{option.label}</span>
            </button>
          ))}
        </div>
      </div>
      {body}
    </div>
  );
};

export default AllocationCard;
