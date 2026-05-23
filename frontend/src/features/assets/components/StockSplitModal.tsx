import React from 'react';
import { Loader2, Split } from 'lucide-react';
import corporateActionService, {
  type StockSplitPreviewResponse,
} from '../services/corporateActionService';
import { QUANTITY_TICKER_MODULE_TYPES } from '@/constants/assetTaxonomy';

interface StockSplitModalProps {
  assetId: number;
  assetName: string;
  moduleType: string;
  initialEffectiveAt?: string;
  onClose: () => void;
  onApplied: () => void;
}

const StockSplitModal: React.FC<StockSplitModalProps> = ({
  assetId,
  assetName,
  moduleType,
  initialEffectiveAt,
  onClose,
  onApplied,
}) => {
  const [effectiveAt, setEffectiveAt] = React.useState(
    initialEffectiveAt?.slice(0, 16) ?? new Date().toISOString().slice(0, 16),
  );
  const [numerator, setNumerator] = React.useState('4');
  const [denominator, setDenominator] = React.useState('1');
  const [note, setNote] = React.useState('');
  const [preview, setPreview] = React.useState<StockSplitPreviewResponse | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [applying, setApplying] = React.useState(false);

  if (!QUANTITY_TICKER_MODULE_TYPES.has(moduleType)) {
    return null;
  }

  const payload = {
    effective_at: new Date(effectiveAt).toISOString(),
    ratio_numerator: Number(numerator),
    ratio_denominator: Number(denominator) || 1,
    note: note.trim() || undefined,
  };

  const handlePreview = async () => {
    setError(null);
    setLoading(true);
    try {
      const result = await corporateActionService.previewSplit(assetId, payload);
      setPreview(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Preview failed');
      setPreview(null);
    } finally {
      setLoading(false);
    }
  };

  const handleApply = async () => {
    setError(null);
    setApplying(true);
    try {
      await corporateActionService.applySplit(assetId, payload);
      onApplied();
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Apply failed');
    } finally {
      setApplying(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div
        className="relative w-full max-w-lg rounded-2xl border shadow-2xl overflow-hidden"
        style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--glass-border)' }}
      >
        <div className="px-5 py-4 border-b border-white/[0.06] flex items-center gap-2">
          <Split className="w-4 h-4 text-emerald-400" />
          <div>
            <h3 className="text-sm font-semibold text-white">Stock split</h3>
            <p className="text-xs text-neutral-500">{assetName}</p>
          </div>
        </div>

        <div className="px-5 py-4 space-y-4 max-h-[70vh] overflow-y-auto">
          {error && (
            <p className="text-xs text-red-300 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{error}</p>
          )}

          <label className="block text-xs text-neutral-400">
            Effective date/time
            <input
              type="datetime-local"
              value={effectiveAt}
              onChange={(e) => setEffectiveAt(e.target.value)}
              className="mt-1 w-full rounded-lg px-3 py-2 text-sm text-white bg-white/[0.04] border border-white/10"
            />
          </label>

          <div className="grid grid-cols-2 gap-3">
            <label className="block text-xs text-neutral-400">
              Ratio (numerator)
              <input
                type="number"
                min="0.0001"
                step="any"
                value={numerator}
                onChange={(e) => setNumerator(e.target.value)}
                className="mt-1 w-full rounded-lg px-3 py-2 text-sm text-white bg-white/[0.04] border border-white/10"
              />
            </label>
            <label className="block text-xs text-neutral-400">
              For (denominator)
              <input
                type="number"
                min="0.0001"
                step="any"
                value={denominator}
                onChange={(e) => setDenominator(e.target.value)}
                className="mt-1 w-full rounded-lg px-3 py-2 text-sm text-white bg-white/[0.04] border border-white/10"
              />
            </label>
          </div>

          <p className="text-[11px] text-neutral-500">
            Example: 4-for-1 forward split → numerator 4, denominator 1. Reverse 1-for-10 → numerator 1, denominator 10.
            All transactions before the effective time are adjusted; import fingerprints stay unchanged for re-import dedup.
          </p>

          <label className="block text-xs text-neutral-400">
            Note (optional)
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="mt-1 w-full rounded-lg px-3 py-2 text-sm text-white bg-white/[0.04] border border-white/10"
            />
          </label>

          {preview && (
            <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
              <p className="text-xs text-white font-medium mb-2">
                Preview: {preview.ratio_label} · {preview.affected_count} transaction(s)
              </p>
              <div className="space-y-2 max-h-40 overflow-y-auto">
                {preview.transactions.map((row) => (
                  <div key={row.transaction_id} className="text-[11px] text-neutral-400 flex justify-between gap-2">
                    <span>#{row.transaction_id}</span>
                    <span className="text-neutral-300 tabular-nums">
                      {row.quantity_before} @ {row.price_before.toFixed(2)}
                      {' → '}
                      {row.quantity_after} @ {row.price_after.toFixed(2)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="px-5 py-4 border-t border-white/[0.06] flex justify-end gap-2">
          <button type="button" onClick={onClose} className="px-3 py-2 text-xs text-neutral-400 hover:text-white">
            Cancel
          </button>
          <button
            type="button"
            onClick={() => void handlePreview()}
            disabled={loading || applying}
            className="px-3 py-2 text-xs rounded-lg border border-white/10 text-white hover:bg-white/5 disabled:opacity-50"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin inline" /> : 'Preview'}
          </button>
          <button
            type="button"
            onClick={() => void handleApply()}
            disabled={applying || loading}
            className="px-3 py-2 text-xs rounded-lg bg-emerald-600 text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            {applying ? 'Applying…' : 'Apply split'}
          </button>
        </div>
      </div>
    </div>
  );
};

export default StockSplitModal;
