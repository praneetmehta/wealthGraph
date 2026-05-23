import React, { useEffect, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { useMediaQuery } from '@features/today/hooks/useMediaQuery';

interface AnalyticsMoreSectionProps {
  label?: string;
  children: React.ReactNode;
}

/**
 * On mobile, tucks secondary analytics charts behind a single expand control.
 * Always expanded on lg+ viewports.
 */
const AnalyticsMoreSection: React.FC<AnalyticsMoreSectionProps> = ({
  label = 'More charts & activity',
  children,
}) => {
  const isDesktop = useMediaQuery('(min-width: 1024px)');
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    if (isDesktop) {
      setExpanded(true);
    }
  }, [isDesktop]);

  if (isDesktop) {
    return <div className="space-y-3 lg:space-y-4">{children}</div>;
  }

  return (
    <div className="mb-3">
      <button
        type="button"
        onClick={() => setExpanded((open) => !open)}
        aria-expanded={expanded}
        className="finance-card w-full p-4 flex items-center justify-between gap-3 text-left transition-opacity hover:opacity-90"
      >
        <div>
          <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            {label}
          </p>
          <p className="text-xs mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
            Asset waterfall, allocation history, cash flows
          </p>
        </div>
        <ChevronDown
          className={`w-5 h-5 shrink-0 transition-transform duration-200 ${expanded ? 'rotate-180' : ''}`}
          style={{ color: 'var(--text-dimmed)' }}
        />
      </button>

      {expanded ? (
        <div className="space-y-3 mt-3">{children}</div>
      ) : null}
    </div>
  );
};

export default AnalyticsMoreSection;
