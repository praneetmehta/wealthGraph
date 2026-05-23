import React from 'react';
import { Link } from 'react-router-dom';
import { Layers, ArrowUpRight, Newspaper } from 'lucide-react';

interface PlannedWidget {
  icon: React.ElementType;
  title: string;
  description: string;
  color: string;
  href?: string;
  live?: boolean;
}

const PLANNED_WIDGETS: PlannedWidget[] = [
  {
    icon: Newspaper,
    title: 'Newsroom',
    description: 'Headlines for stocks, crypto, commodities, real estate, and macro',
    color: '#7aaad4',
    href: '/news',
    live: true,
  },
  {
    icon: Layers,
    title: 'Simulation Mode',
    description: 'Replay stock & crypto trades vs a passive benchmark (buy-only hold)',
    color: '#a87ec8',
    href: '/simulation',
    live: true,
  },
];

const PlannedWidgetsRow: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <div className="mb-2">
    <p className="text-[11px] font-semibold uppercase tracking-widest mb-3 sm:mb-4" style={{ color: 'var(--text-dimmed)' }}>
      Explore
    </p>
    <div className={`grid gap-3 sm:gap-4 ${compact ? 'grid-cols-2' : 'grid-cols-1 sm:grid-cols-2'}`}>
      {PLANNED_WIDGETS.map(widget => {
        const inner = (
          <>
            <div className="flex items-center justify-between gap-2">
              <div
                className={`${compact ? 'w-8 h-8' : 'w-9 h-9'} rounded-xl flex items-center justify-center shrink-0`}
                style={{ backgroundColor: `${widget.color}18` }}
              >
                <widget.icon className="w-3.5 h-3.5 sm:w-4 sm:h-4" style={{ color: widget.color }} />
              </div>
              {widget.live ? (
                <span className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-widest" style={{ color: widget.color }}>
                  Open
                  <ArrowUpRight className="w-3 h-3" />
                </span>
              ) : (
                <span
                  className="text-[10px] font-semibold uppercase tracking-widest px-2 py-0.5 rounded-full"
                  style={{ backgroundColor: 'var(--bg-input)', color: 'var(--text-dimmed)' }}
                >
                  Planned
                </span>
              )}
            </div>
            <div>
              <p className={`font-semibold mb-0.5 sm:mb-1 ${compact ? 'text-xs' : 'text-sm'}`} style={{ color: 'var(--text-primary)' }}>{widget.title}</p>
              <p className={`leading-relaxed ${compact ? 'text-[10px] line-clamp-2 hidden sm:block' : 'text-xs'}`} style={{ color: 'var(--text-dimmed)' }}>{widget.description}</p>
            </div>
          </>
        );

        if (widget.href) {
          return (
            <Link
              key={widget.title}
              to={widget.href}
              className={`finance-card analytics-link-card flex flex-col gap-2 sm:gap-3 ${compact ? 'p-3 sm:p-5' : 'p-5'}`}
            >
              {inner}
            </Link>
          );
        }

        return (
          <div key={widget.title} className={`finance-card flex flex-col gap-2 sm:gap-3 opacity-60 ${compact ? 'p-3 sm:p-5' : 'p-5'}`}>
            {inner}
          </div>
        );
      })}
    </div>
  </div>
);

export default PlannedWidgetsRow;
