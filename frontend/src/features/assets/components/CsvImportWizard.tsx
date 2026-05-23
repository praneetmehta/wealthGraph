import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X, Upload, AlertTriangle, FileSpreadsheet,
} from 'lucide-react';
import csvImportService, {
  type CsvImportCommitResponse,
  type CsvImportStudioAnalyzeResponse,
  type CsvAnalyzeProgress,
  type CsvAnalyzeResolution,
} from '../services/csvImportService';
import useSnapshotRebuildStore from '@store/useSnapshotRebuildStore';
import CsvImportStudio from './CsvImportStudio';
import CsvImportResult from './CsvImportResult';
import CsvImportAnalyzeProgress from './CsvImportAnalyzeProgress';

type Step = 'upload' | 'studio' | 'result';

interface CsvImportWizardProps {
  onClose: () => void;
  onComplete: () => void;
}

const cardStyle: React.CSSProperties = {
  backgroundColor: 'var(--bg-surface)',
  border: '1px solid var(--glass-border)',
};

const CsvImportWizard: React.FC<CsvImportWizardProps> = ({ onClose, onComplete }) => {
  const [step, setStep] = React.useState<Step>('upload');
  const [isLoading, setIsLoading] = React.useState(false);
  const [analyzeProgress, setAnalyzeProgress] = React.useState<CsvAnalyzeProgress | null>(null);
  const [recentResolutions, setRecentResolutions] = React.useState<CsvAnalyzeResolution[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [studioData, setStudioData] = React.useState<CsvImportStudioAnalyzeResponse | null>(null);
  const [commitResult, setCommitResult] = React.useState<CsvImportCommitResponse | null>(null);
  const [isUndoing, setIsUndoing] = React.useState(false);
  const [isSyncing, setIsSyncing] = React.useState(false);
  const [historySynced, setHistorySynced] = React.useState(false);
  const [undone, setUndone] = React.useState(false);
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const handleFile = async (file: File) => {
    setError(null);
    setIsLoading(true);
    setStudioData(null);
    setAnalyzeProgress({
      phase: 'parsing',
      progress: 2,
      message: 'Uploading CSV…',
    });
    setRecentResolutions([]);
    try {
      const result = await csvImportService.analyzeStudioWithProgress(file, (progress) => {
        setAnalyzeProgress(progress);
        if (progress.phase === 'resolving' && progress.lookup_label) {
          setRecentResolutions((prev) => {
            const next = [{
              label: progress.lookup_label!,
              ticker: progress.resolved_ticker ?? null,
            }, ...prev.filter((item) => item.label !== progress.lookup_label)];
            return next.slice(0, 6);
          });
        }
      });
      setStudioData(result);
      setStep('studio');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to analyze CSV');
    } finally {
      setIsLoading(false);
      setAnalyzeProgress(null);
      setRecentResolutions([]);
    }
  };

  const handleStudioComplete = (result: CsvImportCommitResponse) => {
    setCommitResult(result);
    setUndone(false);
    setHistorySynced(false);
    setStep('result');
    onComplete();
  };

  const finalizeImport = React.useCallback(async (rebuildSnapshots: boolean) => {
    if (undone || commitResult?.batch_id == null) return false;
    const totalImported = commitResult.total_transactions
      ?? ((commitResult.created_assets ?? 0) + (commitResult.added_transactions ?? 0));
    if (totalImported <= 0) return false;

    try {
      const response = await csvImportService.finalizeImportBatch(
        commitResult.batch_id,
        { rebuild_snapshots: rebuildSnapshots },
      );
      if (response.snapshot_rebuild_scheduled) {
        setHistorySynced(true);
        useSnapshotRebuildStore.getState().startPolling();
      }
      return response.snapshot_rebuild_scheduled;
    } catch {
      return false;
    }
  }, [undone, commitResult]);

  const finalizeImportIfAccepted = React.useCallback(async () => {
    if (step !== 'result' || undone || commitResult?.batch_id == null) {
      return;
    }
    const autoRebuild = commitResult.snapshot_rebuild_auto === true;
    await finalizeImport(autoRebuild);
  }, [step, undone, commitResult, finalizeImport]);

  const handleSyncHistory = async () => {
    setIsSyncing(true);
    setError(null);
    try {
      await finalizeImport(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not sync portfolio history');
    } finally {
      setIsSyncing(false);
    }
  };

  const handleClose = () => {
    void finalizeImportIfAccepted().finally(onClose);
  };

  const handleUndo = async () => {
    if (!commitResult?.batch_id) return;
    setIsUndoing(true);
    setError(null);
    try {
      const undoneResult = await csvImportService.undoImportBatch(commitResult.batch_id);
      setCommitResult(undoneResult);
      setUndone(true);
      onComplete();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to undo import');
    } finally {
      setIsUndoing(false);
    }
  };

  const isWide = step === 'studio' || step === 'result';

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={handleClose} />
      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: 24 }}
        className={`relative w-full ${isWide ? 'sm:max-w-7xl' : 'sm:max-w-3xl'} max-h-[92vh] overflow-hidden rounded-t-2xl sm:rounded-2xl shadow-2xl flex flex-col`}
        style={cardStyle}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
          <div>
            <h2 className="text-base font-semibold text-white">Import from CSV</h2>
            <p className="text-xs text-neutral-400 mt-0.5">
              {step === 'upload' && 'Smart parsing with name→ticker resolution'}
              {step === 'studio' && 'Map columns, hide noise, exclude rows, then import'}
              {step === 'result' && (undone ? 'Import reversed' : 'Review import results')}
            </p>
          </div>
          <button onClick={handleClose} className="p-2 rounded-full hover:bg-white/10 text-neutral-400 hover:text-white transition-colors">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className={`flex-1 overflow-hidden flex flex-col ${step === 'studio' || step === 'result' ? 'px-5 py-4' : 'overflow-y-auto px-5 py-4'}`}>
          {error && (
            <div className="mb-4 flex items-start gap-2 rounded-xl px-3 py-2.5 text-sm text-red-300 bg-red-500/10 border border-red-500/20">
              <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <AnimatePresence mode="wait">
            {step === 'upload' && (
              <motion.div key="upload" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isLoading}
                  className="w-full flex flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed border-white/15 hover:border-white/30 px-6 py-12 transition-colors"
                >
                  {isLoading ? (
                    <CsvImportAnalyzeProgress
                      progress={analyzeProgress}
                      resolutions={recentResolutions}
                    />
                  ) : (
                    <Upload className="w-8 h-8 text-neutral-400" />
                  )}
                  {!isLoading && (
                    <div className="text-center">
                      <p className="text-sm font-medium text-white">Choose a CSV file</p>
                      <p className="text-xs text-neutral-500 mt-1 max-w-md">
                        Auto-maps columns, resolves company names to tickers, detects fees and cash rows,
                        and lets you fine-tune before import.
                      </p>
                    </div>
                  )}
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".csv,text/csv"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) void handleFile(file);
                  }}
                />
              </motion.div>
            )}

            {step === 'studio' && studioData && (
              <motion.div key="studio" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex flex-col flex-1 min-h-0">
                <CsvImportStudio
                  initial={studioData}
                  onBack={() => setStep('upload')}
                  onComplete={handleStudioComplete}
                />
              </motion.div>
            )}

            {step === 'result' && commitResult && (
              <motion.div key="result" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex flex-col flex-1 min-h-0">
                <CsvImportResult
                  result={commitResult}
                  onDone={handleClose}
                  onUndo={() => void handleUndo()}
                  onSyncHistory={() => void handleSyncHistory()}
                  isUndoing={isUndoing}
                  isSyncing={isSyncing}
                  historySynced={historySynced}
                  undone={undone}
                />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {step === 'upload' && (
          <div className="px-5 py-4 border-t border-white/[0.06] flex items-center gap-2 text-xs text-neutral-500">
            <FileSpreadsheet className="w-3.5 h-3.5" />
            Brokerage exports · up to 1000 rows
          </div>
        )}
      </motion.div>
    </div>
  );
};

export default CsvImportWizard;
