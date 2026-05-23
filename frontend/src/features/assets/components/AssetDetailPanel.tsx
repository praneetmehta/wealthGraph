import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Trash2, TrendingUp, TrendingDown, Loader2, Plus, Pencil, Check } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useAssets, useTransactions } from '../hooks/useAssets';
import type { Asset } from '@app-types/asset';
import corporateActionService from '../services/corporateActionService';
import TransactionEditModal from './TransactionEditModal';
import {
  FlowCurrency, FlowPercent, FlowSignedCurrency,
} from '@components/shared/FlowNumber';
import PrivateAmount from '@components/shared/PrivateAmount';
import usePrivacyModeStore from '@store/usePrivacyModeStore';
import { formatPlainNumber, PRIVACY_MASK } from '@/utils/privacyDisplay';
import { formatTransactionType } from '../utils/transactionLabels';
import { getModuleColor, getModuleLabel, MANUAL_ALLOCATION_CATEGORIES, QUANTITY_TICKER_MODULE_TYPES, resolveAllocationCategory } from '@/constants/assetTaxonomy';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import {
  areCurrentValuesInDisplayCurrency,
  resolveAssetLiveCurrency,
} from '@features/analytics/utils/displayCurrencyConsistency';
import {
  resolveAssetYahooFinanceUrl,
} from '../utils/yahooFinance';

interface AssetDetailPanelProps {
  assetId: number | null;
  onClose: () => void;
  onAddTransaction?: (asset: Asset) => void;
}

const SPRING = { type: 'spring', damping: 28, stiffness: 220 } as const;

const fmtDate = (ts: string) =>
  new Date(ts).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });

