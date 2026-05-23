import React from 'react';
import { motion } from 'framer-motion';
import {
  CheckCircle2, RotateCcw, Loader2, Plus, ArrowRightLeft, History,
} from 'lucide-react';
import type { CsvImportCommitResponse } from '../services/csvImportService';
import usePrivacyModeStore from '@store/usePrivacyModeStore';
import { PRIVACY_MASK } from '@/utils/privacyDisplay';

interface CsvImportResultProps {
  result: CsvImportCommitResponse;
  onDone: () => void;
  onUndo: () => void;
  onSyncHistory?: () => void;
  isUndoing: boolean;
  isSyncing: boolean;
  historySynced: boolean;
  undone: boolean;
}

const actionLabel: Record<string, string> = {
  asset_created: 'New asset',
  transaction_added: 'Transaction',
  duplicate_skipped: 'Duplicate skipped',
};

const CsvImportResult: React.FC<CsvImportResultProps> = ({
  result,
  onDone,
  onUndo,
  onSyncHistory,
  isUndoing,
  isSyncing,
  historySynced,
  undone,
}) => {
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);
  const applied = result.applied_items ?? [];
  const dupes = result.duplicates_skipped ?? 0;
  const totalImported = result.total_transactions
    ?? (result.created_assets + result.added_transactions);
  const impact = result.snapshot_impact ?? 'none';
  const syncRecommended = result.snapshot_rebuild_recommended ?? result.snapshot_rebuild_scheduled;
  const autoSync = result.snapshot_rebuild_auto ?? false;
  const showSyncButton = !undone
    && syncRecommended
    && !autoSync
    && !historySynced
    && result.batch_id != null
    && totalImported > 0;

  const statusMessage = (() => {
    if (undone) return 'Imported transactions and assets from this batch were removed.';
    if (historySynced || autoSync) {
      return 'Transactions are saved. Portfolio history is syncing in the background.';
    }
    if (syncRecommended) {
      return 'Transactions are saved. Current holdings are updated — historical charts stay as-is until you sync portfolio history.';
    }
    return 'Review what changed below. You can undo this import if something looks wrong.';
  })();

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex flex-col flex-1 min-h-0"
    >
      <div className="flex flex-col items-center text-center py-4">
        {undone ? (
          <RotateCcw className="w-12 h-12 text-amber-400 mb-3" />
        ) : (
          <CheckCircle2 className="w-12 h-12 text-emerald-400 mb-3" />
        )}
        <p className="text-lg font-semibold text-white">
          {undone ? 'Import undone' : 'Import complete'}
        </p>
        <p className="text-sm text-neutral-400 mt-1 max-w-md">
          {statusMessage}
        </p>
        {!undone && syncRecommended && impact === 'minor' && !historySynced && !autoSync && (
          <p className="text-[11px] text-neutral-500 mt-2 max-w-md">
            Small backdated imports skip automatic history sync so a single old trade does not rebuild your whole timeline.
          </p>
        )}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-4">
        <StatCard label="Transactions imported" value={totalImported} accent="violet" />
        <StatCard label="New assets" value={result.created_assets} accent="emerald" />
        <StatCard label="Duplicates skipped" value={dupes} accent="amber" />
        <StatCard label="Errors" value={result.errors.length} accent="red" />
      </div>

      {totalImported > 0 && result.created_assets > 0 && (
        <p className="text-[11px] text-neutral-500 mb-3 -mt-1">
          {result.created_assets} first buy{result.created_assets === 1 ? '' : 's'} created new assets;
          {' '}
          {result.added_transactions} additional buy{result.added_transactions === 1 ? '' : 's'} on existing holdings.
        </p>
      )}

      {result.errors.length > 0 && (
        <div className="mb-4 rounded-xl px-3 py-2 text-xs text-red-300 bg-red-500/10 border border-red-500/20 max-h-24 overflow-y-auto">
          {result.errors.map((e) => <p key={e}>{e}</p>)}
        </div>
      )}

      <div className="flex-1 min-h-0 overflow-y-auto rounded-xl border border-white/[0.06] bg-neutral-950/30">
        <table className="w-full text-[11px]">
          <thead className="sticky top-0 bg-neutral-900/95 backdrop-blur">
            <tr className="text-left text-neutral-500 border-b border-white/[0.06]">
              <th className="px-3 py-2 font-medium">Row</th>
              <th className="px-3 py-2 font-medium">Change</th>
              <th className="px-3 py-2 font-medium">Asset</th>
              <th className="px-3 py-2 font-medium">Details</th>
            </tr>
          </thead>
          <tbody>
            {applied.map((item) => (
              <tr key={`${item.row_number}-${item.transaction_id}`} className="border-b border-white/[0.04]">
                <td className="px-3 py-2 tabular-nums text-neutral-500">{item.row_number ?? '—'}</td>
                <td className="px-3 py-2">
                  <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                    {item.asset_created ? <Plus className="w-3 h-3" /> : <ArrowRightLeft className="w-3 h-3" />}
                    {actionLabel[item.action] ?? item.action}
                  </span>
                </td>
                <td className="px-3 py-2">
                  <div className="text-white font-medium">{item.identifier || item.friendly_name}</div>
                  <div className="text-neutral-500 truncate">{item.friendly_name}</div>
                </td>
                <td className="px-3 py-2 text-neutral-400 tabular-nums">
                  {privacyMode
                    ? PRIVACY_MASK
                    : `${item.transaction_type} · ${item.quantity} @ ${item.price_per_unit} ${item.currency}`}
                </td>
              </tr>
            ))}
            {(result.preview ?? [])
              .filter((r) => r.action === 'duplicate_skipped')
              .map((r) => (
                <tr key={`dup-${r.row_number}`} className="border-b border-white/[0.04] opacity-70">
                  <td className="px-3 py-2 tabular-nums text-neutral-500">{r.row_number}</td>
                  <td className="px-3 py-2">
                    <span className="inline-flex px-1.5 py-0.5 rounded text-[10px] font-medium bg-amber-500/10 text-amber-300 border border-amber-500/20">
                      Duplicate skipped
                    </span>
                  </td>
                  <td className="px-3 py-2 text-white">{r.identifier}</td>
                  <td className="px-3 py-2 text-neutral-500">{r.warning ?? 'Already in portfolio'}</td>
                </tr>
              ))}
          </tbody>
        </table>
        {applied.length === 0 && dupes === 0 && (
          <p className="px-4 py-8 text-center text-sm text-neutral-500">Nothing new was imported.</p>
        )}
      </div>

      <div className="mt-4 flex items-center justify-between gap-3 pt-3 border-t border-white/[0.06]">
        <div className="flex items-center gap-2">
          {!undone && result.batch_id != null && totalImported > 0 ? (
            <button
              type="button"
              onClick={onUndo}
              disabled={isUndoing || isSyncing}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm text-amber-300 border border-amber-500/30 hover:bg-amber-500/10 disabled:opacity-50"
            >
              {isUndoing ? <Loader2 className="w-4 h-4 animate-spin" /> : <RotateCcw className="w-4 h-4" />}
              Undo import
            </button>
          ) : (
            <span />
          )}
          {showSyncButton && onSyncHistory && (
            <button
              type="button"
              onClick={onSyncHistory}
              disabled={isSyncing || isUndoing}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm text-violet-200 border border-violet-500/30 hover:bg-violet-500/10 disabled:opacity-50"
            >
              {isSyncing ? <Loader2 className="w-4 h-4 animate-spin" /> : <History className="w-4 h-4" />}
              Sync portfolio history
            </button>
          )}
        </div>
        <button
          type="button"
          onClick={onDone}
          disabled={isSyncing}
          className="px-4 py-2 rounded-full text-sm font-semibold bg-white text-black hover:bg-neutral-100 disabled:opacity-50"
        >
          Done
        </button>
      </div>
    </motion.div>
  );
};

const StatCard: React.FC<{ label: string; value: number; accent: 'emerald' | 'violet' | 'amber' | 'red' }> = ({
  label, value, accent,
}) => {
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);
  const colors = {
    emerald: 'text-emerald-300 border-emerald-500/20 bg-emerald-500/10',
    violet: 'text-violet-300 border-violet-500/20 bg-violet-500/10',
    amber: 'text-amber-300 border-amber-500/20 bg-amber-500/10',
    red: 'text-red-300 border-red-500/20 bg-red-500/10',
  };
  return (
    <div className={`rounded-xl border px-3 py-2 ${colors[accent]}`}>
      <p className="text-[10px] uppercase tracking-wide opacity-80">{label}</p>
      <p className="text-xl font-bold tabular-nums">{privacyMode ? PRIVACY_MASK : value}</p>
    </div>
  );
};

export default CsvImportResult;
