import React from 'react';

/** Subtle crosshair for line / area charts */
export const CHART_CURSOR_CROSSHAIR = {
  stroke: 'rgba(255,255,255,0.12)',
  strokeWidth: 1,
} as const;

/** Row highlight for horizontal bar charts */
export const CHART_CURSOR_BAR_ROW = {
  fill: 'rgba(255,255,255,0.03)',
  stroke: 'rgba(255,255,255,0.07)',
  strokeWidth: 1,
  radius: 6,
} as const;

/** Column band for vertical bar / composed charts */
export const CHART_CURSOR_COLUMN = {
  fill: 'rgba(255,255,255,0.04)',
  radius: 6,
} as const;

export const CHART_ACTIVE_BAR = {
  stroke: 'rgba(255,255,255,0.22)',
  strokeWidth: 1,
} as const;

export const CHART_TOOLTIP_WRAPPER = {
  outline: 'none',
  zIndex: 20,
} as const;

interface ChartTooltipShellProps {
  title?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}

export function ChartTooltipShell({ title, children, className = '' }: ChartTooltipShellProps) {
  return (
    <div
      className={`px-3 py-2.5 rounded-xl text-xs shadow-2xl pointer-events-none min-w-[140px] ${className}`}
      style={{
        backgroundColor: 'var(--bg-elevated)',
        border: '1px solid var(--glass-border)',
        color: 'var(--text-primary)',
        backdropFilter: 'blur(12px)',
      }}
    >
      {title != null && title !== '' ? (
        <p
          className="font-semibold mb-2 truncate max-w-[220px]"
          style={{ color: 'var(--text-primary)' }}
        >
          {title}
        </p>
      ) : null}
      {children}
    </div>
  );
}

interface ChartTooltipRowProps {
  label: string;
  value: React.ReactNode;
  color?: string;
  dotColor?: string;
}

export function ChartTooltipRow({ label, value, color, dotColor }: ChartTooltipRowProps) {
  return (
    <div className="flex items-center justify-between gap-4 tabular leading-relaxed">
      <span className="flex items-center gap-1.5 shrink-0" style={{ color: 'var(--text-secondary)' }}>
        {dotColor ? (
          <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ backgroundColor: dotColor }} />
        ) : null}
        {label}
      </span>
      <span className="font-semibold text-right" style={{ color: color ?? 'var(--text-primary)' }}>
        {value}
      </span>
    </div>
  );
}