export const AssetDetailContent: React.FC<AssetDetailPanelProps> = ({ assetId, onClose, onAddTransaction }) => {
  const queryClient = useQueryClient();
  const { assetsWithValues, currentValues, isDeletingTransaction, deleteTransaction, deleteAsset, isDeleting, updateAsset, isUpdatingAsset, updateTransaction, isUpdatingTransaction, updateManualCurrentValue, isUpdatingManualCurrentValue, moduleMeta, isValuesLoading } = useAssets();
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);
  const valuesReady = areCurrentValuesInDisplayCurrency(currentValues, displayCurrency);
  const { data: transactions, isLoading: txLoading } = useTransactions(assetId ?? undefined);
  const [editingTxId, setEditingTxId] = React.useState<number | null>(null);
  const [manualValueDraft, setManualValueDraft] = React.useState('');
  const [editingManualValue, setEditingManualValue] = React.useState(false);
  const [editingName, setEditingName] = React.useState(false);
  const [nameDraft, setNameDraft] = React.useState('');
  const nameInputRef = React.useRef<HTMLInputElement>(null);

  const { data: splitHistory } = useQuery({
    queryKey: ['corporate-actions', assetId],
    queryFn: () => corporateActionService.listSplits(assetId!),
    enabled: assetId != null,
  });

  const asset       = assetsWithValues.find(a => a.id === assetId);
  const live        = asset?.live;
  const metadata    = asset?.asset_metadata ?? {};
  const isPositive  = (live?.gain_pct ?? 0) >= 0;
  const accent      = getModuleColor(asset?.module_type ?? '', moduleMeta);

  React.useEffect(() => {
    setEditingName(false);
    setNameDraft(asset?.friendly_name ?? '');
  }, [assetId, asset?.friendly_name]);

  React.useEffect(() => {
    if (editingName) nameInputRef.current?.focus();
  }, [editingName]);

  const identifier = (() => {
    if (asset?.module_type === 'mutual_fund') {
      const code = String(metadata.scheme_code ?? metadata.ticker ?? '').trim();
      return code || null;
    }
    if (QUANTITY_TICKER_MODULE_TYPES.has(asset?.module_type ?? '')) {
      return String(metadata.ticker ?? '').toUpperCase();
    }
    if (asset?.module_type === 'crypto') return String(metadata.coin_id ?? '');
    return null;
  })();
  const yahooUrl = asset
    ? resolveAssetYahooFinanceUrl(asset.module_type, metadata)
    : null;

  const handleDeleteTransaction = (txId: number) => {
    if (!assetId) return;
    if (window.confirm('Delete this transaction? The position will be recalculated.')) {
      deleteTransaction({ assetId, txId });
    }
  };

  if (!asset) return null;

  const { displayCurrency: displayCur, showNative } = resolveAssetLiveCurrency(
    live,
    asset.currency,
    displayCurrency,
    valuesReady,
  );
  const rowReady = valuesReady && !!live;
  const quantity = metadata.quantity != null ? Number(metadata.quantity) : null;
  const unitPriceLabel = asset.module_type === 'mutual_fund'
    ? 'Current NAV'
    : (QUANTITY_TICKER_MODULE_TYPES.has(asset.module_type) || asset.module_type === 'crypto')
      ? 'Market Price'
      : null;
  const currentUnitPrice = (() => {
    if (!rowReady || !live) return null;
    if (live.unit_price != null && live.unit_price > 0) return live.unit_price;
    if (quantity != null && quantity > 0 && live.native_current_value > 0) {
      return live.native_current_value / quantity;
    }
    return null;
  })();

  const canAddTransaction = !!onAddTransaction;

  const startEditingName = () => {
    setNameDraft(asset.friendly_name);
    setEditingName(true);
  };

  const cancelEditingName = () => {
    setNameDraft(asset.friendly_name);
    setEditingName(false);
  };

  const saveDisplayName = async () => {
    if (!assetId) return;
    const trimmed = nameDraft.trim();
    if (!trimmed) {
      cancelEditingName();
      return;
    }
    if (trimmed === asset.friendly_name) {
      setEditingName(false);
      return;
    }
    await updateAsset({ assetId, friendly_name: trimmed });
    setEditingName(false);
  };

  const handleDeleteAsset = () => {
    if (!assetId) return;
    if (!window.confirm(`Delete "${asset.friendly_name}" and all its transactions? This cannot be undone.`)) {
      return;
    }
    void deleteAsset(assetId).then(() => onClose());
  };

  const refreshAfterSplit = () => {
    void queryClient.invalidateQueries({ queryKey: ['assets'] });
    void queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
    void queryClient.invalidateQueries({ queryKey: ['analytics'] });
    void queryClient.invalidateQueries({ queryKey: ['transactions', assetId] });
    void queryClient.invalidateQueries({ queryKey: ['corporate-actions', assetId] });
    void queryClient.invalidateQueries({ queryKey: ['snapshots'] });
  };

  return (
    <div className="flex flex-col flex-1 min-h-0 overflow-hidden">

      {/* Header */}
      <div className="flex items-start justify-between px-5 pt-5 pb-4 border-b shrink-0"
           style={{ borderColor: 'var(--glass-border)' }}>
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-10 h-10 rounded-full flex items-center justify-center text-sm font-bold shrink-0"
               style={{ backgroundColor: `${accent}22`, color: accent }}>
            {asset.friendly_name.charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5 flex-wrap min-w-0">
              {editingName ? (
                <form
                  className="flex items-center gap-1.5 min-w-0 flex-1"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void saveDisplayName();
                  }}
                >
                  <input
                    ref={nameInputRef}
                    value={nameDraft}
                    onChange={(e) => setNameDraft(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Escape') cancelEditingName();
                    }}
                    maxLength={120}
                    disabled={isUpdatingAsset}
                    className="min-w-0 flex-1 text-sm font-semibold px-2 py-1 rounded-lg outline-none"
                    style={{
                      color: 'var(--text-primary)',
                      backgroundColor: 'var(--bg-input)',
                      border: '1px solid var(--glass-border)',
                    }}
                    aria-label="Display name"
                  />
                  <button
                    type="submit"
                    disabled={isUpdatingAsset || !nameDraft.trim()}
                    className="p-1.5 rounded-lg transition-colors hover:bg-white/5 disabled:opacity-40"
                    style={{ color: 'var(--color-gain)' }}
                    aria-label="Save display name"
                  >
                    {isUpdatingAsset ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}
                  </button>
                  <button
                    type="button"
                    onClick={cancelEditingName}
                    disabled={isUpdatingAsset}
                    className="p-1.5 rounded-lg transition-colors hover:bg-white/5 disabled:opacity-40"
                    style={{ color: 'var(--text-dimmed)' }}
                    aria-label="Cancel rename"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </form>
              ) : (
                <>
                  <h2 className="text-sm font-semibold truncate" style={{ color: 'var(--text-primary)' }}>
                    {asset.friendly_name}
                  </h2>
                  <button
                    type="button"
                    onClick={startEditingName}
                    className="p-1 rounded-md transition-colors hover:bg-white/5 shrink-0"
                    style={{ color: 'var(--text-dimmed)' }}
                    aria-label="Rename asset"
                    title="Rename display name"
                  >
                    <Pencil className="w-3 h-3" />
                  </button>
                </>
              )}
              {identifier && !editingName && (
                yahooUrl ? (
                  <a
                    href={yahooUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    title={`Open ${identifier} on Yahoo Finance`}
                    className="text-[10px] font-bold px-1.5 py-0.5 rounded uppercase tracking-wider shrink-0 hover:underline"
                    style={{ backgroundColor: `${accent}22`, color: accent }}
                    onClick={(e) => e.stopPropagation()}
                  >
                    {identifier}
                  </a>
                ) : (
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded uppercase tracking-wider shrink-0"
                        style={{ backgroundColor: `${accent}22`, color: accent }}>
                    {identifier}
                  </span>
                )
              )}
            </div>
            <p className="text-[11px] mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
              {asset.module_type === 'manual' ? (
                <>
                  {getModuleLabel(asset.module_type, moduleMeta)}
                  {' · tracked as '}
                  {getModuleLabel(resolveAllocationCategory(asset.module_type, metadata), moduleMeta)}
                </>
              ) : (
                getModuleLabel(asset.module_type, moduleMeta)
              )}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0 ml-3">
          <button
            type="button"
            onClick={handleDeleteAsset}
            disabled={isDeleting}
            className="p-2 rounded-lg transition-colors hover:bg-red-500/10 disabled:opacity-40"
            style={{ color: 'var(--text-dimmed)' }}
            title="Delete asset and all transactions"
          >
            {isDeleting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
          </button>
          <button onClick={onClose}
                  className="p-2 rounded-lg transition-colors hover:bg-white/5"
                  style={{ color: 'var(--text-dimmed)' }}>
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Summary — stays visible while transactions scroll */}
      <div className="shrink-0">
        {/* Value & P&L */}
        <div className="px-5 py-4 border-b" style={{ borderColor: 'var(--glass-border)' }}>
          <p className="text-[10px] uppercase tracking-widest mb-1.5" style={{ color: 'var(--text-dimmed)' }}>
            Current Value
          </p>
          {rowReady ? (
            <>
              <p className="text-3xl font-bold mb-2" style={{ color: 'var(--text-primary)' }}>
                <FlowCurrency value={live.current_value} currency={displayCur} maximumFractionDigits={2} />
              </p>
              {showNative && (
                <p className="text-xs mb-2" style={{ color: 'var(--text-dimmed)' }}>
                  <FlowCurrency value={live.native_current_value} currency={asset.currency} maximumFractionDigits={2} />
                </p>
              )}
              <div className="flex items-center gap-2.5">
                <span className="inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-1 rounded-full"
                      style={{
                        backgroundColor: isPositive ? 'var(--chip-pos-bg)' : 'var(--chip-neg-bg)',
                        color:           isPositive ? 'var(--chip-pos-text)' : 'var(--chip-neg-text)',
                        border: `1px solid ${isPositive ? 'var(--chip-pos-border)' : 'var(--chip-neg-border)'}`,
                      }}>
                  {isPositive ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                  <FlowPercent value={live.gain_pct} maximumFractionDigits={2} />
                </span>
                <span className="text-sm font-medium"
                      style={{ color: live.gain >= 0 ? 'var(--color-gain)' : 'var(--color-loss)' }}>
                  <FlowSignedCurrency value={live.gain} currency={displayCur} maximumFractionDigits={2} />
                </span>
              </div>
            </>
          ) : isValuesLoading || !valuesReady ? (
            <div className="flex items-center gap-2 py-2" style={{ color: 'var(--text-dimmed)' }}>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span className="text-sm">Updating values…</span>
            </div>
          ) : (
            <p className="text-2xl font-bold" style={{ color: 'var(--text-secondary)' }}>—</p>
          )}
        </div>

        {/* Position */}
        {(metadata.quantity != null || metadata.buy_price != null || metadata.purchase_value != null || live) && (
          <div className="px-5 py-4 border-b" style={{ borderColor: 'var(--glass-border)' }}>
            <p className="text-[10px] uppercase tracking-widest mb-3" style={{ color: 'var(--text-dimmed)' }}>
              Position
            </p>
            <div className="space-y-2.5">
              {asset.module_type === 'manual' && (
                <div className="flex justify-between items-center gap-3">
                  <span className="text-xs shrink-0" style={{ color: 'var(--text-secondary)' }}>Track as</span>
                  <select
                    value={resolveAllocationCategory(asset.module_type, metadata)}
                    disabled={isUpdatingAsset || assetId == null}
                    onChange={(e) => {
                      if (assetId == null) return;
                      void updateAsset({ assetId, category: e.target.value });
                    }}
                    className="max-w-[60%] px-2 py-1 rounded-lg text-xs bg-neutral-950 border border-white/10 text-white"
                  >
                    {MANUAL_ALLOCATION_CATEGORIES.map((category) => (
                      <option key={category} value={category}>
                        {getModuleLabel(category, moduleMeta)}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              {asset.module_type === 'manual' && metadata.purchase_value != null && (
                <div className="flex justify-between items-center">
                  <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>Purchase value</span>
                  <span className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
                    <FlowCurrency value={Number(metadata.purchase_value)} currency={asset.currency} maximumFractionDigits={2} />
                  </span>
                </div>
              )}
              {asset.module_type === 'manual' && (
                <div className="flex justify-between items-center gap-3">
                  <span className="text-xs shrink-0" style={{ color: 'var(--text-secondary)' }}>Current value</span>
                  {editingManualValue ? (
                    <div className="flex items-center gap-1.5 min-w-0">
                      <input
                        type="number"
                        step="any"
                        min="0"
                        value={manualValueDraft}
                        onChange={(e) => setManualValueDraft(e.target.value)}
                        className="w-28 px-2 py-1 rounded-lg text-xs bg-neutral-950 border border-white/10 text-white"
                      />
                      <button
                        type="button"
                        disabled={isUpdatingManualCurrentValue}
                        onClick={() => {
                          const next = Number.parseFloat(manualValueDraft);
                          if (!Number.isFinite(next) || next < 0 || assetId == null) return;
                          void updateManualCurrentValue({ assetId, body: { value: next, currency: asset.currency } })
                            .then(() => setEditingManualValue(false));
                        }}
                        className="p-1 rounded hover:bg-white/10 text-emerald-400"
                      >
                        {isUpdatingManualCurrentValue ? <Loader2 className="w-3 h-3 animate-spin" /> : <Check className="w-3 h-3" />}
                      </button>
                      <button type="button" onClick={() => setEditingManualValue(false)} className="p-1 rounded hover:bg-white/10 text-neutral-400">
                        <X className="w-3 h-3" />
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => {
                        setManualValueDraft(String(metadata.value ?? live?.native_current_value ?? ''));
                        setEditingManualValue(true);
                      }}
                      className="inline-flex items-center gap-1 text-xs font-semibold hover:opacity-80"
                      style={{ color: 'var(--text-primary)' }}
                    >
                      <FlowCurrency value={Number(metadata.value ?? live?.native_current_value ?? 0)} currency={asset.currency} maximumFractionDigits={2} />
                      <Pencil className="w-3 h-3 opacity-60" />
                    </button>
                  )}
                </div>
              )}
              {metadata.quantity != null && (
                <div className="flex justify-between items-center">
                  <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>Quantity</span>
                  <span className="text-xs font-semibold tabular" style={{ color: 'var(--text-primary)' }}>
                    {privacyMode
                      ? PRIVACY_MASK
                      : formatPlainNumber(Number(metadata.quantity), { maximumFractionDigits: 4 })}
                  </span>
                </div>
              )}
              {metadata.buy_price != null && Number(metadata.buy_price) > 0 && (
                <div className="flex justify-between items-center">
                  <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>Avg Cost</span>
                  <span className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
                    <FlowCurrency value={Number(metadata.buy_price)} currency={asset.currency} maximumFractionDigits={4} />
                  </span>
                </div>
              )}
              {currentUnitPrice != null && unitPriceLabel && (
                <div className="flex justify-between items-center">
                  <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>{unitPriceLabel}</span>
                  <span className="text-xs font-semibold tabular" style={{ color: 'var(--text-primary)' }}>
                    <FlowCurrency value={currentUnitPrice} currency={asset.currency} maximumFractionDigits={4} />
                  </span>
                </div>
              )}
              {rowReady && (
                <div className="flex justify-between items-center">
                  <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>Total Invested</span>
                  <span className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
                    <FlowCurrency value={live.invested_amount} currency={displayCur} maximumFractionDigits={2} />
                  </span>
                </div>
              )}
            </div>
          </div>
        )}

      </div>

      {/* Transactions — fills remaining height and scrolls */}
      <div className="flex flex-col flex-1 min-h-0 px-5 pt-4 pb-5 border-t" style={{ borderColor: 'var(--glass-border)' }}>
        <div className="flex items-center justify-between mb-3 gap-3 shrink-0">
          <p className="text-[10px] uppercase tracking-widest" style={{ color: 'var(--text-dimmed)' }}>
            Transactions
            {!txLoading && transactions?.length ? (
              <span className="ml-1.5 normal-case tracking-normal tabular-nums" style={{ color: 'var(--text-secondary)' }}>
                ({transactions.length})
              </span>
            ) : null}
          </p>
          <div className="flex items-center gap-2 shrink-0">
            {canAddTransaction && (
            <button
              type="button"
              onClick={() => onAddTransaction(asset)}
              className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-1 rounded-full transition-opacity hover:opacity-80 shrink-0"
              style={{ backgroundColor: `${accent}18`, color: accent, border: `1px solid ${accent}35` }}
            >
              <Plus className="w-3 h-3" />
              Add Transaction
            </button>
            )}
          </div>
        </div>

        {!!splitHistory?.length && (
          <div className="mb-3 rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2 shrink-0">
            <p className="text-[10px] uppercase tracking-wide text-neutral-500 mb-1.5">Applied splits</p>
            <div className="space-y-1.5">
              {splitHistory.filter((s) => !s.undone_at).slice(0, 4).map((split) => (
                <div key={split.id} className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="text-neutral-300">
                    {split.ratio_label} · {new Date(split.effective_at).toLocaleDateString()}
                    <span className="text-neutral-500 ml-1">({split.source})</span>
                  </span>
                  <button
                    type="button"
                    className="text-amber-400/90 hover:text-amber-300"
                    onClick={() => void corporateActionService.undoSplit(split.id).then(refreshAfterSplit)}
                  >
                    Undo
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex-1 min-h-0 overflow-y-auto overscroll-y-contain -mx-1 px-1">
          {txLoading ? (
            <div className="flex items-center gap-2 py-4" style={{ color: 'var(--text-dimmed)' }}>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span className="text-xs">Loading…</span>
            </div>
          ) : !transactions?.length ? (
            <p className="text-xs py-3" style={{ color: 'var(--text-dimmed)' }}>
              No transactions recorded.
            </p>
          ) : (
            <div>
              {[...transactions].reverse().map((tx, i, arr) => {
                const isBuy = tx.transaction_type === 'buy';
                const txLabel = formatTransactionType(tx.transaction_type, asset.module_type);
                const total = tx.quantity * tx.price_per_unit;
                return (
                  <div key={tx.id}
                       className={`group flex items-center justify-between py-3 ${i < arr.length - 1 ? 'border-b' : ''}`}
                       style={{ borderColor: 'var(--glass-border)' }}>
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className="text-[10px] font-bold px-1.5 py-0.5 rounded uppercase tracking-wide shrink-0"
                            style={{
                              backgroundColor: isBuy ? 'rgba(100,175,135,0.12)' : 'rgba(195,120,110,0.12)',
                              color: isBuy ? 'var(--color-gain)' : 'var(--color-loss)',
                            }}>
                        {txLabel}
                      </span>
                      <div className="min-w-0">
                        <p className="text-xs font-medium truncate" style={{ color: 'var(--text-primary)' }}>
                          <PrivateAmount value={tx.quantity} /> @ <FlowCurrency value={tx.price_per_unit} currency={tx.currency} maximumFractionDigits={2} />
                        </p>
                        <p className="text-[10px] mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
                          {fmtDate(tx.timestamp)}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0 ml-2">
                      <div className="text-right">
                        <p className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
                          <FlowCurrency value={total} currency={tx.currency} maximumFractionDigits={2} />
                        </p>
                        {tx.realised_pnl != null && (
                          <p className="text-[10px] mt-0.5"
                             style={{ color: tx.realised_pnl >= 0 ? 'var(--color-gain)' : 'var(--color-loss)' }}>
                            <FlowSignedCurrency value={tx.realised_pnl} currency={tx.currency} maximumFractionDigits={2} />
                          </p>
                        )}
                      </div>
                      <button
                        onClick={() => setEditingTxId(tx.id)}
                        className="opacity-0 group-hover:opacity-100 p-1 rounded transition-all hover:bg-white/10 disabled:opacity-30"
                        style={{ color: 'var(--text-dimmed)' }}
                        title="Edit transaction"
                      >
                        <Pencil className="w-3 h-3" />
                      </button>
                      <button
                        onClick={() => handleDeleteTransaction(tx.id)}
                        disabled={isDeletingTransaction}
                        className="opacity-0 group-hover:opacity-100 p-1 rounded transition-all hover:bg-red-500/10 disabled:opacity-30"
                        style={{ color: 'var(--text-dimmed)' }}
                        title="Delete transaction"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {editingTxId != null && asset && transactions && (
        <TransactionEditModal
          transaction={transactions.find((tx) => tx.id === editingTxId)!}
          moduleType={asset.module_type}
          isSaving={isUpdatingTransaction}
          onClose={() => setEditingTxId(null)}
          onSave={async (body) => {
            if (assetId == null) return;
            await updateTransaction({ assetId, txId: editingTxId, body });
            setEditingTxId(null);
          }}
        />
      )}

    </div>
  );
};

const AssetDetailPanel: React.FC<AssetDetailPanelProps> = ({ assetId, onClose, onAddTransaction }) => {
  return (
    <AnimatePresence>
      {assetId !== null && (
        <>
          {/* Backdrop — mobile only */}
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            onClick={onClose}
            className="lg:hidden fixed inset-0 bg-black/50 z-40"
            style={{ backdropFilter: 'blur(4px)', WebkitBackdropFilter: 'blur(4px)' }}
          />

          {/* Mobile — full-screen bottom sheet */}
          <motion.div
            initial={{ y: '100%' }} animate={{ y: 0 }} exit={{ y: '100%' }}
            transition={SPRING}
            className="lg:hidden fixed inset-x-0 bottom-0 z-50 rounded-t-2xl overflow-hidden flex flex-col shadow-2xl min-h-0"
            style={{ top: '6vh', backgroundColor: 'var(--bg-surface)' }}
          >
            <AssetDetailContent assetId={assetId} onClose={onClose} onAddTransaction={onAddTransaction} />
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
};

export default AssetDetailPanel;
