import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Check, Loader2 } from 'lucide-react';
import type { CsvAnalyzeProgress, CsvAnalyzeResolution } from '../services/csvImportService';

const ANALYZE_PHASES = [
  { id: 'parsing', label: 'Read' },
  { id: 'mapping', label: 'Map' },
  { id: 'resolving', label: 'Lookup' },
  { id: 'rows', label: 'Classify' },
  { id: 'finalizing', label: 'Finish' },
] as const;

const COMMIT_PHASES = [
  { id: 'validating', label: 'Validate' },
  { id: 'importing', label: 'Import' },
  { id: 'postprocess', label: 'Finalize' },
  { id: 'finalizing', label: 'Done' },
] as const;

function phaseIndex(phase: string, phases: readonly { id: string; label: string }[]): number {
  const idx = phases.findIndex((p) => p.id === phase);
  return idx >= 0 ? idx : 0;
}

interface CsvImportAnalyzeProgressProps {
  progress: CsvAnalyzeProgress | null;
  resolutions: CsvAnalyzeResolution[];
  mode?: 'analyze' | 'commit';
}

const CsvImportAnalyzeProgress: React.FC<CsvImportAnalyzeProgressProps> = ({
  progress,
  resolutions,
  mode = 'analyze',
}) => {
  if (!progress) return null;

  const phases = mode === 'commit' ? COMMIT_PHASES : ANALYZE_PHASES;
  const pct = Math.max(0, Math.min(100, progress.progress));
  const activeIdx = phaseIndex(progress.phase, phases);
  const unitLabel = progress.phase === 'resolving'
    ? ' securities'
    : progress.phase === 'importing'
      ? ' transactions'
      : ' rows';
  const recentTitle = mode === 'commit' ? 'Recent imports' : 'Recent lookups';

  return (
    <div className="w-full max-w-md mx-auto space-y-4">
      <div className="flex items-center justify-center gap-1.5">
        {phases.map((phase, index) => {
          const done = index < activeIdx;
          const active = index === activeIdx;
          return (
            <React.Fragment key={phase.id}>
              <div className="flex flex-col items-center gap-1 min-w-[52px]">
                <div
                  className={`w-7 h-7 rounded-full flex items-center justify-center border transition-colors ${
                    done
                      ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                      : active
                        ? 'bg-white/10 border-white/30 text-white'
                        : 'bg-white/[0.03] border-white/10 text-neutral-600'
                  }`}
                >
                  {done ? (
                    <Check className="w-3.5 h-3.5" />
                  ) : active ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <span className="text-[10px] font-semibold">{index + 1}</span>
                  )}
                </div>
                <span
                  className={`text-[10px] font-medium ${
                    active ? 'text-white' : done ? 'text-neutral-400' : 'text-neutral-600'
                  }`}
                >
                  {phase.label}
                </span>
              </div>
              {index < phases.length - 1 && (
                <div
                  className={`h-px w-4 mb-4 transition-colors ${
                    index < activeIdx ? 'bg-emerald-500/40' : 'bg-white/10'
                  }`}
                />
              )}
            </React.Fragment>
          );
        })}
      </div>

      <div>
        <div className="flex items-center justify-between gap-3 mb-2">
          <p className="text-sm font-medium text-white">{progress.message}</p>
          <span className="text-xs tabular-nums text-neutral-400">{pct}%</span>
        </div>
        <div className="h-2 rounded-full overflow-hidden bg-white/[0.06]">
          <motion.div
            className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-teal-400"
            initial={false}
            animate={{ width: `${pct}%` }}
            transition={{ duration: 0.35, ease: 'easeOut' }}
          />
        </div>
        {progress.current != null && progress.total != null && progress.total > 0 && (
          <p className="text-[11px] text-neutral-500 mt-2 tabular-nums">
            {progress.current} / {progress.total}
            {unitLabel}
          </p>
        )}
      </div>

      <AnimatePresence initial={false}>
        {resolutions.length > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <div className="rounded-xl border border-white/[0.08] bg-white/[0.03] px-3 py-2.5 max-h-36 overflow-y-auto">
              <p className="text-[10px] uppercase tracking-wide text-neutral-500 mb-2">{recentTitle}</p>
              <ul className="space-y-1.5">
                {resolutions.map((item, index) => (
                  <motion.li
                    key={`${item.label}-${index}`}
                    initial={{ opacity: 0, x: -8 }}
                    animate={{ opacity: 1, x: 0 }}
                    className="flex items-center justify-between gap-2 text-xs"
                  >
                    <span className="truncate text-neutral-300">{item.label}</span>
                    {item.ticker ? (
                      <span className="flex-shrink-0 font-mono text-emerald-300">{item.ticker}</span>
                    ) : (
                      <span className="flex-shrink-0 text-amber-400/90">no match</span>
                    )}
                  </motion.li>
                ))}
              </ul>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export default CsvImportAnalyzeProgress;
