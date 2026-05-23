import React from 'react';

interface AnalyticsWidgetShellProps {
  title: string;
  subtitle?: string;
  icon?: React.ElementType;
  color?: string;
  isLoading?: boolean;
  isEmpty?: boolean;
  emptyTitle?: string;
  emptyMessage?: string;
  children: React.ReactNode;
  className?: string;
  compact?: boolean;
}

const AnalyticsWidgetShell: React.FC<AnalyticsWidgetShellProps> = ({
  title,
  subtitle,
  icon: Icon,
  color = '#52c07a',
  isLoading = false,
  isEmpty = false,
  emptyTitle = 'No data yet',
  emptyMessage = 'Add positions or save snapshots to populate this view.',
  children,
  className = '',
  compact = false,
}) => (
  <div className={`finance-card p-4 sm:p-5 flex flex-col ${className}`}>
    <div className={`flex items-start justify-between ${compact ? 'mb-3' : 'mb-4'}`}>
      <div className="flex items-start gap-2.5 sm:gap-3 min-w-0">
        {Icon && (
          <div
            className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl flex items-center justify-center shrink-0"
            style={{ backgroundColor: `${color}18` }}
          >
            <Icon className="w-3.5 h-3.5 sm:w-4 sm:h-4" style={{ color }} />
          </div>
        )}
        <div className="min-w-0">
          <p className="text-sm font-semibold leading-snug" style={{ color: 'var(--text-primary)' }}>{title}</p>
          {subtitle && (
            <p className="text-xs mt-0.5 leading-relaxed hidden sm:block" style={{ color: 'var(--text-dimmed)' }}>
              {subtitle}
            </p>
          )}
        </div>
      </div>
    </div>

    {isLoading ? (
      <div className={`${compact ? 'h-[160px]' : 'h-[180px]'} sm:h-[220px] shimmer rounded-xl`} />
    ) : isEmpty ? (
      <div className="flex flex-col items-center justify-center py-10 sm:py-12 gap-2 text-center">
        <p className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>{emptyTitle}</p>
        <p className="text-xs max-w-xs px-2" style={{ color: 'var(--text-dimmed)' }}>{emptyMessage}</p>
      </div>
    ) : (
      children
    )}
  </div>
);

export default AnalyticsWidgetShell;
