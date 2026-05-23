import React, { useState, useEffect, useRef } from 'react';
import { useAssets } from '../hooks/useAssets';
import assetService from '../services/assetService';
import {
  X, Loader2, TrendingUp, TrendingDown, Wallet, Coins, Building2, Banknote,
  ChevronLeft, CheckCircle2, Sparkles, Tag, Gem, BarChart2, Landmark,
} from 'lucide-react';
import type { Asset, AssetModuleInfo, AssetTypesResponse } from '@app-types/asset';
import { CLASS_GROUP_COLORS, QUANTITY_TICKER_MODULE_TYPES } from '@/constants/assetTaxonomy';
import { motion, AnimatePresence } from 'framer-motion';
import { parseAssetMetadata, toTransactionPayload, validateAssetForm } from '../utils/assetFormValidation';
import {
  getSubmitLabel,
  getTransactionFieldLabel,
  getTransactionTypeLabels,
  supportsSellOnExisting,
  usesBalanceStyleTransactions,
  usesCurrentValueTransactions,
  getCashCurrentBalance,
  findCashAssetByAccountName,
  type TransactionType,
} from '../utils/transactionLabels';

/* ── Module visual config ─────────────────────────────── */
const MODULE_VISUALS: Record<string, {
  icon: React.ElementType;
  color: string;
  label: string;
  description: string;
}> = {
  stock:       { icon: TrendingUp,   color: '#52c07a', label: 'Stocks',          description: 'Publicly traded equities' },
  etf:         { icon: BarChart2,    color: '#34d399', label: 'ETFs',            description: 'Exchange-traded fund positions' },
  mutual_fund: { icon: Landmark,     color: '#2dd4bf', label: 'Mutual Funds',    description: 'Mutual fund and index fund holdings' },
  crypto:      { icon: Coins,        color: '#a87ec8', label: 'Crypto',          description: 'Digital asset positions' },
  commodities: { icon: Gem,          color: '#d4af37', label: 'Commodities',     description: 'Gold, silver, and commodity ETFs or futures' },
  cash:        { icon: Banknote,     color: '#5bc0de', label: 'Cash & Deposits', description: 'Bank accounts and currency holdings' },
  real_estate: { icon: Building2,    color: '#e8a838', label: 'Real Estate',     description: 'Property, land, and home equity' },
  manual:      { icon: Wallet,       color: '#94a3b8', label: 'Other',           description: 'Collectibles and custom assets' },
  liability:   { icon: TrendingDown, color: '#c87878', label: 'Liabilities',     description: 'Loans, mortgages, and debts' },
};

function moduleVisual(type: string, info?: AssetModuleInfo) {
  const fallback = MODULE_VISUALS[type];
  return {
    icon: fallback?.icon ?? Wallet,
    color: info?.color ?? fallback?.color ?? '#6b7280',
    label: info?.label ?? fallback?.label ?? type,
    description: info?.description ?? fallback?.description ?? '',
  };
}

/* Modules whose asset-group identifier is a machine code needing name resolution */
const NAME_RESOLVE_TYPES = new Set([...QUANTITY_TICKER_MODULE_TYPES, 'crypto']);

/* ── Shared input style ───────────────────────────────── */
const inputCls = "w-full px-3 py-2.5 sm:px-4 sm:py-3 rounded-xl text-sm outline-none focus:ring-1 focus:ring-white/20 transition-colors placeholder:text-neutral-600";
const inputStyle: React.CSSProperties = {
  backgroundColor: 'var(--bg-input)',
  border: '1px solid var(--glass-border)',
  color: 'var(--text-primary)',
};

interface SchemaField {
  field: string;
  type: string;
  label: string;
  group?: 'asset' | 'transaction';
  options?: Array<{ value: string; label: string }>;
}

interface AssetFormProps {
  assetTypes: AssetTypesResponse['modules'];
  taxonomy: AssetTypesResponse['taxonomy'];
  onClose: () => void;
  /** When set, opens directly on step 2 with asset fields locked to this position. */
  prefillAsset?: Asset | null;
}

