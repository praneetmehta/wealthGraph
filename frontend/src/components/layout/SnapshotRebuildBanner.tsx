import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Loader2, CheckCircle2, AlertTriangle, X } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import useSnapshotRebuildStore from '@store/useSnapshotRebuildStore';

const SnapshotRebuildBanner: React.FC = () => {
  const status = useSnapshotRebuildStore((s) => s.status);
  const dismiss = useSnapshotRebuildStore((s) => s.dismiss);
  const queryClient = useQueryClient();

  React.useEffect(() => {
    if (status?.status === 'complete') {
      queryClient.invalidateQueries({ queryKey: ['snapshot-history'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
    }
  }, [status?.status, queryClient]);

  const visible = status && status.status !== 'idle';
  if (!visible) return null;

  const isRunning = status.status === 'running';
  const isError = status.status === 'error';
  const isComplete = status.status === 'complete';

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -8 }}
        className="fixed top-0 inset-x-0 z-[60] px-4 pt-3 pointer-events-none"
      >
        <div
          className={`pointer-events-auto mx-auto max-w-3xl rounded-xl border px-4 py-2.5 shadow-lg backdrop-blur-md ${
            isError
              ? 'border-red-500/30 bg-red-950/90'
              : isComplete
                ? 'border-emerald-500/30 bg-neutral-950/95'
                : 'border-violet-500/30 bg-neutral-950/95'
          }`}
        >
          <div className="flex items-center gap-3">
            <div className="shrink-0">
              {isRunning && <Loader2 className="w-4 h-4 animate-spin text-violet-300" />}
              {isComplete && <CheckCircle2 className="w-4 h-4 text-emerald-400" />}
              {isError && <AlertTriangle className="w-4 h-4 text-red-400" />}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-medium text-white truncate">
                {isRunning ? 'Syncing portfolio history' : isComplete ? 'History updated' : 'Snapshot sync failed'}
              </p>
              <p className="text-[11px] text-neutral-400 truncate">{status.message}</p>
              {isRunning && (
                <div className="mt-1.5 h-1 rounded-full bg-white/[0.08] overflow-hidden">
                  <motion.div
                    className="h-full bg-gradient-to-r from-violet-500 to-teal-400"
                    initial={false}
                    animate={{ width: `${Math.max(4, Math.min(100, status.progress))}%` }}
                    transition={{ duration: 0.35, ease: 'easeOut' }}
                  />
                </div>
              )}
            </div>
            {status.current != null && status.total != null && status.total > 0 && isRunning && (
              <span className="text-[10px] tabular-nums text-neutral-500 shrink-0">
                {status.current}/{status.total}
              </span>
            )}
            {!isRunning && (
              <button
                type="button"
                onClick={dismiss}
                className="p-1 rounded-full text-neutral-500 hover:text-white hover:bg-white/10 shrink-0"
                aria-label="Dismiss"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>
      </motion.div>
    </AnimatePresence>
  );
};

export default SnapshotRebuildBanner;
