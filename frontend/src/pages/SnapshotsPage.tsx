import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Camera, History, Loader2, Trash2 } from 'lucide-react';
import {
  FlowCurrency,
  FLOW_STATIC,
} from '@components/shared/FlowNumber';
import {
  useSnapshots,
  MONTHLY_SPAN_OPTIONS,
  YEARLY_SPAN_OPTIONS,
  defaultSpanForInterval,
} from '@features/snapshots/hooks/useSnapshots';
import type { SnapshotInterval } from '@features/snapshots/services/snapshotService';

function formatSnapshotDate(timestamp: string): string {
  return new Date(timestamp).toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

const SnapshotsPage: React.FC = () => {
  const {
    history,
    displayCurrency,
    isLoading,
    isSavingSnapshot,
    isDeletingSnapshot,
    isBackfilling,
    saveSnapshot,
    deleteSnapshot,
    backfillSnapshots,
  } = useSnapshots();

  const [interval, setInterval] = React.useState<SnapshotInterval>('monthly');
  const [span, setSpan] = React.useState(defaultSpanForInterval('monthly'));

  React.useEffect(() => {
    setSpan(defaultSpanForInterval(interval));
  }, [interval]);

  const spanOptions = interval === 'monthly' ? MONTHLY_SPAN_OPTIONS : YEARLY_SPAN_OPTIONS;
  const spanLabel = interval === 'monthly' ? 'months' : 'years';

  const handleDelete = (snapshotId: number, timestamp: string) => {
    const label = formatSnapshotDate(timestamp);
    if (window.confirm(`Delete snapshot from ${label}?`)) {
      deleteSnapshot(snapshotId);
    }
  };

  const handleBackfill = () => {
    const message = interval === 'monthly'
      ? `Rebuild month-end snapshots for the last ${span} months? Existing snapshots in that window will be replaced.`
      : `Rebuild year-end snapshots for the last ${span} years? Existing snapshots in that window will be replaced.`;

    if (window.confirm(message)) {
      backfillSnapshots({ interval, span });
    }
  };

  return (
    <div className="max-w-3xl mx-auto pb-28 lg:pb-8">
      <div className="flex items-center gap-3 mb-6">
        <Link
          to="/profile"
          className="p-2 rounded-lg transition-colors hover:bg-white/5"
          style={{ color: 'var(--text-dimmed)' }}
          aria-label="Back to profile"
        >
          <ArrowLeft className="w-4 h-4" />
        </Link>
        <div>
          <p className="text-[11px] tracking-widest uppercase" style={{ color: 'var(--text-dimmed)' }}>
            Portfolio history
          </p>
          <h1 className="text-2xl lg:text-3xl font-bold" style={{ color: 'var(--text-primary)' }}>
            Snapshots
          </h1>
        </div>
      </div>

      <div className="grid gap-4 mb-6">
        <div className="finance-card p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-white mb-1">Capture now</h2>
              <p className="text-xs" style={{ color: 'var(--text-dimmed)' }}>
                Save your current net worth using live asset prices.
              </p>
            </div>
            <button
              type="button"
              onClick={() => saveSnapshot()}
              disabled={isSavingSnapshot}
              className="inline-flex items-center gap-2 text-sm font-semibold px-4 py-2 rounded-full disabled:opacity-50"
              style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
            >
              {isSavingSnapshot ? <Loader2 className="w-4 h-4 animate-spin" /> : <Camera className="w-4 h-4" />}
              Create snapshot
            </button>
          </div>
        </div>

        <div className="finance-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <History className="w-4 h-4" style={{ color: 'var(--text-dimmed)' }} />
            <h2 className="text-sm font-semibold text-white">Backfill from history</h2>
          </div>
          <p className="text-xs mb-4" style={{ color: 'var(--text-dimmed)' }}>
            Rebuild snapshots from your transaction history using historical prices where available.
          </p>

          <div className="flex flex-wrap gap-4 mb-4">
            <div>
              <p className="text-[10px] uppercase tracking-widest mb-2" style={{ color: 'var(--text-dimmed)' }}>
                Interval
              </p>
              <div
                className="inline-flex p-1 rounded-full"
                style={{ backgroundColor: 'var(--segment-ctrl-bg)' }}
              >
                {(['monthly', 'yearly'] as const).map((value) => (
                  <button
                    key={value}
                    type="button"
                    onClick={() => setInterval(value)}
                    className="px-3 py-1 rounded-full text-xs font-semibold capitalize transition-colors"
                    style={{
                      color: interval === value ? 'var(--text-primary)' : 'var(--nav-inactive-icon)',
                      backgroundColor: interval === value ? 'var(--bg-surface)' : 'transparent',
                    }}
                  >
                    {value}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <p className="text-[10px] uppercase tracking-widest mb-2" style={{ color: 'var(--text-dimmed)' }}>
                Lookback
              </p>
              <select
                value={span}
                onChange={(e) => setSpan(Number(e.target.value))}
                className="text-sm px-3 py-1.5 rounded-lg outline-none"
                style={{
                  color: 'var(--text-primary)',
                  backgroundColor: 'var(--bg-input)',
                  border: '1px solid var(--glass-border)',
                }}
              >
                {spanOptions.map((option) => (
                  <option key={option} value={option}>
                    {option} {spanLabel}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            type="button"
            onClick={handleBackfill}
            disabled={isBackfilling}
            className="inline-flex items-center gap-2 text-sm font-medium px-4 py-2 rounded-full border disabled:opacity-50"
            style={{ borderColor: 'var(--glass-border)', color: 'var(--text-secondary)' }}
          >
            {isBackfilling && <Loader2 className="w-4 h-4 animate-spin" />}
            Run backfill
          </button>
        </div>
      </div>

      <div className="finance-card overflow-hidden">
        <div className="px-5 py-4 border-b" style={{ borderColor: 'var(--glass-border)' }}>
          <h2 className="text-sm font-semibold text-white">
            Saved snapshots
            {!isLoading && (
              <span className="ml-2 text-xs font-normal" style={{ color: 'var(--text-dimmed)' }}>
                ({history.length})
              </span>
            )}
          </h2>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center gap-2 py-12" style={{ color: 'var(--text-dimmed)' }}>
            <Loader2 className="w-4 h-4 animate-spin" />
            <span className="text-sm">Loading snapshots…</span>
          </div>
        ) : history.length === 0 ? (
          <div className="py-12 px-6 text-center">
            <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>No snapshots yet</p>
            <p className="text-xs mt-1" style={{ color: 'var(--text-dimmed)' }}>
              Create one now or run a backfill to populate your history.
            </p>
          </div>
        ) : (
          <ul>
            {history.map((snapshot, index) => (
              <li
                key={snapshot.id}
                className="flex items-center justify-between gap-4 px-5 py-3.5"
                style={{
                  borderBottom: index === history.length - 1 ? 'none' : '1px solid var(--glass-border)',
                }}
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>
                    {formatSnapshotDate(snapshot.timestamp)}
                  </p>
                  <p className="text-xs mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
                    ID {snapshot.id}
                  </p>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <p className="text-sm font-semibold tabular" style={{ color: 'var(--text-primary)' }}>
                    <FlowCurrency
                      {...FLOW_STATIC}
                      value={snapshot.total_value}
                      currency={snapshot.currency || displayCurrency}
                      maximumFractionDigits={0}
                    />
                  </p>
                  <button
                    type="button"
                    onClick={() => handleDelete(snapshot.id, snapshot.timestamp)}
                    disabled={isDeletingSnapshot}
                    className="p-2 rounded-lg transition-colors hover:bg-white/5 disabled:opacity-40"
                    style={{ color: '#c87878' }}
                    aria-label="Delete snapshot"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
};

export default SnapshotsPage;