/* ── Component ────────────────────────────────────────── */
const AssetForm: React.FC<AssetFormProps> = ({ assetTypes, taxonomy, onClose, prefillAsset = null }) => {
  const { assets, createAsset, recordTransaction, updateCashCurrentValue, isCreating, isRecordingTransaction, isUpdatingCashCurrentValue } = useAssets();
  const isAddingToExisting = !!prefillAsset;
  const isSubmitting = isCreating || isRecordingTransaction || isUpdatingCashCurrentValue;
  const [step, setStep]           = useState<1 | 2>(isAddingToExisting ? 2 : 1);
  const [selectedType, setSelectedType] = useState(prefillAsset?.module_type ?? '');
  const [transactionType, setTransactionType] = useState<TransactionType>('buy');
  const [metadata, setMetadata]   = useState<Record<string, string>>({});
  const [currency, setCurrency]   = useState('USD');
  const [nativeCurrency, setNativeCurrency] = useState<string | null>(
    prefillAsset?.currency ?? null,
  );
  const [note, setNote]           = useState('');
  const [tradeDate, setTradeDate] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  /* Name resolution state */
  const [resolvedName, setResolvedName]     = useState<string | null>(prefillAsset?.friendly_name ?? null);
  const [isResolvingName, setIsResolvingName] = useState(false);
  const resolveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const moduleInfo   = selectedType ? assetTypes[selectedType] : null;
  const schemaFields: SchemaField[] = (moduleInfo?.schema ?? []) as SchemaField[];
  const assetFields  = schemaFields.filter(f => f.group === 'asset' || !f.group);
  const txFields     = schemaFields.filter(f => f.group === 'transaction');
  const visibleTxFields = React.useMemo(() => {
    if (isAddingToExisting && selectedType === 'manual') {
      return txFields.filter((field) => field.field === 'value');
    }
    return txFields;
  }, [txFields, isAddingToExisting, selectedType]);
  const typeLabels   = getTransactionTypeLabels(selectedType);
  const canPickSell  = isAddingToExisting && supportsSellOnExisting(selectedType);
  const usesCashCurrentValue = usesCurrentValueTransactions(selectedType);
  const matchedCashAsset = usesCashCurrentValue && !isAddingToExisting
    ? findCashAssetByAccountName(assets, metadata.name ?? '')
    : undefined;
  const cashTargetAsset = prefillAsset ?? matchedCashAsset ?? null;
  const isCashBalanceUpdate = usesCashCurrentValue && !!cashTargetAsset;
  const cashCurrentBalance = cashTargetAsset
    ? getCashCurrentBalance(cashTargetAsset.asset_metadata)
    : undefined;

  useEffect(() => {
    if (!prefillAsset) {
      setStep(1);
      setSelectedType('');
      setCurrency('USD');
      setNativeCurrency(null);
      setMetadata({});
      setNote('');
      setTradeDate('');
      setResolvedName(null);
      setFieldErrors({});
      setTransactionType('buy');
      return;
    }

    const schema: SchemaField[] = (assetTypes[prefillAsset.module_type]?.schema ?? []) as SchemaField[];
    const assetFieldNames = schema
      .filter(f => f.group === 'asset' || !f.group)
      .map(f => f.field);
    const prefilledMeta: Record<string, string> = {};
    for (const field of assetFieldNames) {
      const val = prefillAsset.asset_metadata?.[field];
      if (val != null && val !== '') prefilledMeta[field] = String(val);
    }
    if (prefillAsset.module_type === 'cash') {
      prefilledMeta.balance = String(getCashCurrentBalance(prefillAsset.asset_metadata));
    }

    setStep(2);
    setSelectedType(prefillAsset.module_type);
    setCurrency('USD');
    setNativeCurrency(prefillAsset.currency);
    setMetadata(prefilledMeta);
    setNote('');
    setResolvedName(prefillAsset.friendly_name);
    setFieldErrors({});
    setTransactionType('buy');
  }, [prefillAsset, assetTypes]);

  useEffect(() => { if (!isAddingToExisting) { setMetadata({}); setResolvedName(null); setNativeCurrency(null); } }, [selectedType, isAddingToExisting]);

  useEffect(() => {
    if (!usesCashCurrentValue || isAddingToExisting || !matchedCashAsset) return;
    const current = String(getCashCurrentBalance(matchedCashAsset.asset_metadata));
    setMetadata((prev) => ({ ...prev, balance: current }));
  }, [matchedCashAsset?.id, usesCashCurrentValue, isAddingToExisting]);

  const usesNativeQuote = NAME_RESOLVE_TYPES.has(selectedType);
  const purchaseCurrencyLabel = usesNativeQuote ? 'Paid in' : 'Currency';

  const handleSelectType = (type: string) => {
    setSelectedType(type);
    setStep(2);
    setFieldErrors({});
    setTransactionType('buy');
  };
  const handleBack       = () => { setStep(1); setSelectedType(''); setFieldErrors({}); setTransactionType('buy'); };

  /* Debounced name resolver — only for stock/crypto */
  const handleMetadataChange = (field: string, value: string) => {
    if (isAddingToExisting && assetFields.some(f => f.field === field)) return;

    const next = { ...metadata, [field]: value };
    setMetadata(next);
    setFieldErrors(prev => {
      if (!prev[field]) return prev;
      const nextErrors = { ...prev };
      delete nextErrors[field];
      return nextErrors;
    });

    if (!NAME_RESOLVE_TYPES.has(selectedType)) return;
    const isAssetField = assetFields.some(f => f.field === field);
    if (!isAssetField) return;

    setResolvedName(null);
    if (resolveTimer.current) clearTimeout(resolveTimer.current);
    if (!value.trim()) return;

    resolveTimer.current = setTimeout(async () => {
      setIsResolvingName(true);
      try {
        const [name, native] = await Promise.all([
          assetService.resolveName(selectedType, next),
          assetService.resolveNativeCurrency(selectedType, next),
        ]);
        setResolvedName(name || null);
        setNativeCurrency(native || null);
      } catch { /* ignore */ }
      finally { setIsResolvingName(false); }
    }, 650);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedType) return;

    const errors = validateAssetForm({
      schemaFields: isAddingToExisting && selectedType === 'manual'
        ? [...assetFields, ...visibleTxFields]
        : schemaFields,
      metadata,
      currency,
      isAddingToExisting,
      moduleType: selectedType,
      transactionType,
      currentBalance: cashCurrentBalance,
    });
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }
    setFieldErrors({});

    const parsedMeta = parseAssetMetadata(schemaFields, metadata);
    const currencyCode = currency.trim().toUpperCase();
    const noteText = note.trim() || undefined;
    const tradeDateText = tradeDate.trim() || undefined;

    try {
      if (usesCashCurrentValue) {
        const newValue = Number(parsedMeta.balance);
        if (cashTargetAsset) {
          await updateCashCurrentValue({
            assetId: cashTargetAsset.id,
            body: {
              balance: newValue,
              currency: currencyCode,
              note: noteText,
              trade_date: tradeDateText,
            },
          });
        } else {
          await createAsset({
            module_type: selectedType,
            currency: currencyCode,
            metadata: parsedMeta,
            note: noteText,
            trade_date: tradeDateText,
          });
        }
      } else if (isAddingToExisting && prefillAsset) {
        const useRecordApi =
          transactionType === 'sell'
          || usesBalanceStyleTransactions(prefillAsset.module_type);

        if (useRecordApi) {
          const { quantity, price_per_unit } = toTransactionPayload(selectedType, parsedMeta);
          await recordTransaction({
            assetId: prefillAsset.id,
            body: {
              transaction_type: transactionType,
              quantity,
              price_per_unit,
              currency: currencyCode,
              note: noteText,
              trade_date: tradeDateText,
            },
          });
        } else {
          await createAsset({
            module_type: selectedType,
            currency: currencyCode,
            metadata: parsedMeta,
            note: noteText,
            trade_date: tradeDateText,
          });
        }
      } else {
        await createAsset({
          module_type: selectedType,
          currency: currencyCode,
          metadata: parsedMeta,
          note: noteText,
          trade_date: tradeDateText,
        });
      }
      setMetadata({}); setNote(''); setTradeDate(''); setCurrency('USD'); setNativeCurrency(null); setFieldErrors({}); setTransactionType('buy');
      onClose();
    } catch { /* handled by hook toast */ }
  };

  const fieldErrorStyle = (field: string): React.CSSProperties => (
    fieldErrors[field]
      ? { ...inputStyle, borderColor: 'var(--color-loss)' }
      : inputStyle
  );

  const visual = selectedType ? moduleVisual(selectedType, assetTypes[selectedType]) : null;
  const sectionLabel = (label: string, color: string) => (
    <div className="flex items-center gap-2">
      <div className="h-px flex-1" style={{ backgroundColor: 'var(--glass-border)' }} />
      <span className="text-[9px] sm:text-[10px] font-bold uppercase tracking-widest px-1 shrink-0" style={{ color }}>{label}</span>
      <div className="h-px flex-1" style={{ backgroundColor: 'var(--glass-border)' }} />
    </div>
  );

  const typeCard = (type: string) => {
    const info = assetTypes[type];
    const v = moduleVisual(type, info);
    const Icon = v.icon;
    return (
      <button
        key={type}
        type="button"
        onClick={() => handleSelectType(type)}
        className="flex flex-col gap-1.5 p-3 rounded-xl text-left transition-all duration-150 active:scale-[0.98] h-full min-h-[4.5rem] sm:min-h-0"
        style={{
          backgroundColor: 'rgba(255,255,255,0.03)',
          border: '1px solid rgba(255,255,255,0.08)',
        }}
        onMouseEnter={e => {
          (e.currentTarget as HTMLElement).style.backgroundColor = `${v.color}12`;
          (e.currentTarget as HTMLElement).style.borderColor = `${v.color}45`;
        }}
        onMouseLeave={e => {
          (e.currentTarget as HTMLElement).style.backgroundColor = 'rgba(255,255,255,0.03)';
          (e.currentTarget as HTMLElement).style.borderColor = 'rgba(255,255,255,0.08)';
        }}
      >
        <div className="flex items-center gap-2 min-w-0">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
            style={{ backgroundColor: `${v.color}18` }}
          >
            <Icon className="w-4 h-4" style={{ color: v.color }} />
          </div>
          <p className="text-sm font-semibold leading-tight" style={{ color: 'var(--text-primary)' }}>{v.label}</p>
        </div>
        <p className="text-[10px] sm:text-[11px] leading-snug line-clamp-2" style={{ color: 'var(--text-dimmed)' }}>
          {v.description}
        </p>
      </button>
    );
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.18 }}
      className="fixed inset-0 z-[70] flex sm:items-center sm:justify-center sm:p-4"
      style={{ backgroundColor: 'rgba(0,0,0,0.72)', backdropFilter: 'blur(8px)', WebkitBackdropFilter: 'blur(8px)' }}
    >
      <motion.div
        initial={{ opacity: 0, y: 16, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: 10, scale: 0.97 }}
        transition={{ type: 'spring', damping: 30, stiffness: 300 }}
        className="w-full h-full sm:h-auto sm:max-w-md sm:rounded-2xl flex flex-col shadow-2xl overflow-hidden sm:max-h-[min(640px,90vh)]"
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--glass-border)',
          maxHeight: '100dvh',
          paddingTop: 'env(safe-area-inset-top)',
        }}
      >
        {/* ── Header ── */}
        <div className="flex items-center justify-between px-4 py-3 sm:px-5 sm:py-4 shrink-0"
             style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
          <div className="flex items-center gap-2 min-w-0">
            {step === 2 && !isAddingToExisting && (
              <button
                onClick={handleBack}
                className="p-1.5 rounded-lg transition-colors hover:bg-white/10 shrink-0 -ml-1"
                style={{ color: 'var(--text-dimmed)' }}
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
            )}
            <div className="min-w-0">
              <h2 className="text-sm font-semibold leading-tight" style={{ color: 'var(--text-primary)' }}>
                {isAddingToExisting ? 'Add Transaction' : step === 1 ? 'Add Transaction' : 'Details'}
              </h2>
              <p className="text-[11px] sm:text-xs mt-0.5 truncate" style={{ color: 'var(--text-dimmed)' }}>
                {isAddingToExisting
                  ? prefillAsset?.friendly_name ?? 'position'
                  : step === 1 ? 'Choose asset type' : `${visual?.label ?? selectedType}`}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl transition-colors hover:bg-white/10 shrink-0 ml-2"
            style={{ color: 'var(--text-dimmed)' }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* ── Progress bar ── */}
        <div className="flex gap-1.5 px-4 pt-2 pb-1 sm:px-5 sm:pt-3 shrink-0">
          {[1, 2].map(s => (
            <div
              key={s}
              className="h-0.5 flex-1 rounded-full transition-all duration-400"
              style={{ backgroundColor: s <= step ? (visual?.color ?? 'var(--green-primary)') : 'rgba(255,255,255,0.10)' }}
            />
          ))}
        </div>

        {/* ── Animated step content ── */}
        <div className={`flex-1 min-h-0 ${step === 1 ? 'overflow-y-auto no-scrollbar sm:overflow-visible' : 'overflow-y-auto no-scrollbar'}`}>
          <AnimatePresence mode="wait">

            {/* ── Step 1: Type cards ── */}
            {step === 1 && (
              <motion.div
                key="step1"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.16 }}
                className="min-h-full px-4 py-3 sm:p-5 flex flex-col justify-evenly gap-3 sm:gap-4 sm:min-h-0 sm:justify-start"
              >
                {taxonomy.map(group => {
                  const groupColor = CLASS_GROUP_COLORS[group.id] ?? '#6b7280';
                  const modules = group.modules.filter(type => assetTypes[type]);
                  if (!modules.length) return null;

                  const gridCols = modules.length === 1 ? 'grid-cols-1' : 'grid-cols-2';

                  return (
                    <div key={group.id} className="flex flex-col gap-2 sm:gap-2.5">
                      {sectionLabel(group.label, groupColor)}
                      <p className="text-[10px] sm:text-[11px] leading-snug line-clamp-1 px-0.5" style={{ color: 'var(--text-dimmed)' }}>
                        {group.description}
                      </p>
                      <div className={`grid ${gridCols} gap-2 sm:gap-2.5`}>
                        {modules.map(type => typeCard(type))}
                      </div>
                    </div>
                  );
                })}
              </motion.div>
            )}

            {/* ── Step 2: Transaction details ── */}
            {step === 2 && (
              <motion.div
                key="step2"
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                transition={{ duration: 0.16 }}
                className="h-full flex flex-col min-h-0"
              >
                <form onSubmit={handleSubmit} className="flex flex-col flex-1 min-h-0">
                  <div className="flex-1 min-h-0 overflow-y-auto no-scrollbar px-4 py-3 sm:p-6 space-y-3 sm:space-y-4">

                  {isAddingToExisting && prefillAsset && (
                    <div className="flex items-center gap-2 px-3 py-2 rounded-xl"
                         style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}>
                      <div className="w-7 h-7 sm:w-8 sm:h-8 rounded-lg flex items-center justify-center text-xs font-bold shrink-0"
                           style={{ backgroundColor: `${visual?.color ?? '#6b7280'}22`, color: visual?.color ?? '#6b7280' }}>
                        {prefillAsset.friendly_name.charAt(0).toUpperCase()}
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-semibold truncate" style={{ color: 'var(--text-primary)' }}>
                          {prefillAsset.friendly_name}
                        </p>
                        <p className="text-[10px] sm:text-[11px]" style={{ color: 'var(--text-dimmed)' }}>
                          {visual?.label ?? prefillAsset.module_type}
                        </p>
                      </div>
                    </div>
                  )}

                  {/* Type badge */}
                  {visual && !isAddingToExisting && (
                    <div className="flex items-center gap-2 px-3 py-2 rounded-xl"
                         style={{ backgroundColor: `${visual.color}12`, border: `1px solid ${visual.color}30` }}>
                      <visual.icon className="w-4 h-4 shrink-0" style={{ color: visual.color }} />
                      <span className="text-sm font-medium" style={{ color: visual.color }}>{visual.label}</span>
                      <span className="hidden sm:inline text-xs ml-auto truncate" style={{ color: visual.color + '99' }}>{visual.description}</span>
                    </div>
                  )}

                  {/* ── ASSET section ── */}
                  {assetFields.length > 0 && (
                    <>
                      {sectionLabel('Asset', visual?.color ?? 'var(--text-dimmed)')}
                      {assetFields.map(field => (
                        <div key={field.field} className="space-y-1.5">
                          <label className="block text-[11px] font-medium uppercase tracking-wider"
                                 style={{ color: 'var(--text-dimmed)' }}>{field.label}</label>
                          {field.type === 'select' && field.options ? (
                            <select
                              value={metadata[field.field] ?? ''}
                              onChange={e => handleMetadataChange(field.field, e.target.value)}
                              disabled={isAddingToExisting}
                              required={!isAddingToExisting}
                              aria-invalid={!!fieldErrors[field.field]}
                              className={inputCls}
                              style={{
                                ...fieldErrorStyle(field.field),
                                ...(isAddingToExisting ? { opacity: 0.7, cursor: 'not-allowed' } : {}),
                              }}
                            >
                              <option value="">Select {field.label.toLowerCase()}…</option>
                              {field.options.map((option) => (
                                <option key={option.value} value={option.value}>
                                  {option.label}
                                </option>
                              ))}
                            </select>
                          ) : (
                          <input
                            type="text"
                            value={metadata[field.field] ?? ''}
                            onChange={e => handleMetadataChange(field.field, e.target.value)}
                            placeholder={field.label}
                            readOnly={isAddingToExisting}
                            required={!isAddingToExisting}
                            aria-invalid={!!fieldErrors[field.field]}
                            className={inputCls}
                            style={{
                              ...fieldErrorStyle(field.field),
                              ...(isAddingToExisting ? { opacity: 0.7, cursor: 'not-allowed' } : {}),
                            }}
                          />
                          )}
                          {fieldErrors[field.field] && (
                            <p className="text-[11px] pl-1" style={{ color: 'var(--color-loss)' }}>
                              {fieldErrors[field.field]}
                            </p>
                          )}
                          {/* Live name preview for stock/crypto identifier fields */}
                          {NAME_RESOLVE_TYPES.has(selectedType) && (
                            <div className="h-4 flex items-center gap-1.5 pl-1">
                              {isResolvingName && (
                                <>
                                  <Loader2 className="w-3 h-3 animate-spin" style={{ color: 'var(--text-dimmed)' }} />
                                  <span className="text-[11px]" style={{ color: 'var(--text-dimmed)' }}>Resolving…</span>
                                </>
                              )}
                              {!isResolvingName && resolvedName && (
                                <AnimatePresence>
                                  <motion.div
                                    initial={{ opacity: 0, y: -4 }}
                                    animate={{ opacity: 1, y: 0 }}
                                    className="flex items-center gap-1.5"
                                  >
                                    <Sparkles className="w-3 h-3" style={{ color: visual?.color ?? '#4ade80' }} />
                                    <span className="text-[11px] font-medium" style={{ color: visual?.color ?? '#4ade80' }}>
                                      {resolvedName}
                                    </span>
                                  </motion.div>
                                </AnimatePresence>
                              )}
                            </div>
                          )}
                        </div>
                      ))}
                    </>
                  )}

                  {/* ── TRANSACTION section ── */}
                  {visibleTxFields.length > 0 && (
                    <>
                      {sectionLabel('Transaction', 'var(--text-dimmed)')}

                      {!usesCashCurrentValue && (
                      <div className="space-y-1.5">
                        <label className="block text-[11px] font-medium uppercase tracking-wider"
                               style={{ color: 'var(--text-dimmed)' }}>Type</label>
                        <div
                          className="inline-flex items-center p-1 rounded-full"
                          style={{ backgroundColor: 'var(--segment-ctrl-bg)' }}
                        >
                          {(['buy', 'sell'] as TransactionType[]).map(type => {
                            const active = transactionType === type;
                            const sellLocked = type === 'sell' && !canPickSell;
                            return (
                              <button
                                key={type}
                                type="button"
                                onClick={() => {
                                  if (sellLocked) return;
                                  setTransactionType(type);
                                  setFieldErrors({});
                                }}
                                className="relative px-3 py-1 rounded-full text-[10px] font-semibold tracking-wide transition-colors"
                                style={{
                                  color: active ? 'var(--text-primary)' : 'var(--nav-inactive-icon)',
                                  opacity: sellLocked ? 0.38 : 1,
                                  cursor: sellLocked ? 'not-allowed' : 'pointer',
                                }}
                                aria-disabled={sellLocked}
                              >
                                {active && (
                                  <motion.div
                                    layoutId="transaction-type-active"
                                    className="absolute inset-0 rounded-full"
                                    style={{
                                      backgroundColor: 'var(--bg-surface)',
                                      boxShadow: '0 1px 3px rgba(0,0,0,0.35)',
                                    }}
                                    transition={{ type: 'spring', bounce: 0.2, duration: 0.4 }}
                                  />
                                )}
                                <span className="relative z-10">
                                  {type === 'buy' ? typeLabels.buy : typeLabels.sell}
                                </span>
                              </button>
                            );
                          })}
                        </div>
                        {!canPickSell && (
                          <p className="hidden sm:block text-[11px] pl-1" style={{ color: 'var(--text-dimmed)' }}>
                            {usesBalanceStyleTransactions(selectedType)
                              ? 'Open an existing asset to record pay downs, withdrawals, or value changes.'
                              : 'Sell is available when adding to an existing position.'}
                          </p>
                        )}
                      </div>
                      )}

                      {usesCashCurrentValue && (
                        <p className="text-[11px] pl-1" style={{ color: 'var(--text-dimmed)' }}>
                          {isCashBalanceUpdate
                            ? `Matched account "${cashTargetAsset?.friendly_name}". Enter the updated current value.`
                            : 'Accounts are matched by name. Enter the current value for a new or existing account.'}
                        </p>
                      )}

                      <div className="space-y-1.5">
                        <label className="block text-[11px] font-medium uppercase tracking-wider"
                               style={{ color: 'var(--text-dimmed)' }}>{purchaseCurrencyLabel}</label>
                        <input
                          type="text"
                          value={currency}
                          onChange={e => {
                            setCurrency(e.target.value.toUpperCase().slice(0, 3));
                            setFieldErrors(prev => {
                              if (!prev.currency) return prev;
                              const nextErrors = { ...prev };
                              delete nextErrors.currency;
                              return nextErrors;
                            });
                            if (!usesNativeQuote) setNativeCurrency(e.target.value.toUpperCase().slice(0, 3) || null);
                          }}
                          placeholder="USD"
                          maxLength={3}
                          required
                          aria-invalid={!!fieldErrors.currency}
                          className={`${inputCls} uppercase`}
                          style={fieldErrorStyle('currency')}
                        />
                        {usesNativeQuote && (
                          <p className="text-[11px] pl-1" style={{ color: 'var(--text-dimmed)' }}>
                            Native: {isAddingToExisting
                              ? prefillAsset?.currency ?? '—'
                              : nativeCurrency ?? (isResolvingName ? '…' : '—')}
                          </p>
                        )}
                        {fieldErrors.currency && (
                          <p className="text-[11px] pl-1" style={{ color: 'var(--color-loss)' }}>
                            {fieldErrors.currency}
                          </p>
                        )}
                      </div>

                      <div className="space-y-1.5">
                        <label className="block text-[11px] font-medium uppercase tracking-wider"
                               style={{ color: 'var(--text-dimmed)' }}>
                          Investment date <span className="normal-case font-normal">(optional)</span>
                        </label>
                        <input
                          type="date"
                          value={tradeDate}
                          onChange={e => setTradeDate(e.target.value)}
                          className={inputCls}
                          style={inputStyle}
                        />
                      </div>

                      {visibleTxFields.map(field => {
                        const fieldLabel = getTransactionFieldLabel(
                          selectedType,
                          field.field,
                          transactionType,
                          isAddingToExisting,
                          field.label,
                        );
                        return (
                        <div key={field.field} className="space-y-1.5">
                          <label className="block text-[11px] font-medium uppercase tracking-wider"
                                 style={{ color: 'var(--text-dimmed)' }}>{fieldLabel}</label>
                          <input
                            type="number"
                            value={metadata[field.field] ?? ''}
                            onChange={e => handleMetadataChange(field.field, e.target.value)}
                            placeholder={fieldLabel}
                            step="any"
                            min="0"
                            required
                            aria-invalid={!!fieldErrors[field.field]}
                            className={inputCls}
                            style={fieldErrorStyle(field.field)}
                          />
                          {fieldErrors[field.field] && (
                            <p className="text-[11px] pl-1" style={{ color: 'var(--color-loss)' }}>
                              {fieldErrors[field.field]}
                            </p>
                          )}
                        </div>
                        );
                      })}

                      {/* Optional note — desktop only to save mobile space */}
                      <div className="hidden sm:block space-y-1.5">
                        <label className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider"
                               style={{ color: 'var(--text-dimmed)' }}>
                          <Tag className="w-3 h-3" />
                          Note <span className="normal-case font-normal">(optional)</span>
                        </label>
                        <input
                          type="text"
                          value={note}
                          onChange={e => setNote(e.target.value)}
                          placeholder="e.g. Annual DCA purchase"
                          className={inputCls}
                          style={inputStyle}
                        />
                      </div>
                    </>
                  )}

                  </div>

                  {/* Sticky actions — always visible */}
                  <div
                    className="shrink-0 flex gap-2.5 sm:gap-3 px-4 py-3 sm:px-6 sm:py-4 border-t"
                    style={{
                      borderColor: 'rgba(255,255,255,0.06)',
                      backgroundColor: 'var(--bg-surface)',
                      paddingBottom: 'max(0.75rem, env(safe-area-inset-bottom))',
                    }}
                  >
                    <button
                      type="button"
                      onClick={onClose}
                      className="flex-1 py-2.5 sm:py-3 rounded-full text-sm font-medium transition-colors hover:bg-white/5"
                      style={{ color: 'var(--text-dimmed)' }}
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      disabled={isSubmitting}
                      className="flex-1 py-2.5 sm:py-3 rounded-full text-sm font-semibold transition-all disabled:opacity-40 flex items-center justify-center gap-2 hover:opacity-90"
                      style={{ backgroundColor: '#ffffff', color: '#000000' }}
                    >
                      {isSubmitting
                        ? <Loader2 className="w-4 h-4 animate-spin" />
                        : <><CheckCircle2 className="w-4 h-4" /> {getSubmitLabel(selectedType, transactionType, isAddingToExisting, isCashBalanceUpdate)}</>
                      }
                    </button>
                  </div>
                </form>
              </motion.div>
            )}

          </AnimatePresence>
        </div>
      </motion.div>
    </motion.div>
  );
};

export default AssetForm;
