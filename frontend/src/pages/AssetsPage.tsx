import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useAssets } from '@features/assets/hooks/useAssets';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import { useSnapshots } from '@features/snapshots/hooks/useSnapshots';
import AssetList from '@features/assets/components/AssetList';
import AssetForm from '@features/assets/components/AssetForm';
import CsvImportWizard from '@features/assets/components/CsvImportWizard';
import AssetDetailPanel from '@features/assets/components/AssetDetailPanel';
import { AssetDetailContent } from '@features/assets/components/AssetDetailPanel';
import { Plus, RefreshCw, TrendingUp, ArrowUpRight, Activity, FileSpreadsheet, EyeOff } from 'lucide-react';
import usePortfolioViewStore from '@store/usePortfolioViewStore';
import { filterZeroHoldings } from '@features/assets/utils/zeroHoldings';
import type { Asset } from '@app-types/asset';
import type { Snapshot as SnapshotType } from '@features/snapshots/services/snapshotService';
import AllocationCard from '@features/analytics/components/AllocationCard';
import PortfolioHealthTeaser from '@features/analytics/components/PortfolioHealthTeaser';
import { fmtSparklineLabel, fmtCurrency } from '@features/analytics/utils/formatters';
import { formatCount } from '@/utils/privacyDisplay';
import { ChartTooltipRow, ChartTooltipShell } from '@features/analytics/components/chartPrimitives';
import { computePortfolioTotals } from '@features/analytics/utils/portfolioTotals';
import {
  areCurrentValuesInDisplayCurrency,
  resolveInvestmentGainTotals,
} from '@features/analytics/utils/displayCurrencyConsistency';
import { useAnalytics } from '@features/analytics/hooks/useAnalytics';
import {
  FlowCurrency, FlowNumberGroup, FlowPercent, FlowSignedCurrency, FLOW_STATIC, FLOW_HERO,
} from '@components/shared/FlowNumber';

type MobileTab = 'overview' | 'categories';

const AssetsPage: React.FC = () => {
  const {
    assetTypes, taxonomy, assetsWithValues, moduleMeta, currentValues, isLoading, isValuesLoading,
    refreshValues, isRefreshingValues, invalidateAssets,
  } = useAssets();
  const { summary: analyticsSummary } = useAnalytics();
  const { latestSnapshot, history, isSavingSnapshot, saveSnapshot } = useSnapshots();
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const displayCurrencies = useDisplayCurrencyStore((s) => s.displayCurrencies);
  const setDisplayCurrency = useDisplayCurrencyStore((s) => s.setDisplayCurrency);
  const hideZeroHoldings = usePortfolioViewStore((s) => s.hideZeroHoldings);
  const toggleHideZeroHoldings = usePortfolioViewStore((s) => s.toggleHideZeroHoldings);
  const [isModalOpen, setIsModalOpen] = React.useState(false);
  const [isImportOpen, setIsImportOpen] = React.useState(false);
  const [formPrefillAsset, setFormPrefillAsset] = React.useState<Asset | null>(null);
  const [selectedAssetId, setSelectedAssetId] = React.useState<number | null>(null);
  const [mobileTab, setMobileTab] = React.useState<MobileTab>('overview');

  const {
    totalNetWorth, investmentCostBasis, investmentGain, investmentReturnPct,
    totalLiabilities, hasLiveData, currency, displayValue, nativeNetWorth, isPositive,
  } = React.useMemo(() => {
    const valuesReady = areCurrentValuesInDisplayCurrency(currentValues, displayCurrency);
    const totals = valuesReady ? computePortfolioTotals(currentValues, moduleMeta) : null;
    const gainTotals = resolveInvestmentGainTotals({
      displayCurrency,
      currentValues,
      summary: analyticsSummary,
      moduleMeta,
    });
    const hasLiveData = currentValues.length > 0;
    const currency = gainTotals.currency || displayCurrency || latestSnapshot?.currency || 'USD';
    const nativeNetWorth = currentValues.reduce((sum, v) => sum + v.native_current_value, 0);
    const displayValue = hasLiveData
      ? (valuesReady ? (totals?.netWorth ?? null) : (analyticsSummary?.net_worth ?? null))
      : latestSnapshot?.total_value ?? null;
    return {
      totalNetWorth: valuesReady ? (totals?.netWorth ?? 0) : (analyticsSummary?.net_worth ?? 0),
      investmentCostBasis: gainTotals.investmentCostBasis,
      investmentGain: gainTotals.investmentGain,
      investmentReturnPct: gainTotals.investmentReturnPct,
      totalLiabilities: valuesReady
        ? (totals?.totalLiabilities ?? 0)
        : (analyticsSummary?.total_liabilities ?? 0),
      hasLiveData,
      currency,
      displayValue,
      nativeNetWorth,
      isPositive: gainTotals.investmentReturnPct >= 0,
    };
  }, [currentValues, latestSnapshot, displayCurrency, moduleMeta, analyticsSummary]);

  /* Suppress hero gain/loss color until converted values match the selected currency. */
  const [heroFlashKey, setHeroFlashKey] = React.useState(0);
  const pendingCurrencySwitch = React.useRef(false);
  const valuesMatchDisplay = !hasLiveData || areCurrentValuesInDisplayCurrency(currentValues, displayCurrency);
  const heroFlashEnabled = hasLiveData && !isValuesLoading && valuesMatchDisplay;
  const singleNativeCurrency = new Set(currentValues.map((v) => v.currency)).size <= 1;
  const heroFlashValue = singleNativeCurrency ? nativeNetWorth : undefined;

  React.useEffect(() => {
    pendingCurrencySwitch.current = true;
    setHeroFlashKey((k) => k + 1);
  }, [displayCurrency]);

  React.useEffect(() => {
    if (!pendingCurrencySwitch.current || isValuesLoading) return;
    pendingCurrencySwitch.current = false;
    setHeroFlashKey((k) => k + 1);
  }, [isValuesLoading, currentValues]);

  const isPageLoading = isLoading || (isValuesLoading && currentValues.length === 0);

  const visibleAssetCount = React.useMemo(
    () => filterZeroHoldings(assetsWithValues, hideZeroHoldings).length,
    [assetsWithValues, hideZeroHoldings],
  );

  const hideZeroToggle = (
    <button
      type="button"
      onClick={toggleHideZeroHoldings}
      className={`flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full transition-colors ${
        hideZeroHoldings
          ? 'text-emerald-300 bg-emerald-500/15 border border-emerald-500/30'
          : 'text-neutral-400 hover:text-white border border-transparent hover:bg-white/5'
      }`}
      aria-pressed={hideZeroHoldings}
      title={hideZeroHoldings ? 'Show empty positions' : 'Hide positions with zero value'}
    >
      <EyeOff className="w-3.5 h-3.5" />
      Hide zero
    </button>
  );

  const openTransactionForm = React.useCallback((asset?: Asset) => {
    setFormPrefillAsset(asset ?? null);
    setIsModalOpen(true);
    if (asset) setSelectedAssetId(null);
  }, []);

  const closeTransactionForm = React.useCallback(() => {
    setIsModalOpen(false);
    setFormPrefillAsset(null);
  }, []);

  return (
    <AnimatePresence mode="wait">
    {isPageLoading ? (
      <motion.div key="skeleton" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
        <WealthPageSkeleton />
      </motion.div>
    ) : (
    <motion.div key="content" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.25 }}
      className="min-h-screen" style={{ backgroundColor: 'var(--bg-base)' }}>

      {/* ─── Page Header ──────────────────────────────────────── */}
      <div className="flex items-start justify-between mb-6">
        <h1 className="text-3xl lg:text-4xl font-bold text-white tracking-tight">Wealth</h1>
        <div className="flex items-center gap-2 flex-shrink-0">
          {/* Gain badge */}
          {hasLiveData && (
            <span
              className="hidden sm:flex items-center gap-1 text-xs font-semibold px-2.5 py-1 rounded-full tabular"
              style={{
                backgroundColor: isPositive ? 'var(--chip-pos-bg)' : 'var(--chip-neg-bg)',
                color: isPositive ? 'var(--chip-pos-text)' : 'var(--chip-neg-text)',
                border: `1px solid ${isPositive ? 'var(--chip-pos-border)' : 'var(--chip-neg-border)'}`,
              }}
            >
              <ArrowUpRight className="w-3 h-3" />
              <FlowPercent {...FLOW_STATIC} value={investmentReturnPct} maximumFractionDigits={2} />
            </span>
          )}
          {/* Import CSV */}
          <button
            onClick={() => setIsImportOpen(true)}
            className="hidden sm:flex items-center gap-1.5 text-sm font-medium px-3.5 py-2 rounded-full border border-white/15 text-neutral-200 hover:bg-white/5 transition-colors"
          >
            <FileSpreadsheet className="w-4 h-4" />
            Import CSV
          </button>
          {/* Add button */}
          <button
            onClick={() => openTransactionForm()}
            className="flex items-center gap-1.5 bg-white text-black text-sm font-semibold px-3.5 py-2 rounded-full hover:bg-neutral-100 transition-colors shadow-lg"
          >
            <Plus className="w-4 h-4" />
            Add Transaction
          </button>
        </div>
      </div>

      {/* ─── Desktop: hero full width, allocation + summary 50/50 ── */}
      <div className="hidden lg:grid grid-cols-2 gap-5 mb-5">

        {/* ─ Net Worth Hero ───────────────────────────────── */}
        <div
          className="col-span-2 finance-card p-6 relative overflow-hidden flex flex-col"
          style={{ background: 'var(--bg-surface)' }}
        >
          <div className="flex items-start justify-between mb-2">
            <p className="text-[11px] font-medium text-neutral-500 uppercase tracking-widest">
              Net Worth
            </p>
            {/* Embossed segmented currency control */}
            <div
              className="flex items-center p-1 rounded-full"
              style={{ backgroundColor: 'var(--segment-ctrl-bg)' }}
            >
              {displayCurrencies.map(c => (
                <button
                  key={c}
                  onClick={() => void setDisplayCurrency(c)}
                  className="relative px-3 py-1 rounded-full text-[10px] font-semibold tracking-wide transition-colors"
                  style={{ color: displayCurrency === c ? 'var(--text-primary)' : 'var(--nav-inactive-icon)' }}
                >
                  {displayCurrency === c && (
                    <motion.div
                      layoutId="currency-active"
                      className="absolute inset-0 rounded-full"
                      style={{ backgroundColor: 'var(--bg-surface)', boxShadow: '0 1px 3px rgba(0,0,0,0.35)' }}
                      transition={{ type: 'spring', bounce: 0.2, duration: 0.4 }}
                    />
                  )}
                  <span className="relative z-10">{c}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-end justify-between mb-3">
            <FlowNumberGroup>
              {displayValue !== null ? (
                <FlowCurrency
                  {...FLOW_HERO}
                  flash={heroFlashEnabled}
                  value={displayValue}
                  flashValue={heroFlashValue}
                  flashResetKey={heroFlashKey}
                  currency={currency}
                  maximumFractionDigits={0}
                  className="text-5xl font-bold text-white tracking-tight"
                />
              ) : (
                <span className="text-5xl font-bold text-white tracking-tight">—</span>
              )}
            </FlowNumberGroup>
            {hasLiveData && (
              <span
                className="flex items-center gap-1 text-xs font-semibold px-2.5 py-1 rounded-full tabular mb-1"
                style={{
                  backgroundColor: isPositive ? 'var(--chip-pos-bg)' : 'var(--chip-neg-bg)',
                  color: isPositive ? 'var(--chip-pos-text)' : 'var(--chip-neg-text)',
                  border: `1px solid ${isPositive ? 'var(--chip-pos-border)' : 'var(--chip-neg-border)'}`,
                }}
              >
                <TrendingUp className="w-3 h-3" />
                <FlowPercent {...FLOW_STATIC} value={investmentReturnPct} maximumFractionDigits={2} />
              </span>
            )}
          </div>

          {/* Gain stats row */}
          <div className="flex items-center gap-4 mb-3">
            <div>
              <p className="text-[10px] text-neutral-500 uppercase tracking-wide">Cost basis</p>
              <p className="text-sm text-neutral-300">
                <FlowCurrency {...FLOW_STATIC} value={investmentCostBasis} currency={currency} maximumFractionDigits={2} />
              </p>
            </div>
            <div className="w-px h-6" style={{ backgroundColor: 'var(--glass-border)' }} />
            <div>
              <p className="text-[10px] text-neutral-500 uppercase tracking-wide">Investment P&amp;L</p>
              <p className="text-sm font-semibold" style={{ color: investmentGain >= 0 ? 'var(--color-gain)' : 'var(--color-loss)' }}>
                <FlowSignedCurrency {...FLOW_STATIC} value={investmentGain} currency={currency} maximumFractionDigits={2} />
              </p>
            </div>
            <div className="w-px h-6" style={{ backgroundColor: 'var(--glass-border)' }} />
            <div>
              <p className="text-[10px] text-neutral-500 uppercase tracking-wide">Assets</p>
              <p className="text-sm text-neutral-300 tabular">{formatCount(visibleAssetCount)}</p>
            </div>
            {/* Save Snapshot — right-aligned */}
            <div className="ml-auto flex items-center gap-3">
              {latestSnapshot && (
                <span className="text-[10px] text-neutral-600 tabular">
                  Saved {new Date(latestSnapshot.timestamp).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true })}
                </span>
              )}
              <button
                onClick={() => saveSnapshot()}
                disabled={isSavingSnapshot}
                className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full transition-all disabled:opacity-40 hover:opacity-80"
                style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
              >
                <RefreshCw className={`w-3 h-3 ${isSavingSnapshot ? 'animate-spin' : ''}`} />
                {isSavingSnapshot ? 'Saving…' : 'Save Snapshot'}
              </button>
            </div>
          </div>

          {/* Real sparkline from snapshot history */}
          <div className="mt-4 min-h-[96px]">
            <SparklineMini snapshots={history} currency={currency} />
          </div>
          <PortfolioHealthTeaser assetsWithValues={assetsWithValues} />
        </div>

        <AllocationCard assetsWithValues={assetsWithValues} moduleMeta={moduleMeta} currency={currency} />

        {/* ─ Summary ──────────────────────────────────────── */}
        <div className="finance-card p-5 h-full flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-white">Summary</h2>
            <div className="flex items-center gap-1">
              <button
                onClick={() => refreshValues()}
                disabled={isRefreshingValues}
                className="p-1.5 text-neutral-500 hover:text-white transition-colors rounded-lg disabled:opacity-50"
                aria-label="Refresh values"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isRefreshingValues ? 'animate-spin' : ''}`} />
              </button>
            </div>
          </div>
          <div className="space-y-3">
            <div className="flex justify-between text-xs">
              <span className="text-neutral-500">Cost basis</span>
              <FlowCurrency {...FLOW_STATIC} value={investmentCostBasis} currency={currency} maximumFractionDigits={2} className="text-neutral-300" />
            </div>
            <div className="flex justify-between text-xs">
              <span className="text-neutral-500">Net worth</span>
              <FlowCurrency {...FLOW_STATIC} value={totalNetWorth} currency={currency} maximumFractionDigits={2} className="text-white font-semibold" />
            </div>
            {totalLiabilities > 0 ? (
              <div className="flex justify-between text-xs">
                <span className="text-neutral-500">Debt</span>
                <FlowCurrency {...FLOW_STATIC} value={totalLiabilities} currency={currency} maximumFractionDigits={2} className="text-neutral-400" />
              </div>
            ) : null}
            <div className="h-px" style={{ backgroundColor: 'var(--glass-border)' }} />
            <div className="flex justify-between text-xs">
              <span className="text-neutral-500">Investment P&amp;L</span>
              <FlowSignedCurrency
                {...FLOW_STATIC}
                value={investmentGain}
                currency={currency}
                maximumFractionDigits={2}
                className="font-semibold"
                style={{ color: investmentGain >= 0 ? 'var(--color-gain)' : 'var(--color-loss)' }}
              />
            </div>
            <div className="flex justify-between text-xs">
              <span className="text-neutral-500">ROI</span>
              <FlowPercent
                {...FLOW_STATIC}
                value={investmentReturnPct}
                maximumFractionDigits={2}
                className="font-semibold"
                style={{ color: isPositive ? 'var(--color-gain)' : 'var(--color-loss)' }}
              />
            </div>
          </div>
        </div>

      </div>

      {/* ─── Mobile: hero + pill tabs ────────────────────────── */}
      <div className="lg:hidden mb-4">
        <div
          className="finance-card p-5 mb-4 relative overflow-hidden"
          style={{ background: 'var(--bg-surface)' }}
        >
          <MobileHeroSparkline snapshots={history} positive={isPositive} />
          <p className="text-[11px] font-medium text-neutral-500 uppercase tracking-widest mb-1 pr-24">
            Total Net Worth
          </p>
          <div className="mb-4">
            {displayValue !== null ? (
              <FlowCurrency
                {...FLOW_HERO}
                flash={heroFlashEnabled}
                value={displayValue}
                flashValue={heroFlashValue}
                flashResetKey={heroFlashKey}
                currency={currency}
                maximumFractionDigits={0}
                className="text-4xl font-bold text-white tracking-tight"
              />
            ) : (
              <span className="text-4xl font-bold text-white tracking-tight">—</span>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {hasLiveData && (
              <span
                className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold px-2.5 py-1 rounded-full tabular"
                style={{
                  backgroundColor: isPositive ? 'var(--chip-pos-bg)' : 'var(--chip-neg-bg)',
                  color: isPositive ? 'var(--chip-pos-text)' : 'var(--chip-neg-text)',
                  border: `1px solid ${isPositive ? 'var(--chip-pos-border)' : 'var(--chip-neg-border)'}`,
                }}
              >
                <ArrowUpRight className="w-3 h-3" />
                <FlowPercent {...FLOW_STATIC} value={investmentReturnPct} maximumFractionDigits={2} />
              </span>
            )}
            <PortfolioHealthTeaser assetsWithValues={assetsWithValues} compact />
          </div>
        </div>

        {/* Pill tabs */}
        <div className="flex gap-2 no-scrollbar overflow-x-auto pb-1 mb-4">
          {(['overview', 'categories'] as MobileTab[]).map((tab) => (
            <button
              key={tab}
              onClick={() => setMobileTab(tab)}
              className={`px-4 py-1.5 rounded-full text-sm font-medium capitalize whitespace-nowrap transition-colors ${
                mobileTab === tab ? 'text-white' : 'text-neutral-500 hover:text-neutral-300'
              }`}
              style={mobileTab === tab ? {
                backgroundColor: 'rgba(255,255,255,0.08)',
                border: '1px solid rgba(255,255,255,0.18)',
              } : {
                border: '1px solid transparent',
              }}
            >
              {tab === 'overview' ? 'Overview' : 'Categories'}
            </button>
          ))}
        </div>

        {/* Tab content */}
        {mobileTab === 'categories' && assetsWithValues.length > 0 && (
          <AllocationCard
            assetsWithValues={assetsWithValues}
            moduleMeta={moduleMeta}
            currency={currency}
            className="mb-4"
          />
        )}

        {mobileTab === 'overview' && (
          <div className="finance-card p-4 mb-4 space-y-2">
            <div className="flex justify-between text-xs">
              <span className="text-neutral-500">Cost basis</span>
              <FlowCurrency {...FLOW_STATIC} value={investmentCostBasis} currency={currency} maximumFractionDigits={2} className="text-neutral-300" />
            </div>
            <div className="flex justify-between text-xs">
              <span className="text-neutral-500">Net worth</span>
              <FlowCurrency {...FLOW_STATIC} value={totalNetWorth} currency={currency} maximumFractionDigits={2} className="text-white font-semibold" />
            </div>
            {totalLiabilities > 0 ? (
              <div className="flex justify-between text-xs">
                <span className="text-neutral-500">Debt</span>
                <FlowCurrency {...FLOW_STATIC} value={totalLiabilities} currency={currency} maximumFractionDigits={2} className="text-neutral-400" />
              </div>
            ) : null}
            <div className="h-px bg-white/5" />
            <div className="flex justify-between text-xs">
              <span className="text-neutral-500">Investment P&amp;L</span>
              <FlowSignedCurrency
                {...FLOW_STATIC}
                value={investmentGain}
                currency={currency}
                maximumFractionDigits={2}
                className="font-semibold"
                style={{ color: investmentGain >= 0 ? 'var(--color-gain)' : 'var(--color-loss)' }}
              />
            </div>
            <div className="flex justify-between text-xs">
              <span className="text-neutral-500">ROI</span>
              <FlowPercent
                {...FLOW_STATIC}
                value={investmentReturnPct}
                maximumFractionDigits={2}
                className="font-semibold"
                style={{ color: isPositive ? 'var(--color-gain)' : 'var(--color-loss)' }}
              />
            </div>
          </div>
        )}
      </div>

      {/* ─── Assets: desktop master-detail, mobile full-width ──── */}

      {/* Desktop: same grid-cols-3 as the widget row above for perfect column alignment */}
      <div className="hidden lg:grid grid-cols-3 gap-5 items-start">

        {/* Asset list — col-span-2 aligns with hero card above */}
        <div className="col-span-2 finance-card overflow-hidden min-w-0">
          <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Assets</h2>
            <div className="flex items-center gap-2">
              {hideZeroToggle}
              <button
                onClick={() => refreshValues()}
                disabled={isRefreshingValues}
                className="flex items-center gap-1.5 text-xs text-neutral-400 hover:text-white transition-colors disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isRefreshingValues ? 'animate-spin' : ''}`} />
                Refresh
              </button>
            </div>
          </div>
          <AssetList onAssetClick={setSelectedAssetId} hideZeroHoldings={hideZeroHoldings} />
        </div>

        {/* Right column — col-span-1 aligns with widget column above, content fades in/out */}
        <div className="col-span-1 sticky top-8 self-start finance-card flex flex-col min-h-0 overflow-hidden"
             style={{ maxHeight: 'calc(100vh - 6rem)' }}>
          <AnimatePresence mode="wait">
            {selectedAssetId !== null ? (
              <motion.div
                key={selectedAssetId}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.18, ease: 'easeOut' }}
                className="flex flex-col flex-1 min-h-0 overflow-hidden"
              >
                <AssetDetailContent
                  assetId={selectedAssetId}
                  onClose={() => setSelectedAssetId(null)}
                  onAddTransaction={(asset) => openTransactionForm(asset)}
                />
              </motion.div>
            ) : (
              <motion.div
                key="empty"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.15 }}
                className="flex flex-col items-center justify-center py-16 px-6 text-center"
              >
                <div className="w-10 h-10 rounded-full mb-4 flex items-center justify-center"
                     style={{ backgroundColor: 'var(--glass-border)' }}>
                  <Activity className="w-4 h-4" style={{ color: 'var(--text-dimmed)' }} />
                </div>
                <p className="text-sm font-medium mb-1" style={{ color: 'var(--text-secondary)' }}>
                  Select an asset
                </p>
                <p className="text-xs" style={{ color: 'var(--text-dimmed)' }}>
                  Click any row to view details, position info and transaction history
                </p>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {/* Mobile: full-width list only (overlay handled by AssetDetailPanel) */}
      <div className="lg:hidden finance-card overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
          <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Assets</h2>
          <div className="flex items-center gap-2">
            {hideZeroToggle}
            <button
              onClick={() => setIsImportOpen(true)}
              className="flex items-center gap-1 text-xs text-neutral-400 hover:text-white transition-colors"
              aria-label="Import CSV"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              Import
            </button>
            <button
              onClick={() => refreshValues()}
              disabled={isRefreshingValues}
              className="flex items-center gap-1.5 text-xs text-neutral-400 hover:text-white transition-colors disabled:opacity-50"
              aria-label="Refresh values"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isRefreshingValues ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>
        <AssetList onAssetClick={setSelectedAssetId} hideZeroHoldings={hideZeroHoldings} />
      </div>

      {isImportOpen && (
        <CsvImportWizard
          onClose={() => setIsImportOpen(false)}
          onComplete={() => {
            invalidateAssets();
            void refreshValues();
          }}
        />
      )}

      {/* ─── Add Asset Modal ──────────────────────────────────── */}
      {isModalOpen && (
        <AssetForm
          assetTypes={assetTypes}
          taxonomy={taxonomy}
          prefillAsset={formPrefillAsset}
          onClose={closeTransactionForm}
        />
      )}

      <AssetDetailPanel
        assetId={selectedAssetId}
        onClose={() => setSelectedAssetId(null)}
        onAddTransaction={(asset) => openTransactionForm(asset)}
      />
    </motion.div>
    )}
    </AnimatePresence>
  );
};

/* ── Mobile hero: transparent line sparkline ─────────── */
const PLACEHOLDER_TREND = [1, 1.03, 0.99, 1.05, 1.02, 1.08, 1.04, 1.1, 1.06, 1.12, 1.08, 1.14];

const MobileHeroSparkline: React.FC<{ snapshots: SnapshotType[]; positive: boolean }> = ({
  snapshots,
  positive,
}) => {
  const recent = [...snapshots].reverse().slice(-16);
  const hasData = recent.length >= 2;
  const values = hasData ? recent.map(s => s.total_value) : PLACEHOLDER_TREND;

  const W = 120;
  const H = 48;
  const pad = 4;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;

  const path = values
    .map((v, i) => {
      const x = pad + (i / (values.length - 1)) * (W - pad * 2);
      const y = pad + (1 - (v - min) / range) * (H - pad * 2);
      return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(' ');

  const lineColor = positive ? '#86efac' : '#fca5a5';

  return (
    <div
      className="absolute top-3 translate-y-[10px] right-3 w-[7.5rem] h-14 pointer-events-none select-none"
      style={{
        maskImage: 'linear-gradient(to right, transparent 0%, black 12%, black 88%, transparent 100%)',
        WebkitMaskImage: 'linear-gradient(to right, transparent 0%, black 12%, black 88%, transparent 100%)',
        opacity: hasData ? 1 : 0.28,
      }}
      aria-hidden
    >
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-full overflow-visible" preserveAspectRatio="none">
        <path
          d={path}
          fill="none"
          stroke={lineColor}
          strokeWidth="2.25"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
};

/* ── Sparkline from real snapshot history ───────────── */
const SparklineMini: React.FC<{ snapshots: SnapshotType[]; currency?: string }> = ({
  snapshots,
  currency = 'USD',
}) => {
  const recent = [...snapshots].reverse().slice(-12);
  const barColor = '#52c07a';
  const [hoveredIndex, setHoveredIndex] = React.useState<number | null>(null);

  if (recent.length < 2) {
    return (
      <div>
        <div className="flex items-stretch gap-1.5 h-20">
          {[40, 55, 48, 62, 52, 68, 72, 60, 76, 68, 80, 74].map((v, i) => (
            <div key={i} className="flex-1 flex flex-col justify-end min-h-0">
              <div
                className="w-full rounded-t-[3px]"
                style={{ height: `${(v / 80) * 100}%`, backgroundColor: barColor, opacity: 0.35 }}
              />
            </div>
          ))}
        </div>
        <p className="text-[9px] text-center mt-2" style={{ color: 'var(--text-dimmed)' }}>
          Save snapshots to see your net worth trend
        </p>
      </div>
    );
  }

  const values = recent.map(s => s.total_value);
  const timestamps = recent.map(s => s.timestamp);
  const labels = timestamps.map(ts => fmtSparklineLabel(ts, timestamps));
  const max = Math.max(...values);
  const min = Math.min(...values);
  const range = max - min || 1;
  const hovered = hoveredIndex != null ? recent[hoveredIndex] : null;
  const hoveredLabel = hovered
    ? new Date(hovered.timestamp).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      })
    : null;

  return (
    <div className="relative pt-20 -mt-20">
      {hovered && hoveredLabel && (
        <div
          className="absolute top-0 z-20 pointer-events-none"
          style={{
            left: `${((hoveredIndex ?? 0) + 0.5) / values.length * 100}%`,
            transform: 'translateX(-50%)',
          }}
        >
          <ChartTooltipShell title={hoveredLabel}>
            <ChartTooltipRow
              label="Net worth"
              value={fmtCurrency(hovered.total_value, currency)}
              dotColor={barColor}
            />
          </ChartTooltipShell>
        </div>
      )}

      <div className="flex items-stretch gap-1.5 h-20">
        {values.map((val, i) => (
          <div
            key={i}
            className="flex-1 flex flex-col justify-end min-h-0"
            onMouseEnter={() => setHoveredIndex(i)}
            onMouseLeave={() => setHoveredIndex(null)}
            onFocus={() => setHoveredIndex(i)}
            onBlur={() => setHoveredIndex(null)}
            tabIndex={0}
            role="img"
            aria-label={`${labels[i]}: ${fmtCurrency(val, currency)}`}
          >
            <div
              className={`w-full rounded-t-[3px] transition-all duration-200 ${
                hoveredIndex === i ? 'brightness-125 ring-1 ring-white/25' : 'hover:brightness-110'
              }`}
              style={{
                height: `${20 + ((val - min) / range) * 80}%`,
                backgroundColor: barColor,
                opacity: hoveredIndex === i
                  ? 1
                  : 0.55 + ((val - min) / range) * 0.45,
              }}
            />
          </div>
        ))}
      </div>
      <div className="flex gap-1.5 mt-1.5">
        {labels.map((m, i) => (
          <div key={i} className="flex-1 text-center text-[9px] truncate" style={{ color: 'var(--text-dimmed)' }}>
            {m}
          </div>
        ))}
      </div>
    </div>
  );
};

/* ── Skeleton loading UI ─────────────────────────────── */
const Sk: React.FC<{ className?: string; style?: React.CSSProperties }> = ({ className = '', style }) => (
  <div className={`shimmer ${className}`} style={style} />
);

const WealthPageSkeleton: React.FC = () => (
  <div className="min-h-screen" style={{ backgroundColor: 'var(--bg-base)' }}>

    {/* Header */}
    <div className="flex items-start justify-between mb-6">
      <Sk className="h-9 w-32 rounded-xl" />
      <Sk className="h-9 w-20 rounded-full" />
    </div>

    {/* ── Desktop skeleton ── */}
    <div className="hidden lg:grid grid-cols-2 gap-5 mb-5">

      {/* Hero (full width) */}
      <div className="col-span-2 finance-card p-6 flex flex-col gap-5">
        <div className="flex items-start justify-between">
          <Sk className="h-3 w-24" />
          <Sk className="h-8 w-28 rounded-full" />
        </div>
        <Sk className="h-12 w-56 rounded-xl" />
        <div className="flex gap-6">
          <Sk className="h-8 w-28" />
          <Sk className="h-8 w-28" />
          <Sk className="h-8 w-20" />
        </div>
        <div className="flex items-end gap-1.5 h-20 mt-auto">
          {Array.from({ length: 12 }).map((_, i) => (
            <div key={i} className="flex-1 flex flex-col justify-end">
              <Sk style={{ height: `${40 + ((i * 17) % 50)}%`, minHeight: 4, borderRadius: '3px 3px 0 0' }} />
            </div>
          ))}
        </div>
      </div>

      {/* Allocation */}
      <div className="finance-card p-5">
        <Sk className="h-4 w-24 mb-4" />
        <Sk className="h-2.5 w-full rounded-full mb-4" />
        <div className="grid grid-cols-2 gap-x-3 gap-y-2">
          {[1,2,3,4].map(i => (
            <div key={i} className="flex items-center gap-1.5">
              <Sk className="w-2 h-2 rounded-full shrink-0" />
              <Sk className="h-3 flex-1" />
              <Sk className="h-3 w-7 ml-auto" />
            </div>
          ))}
        </div>
      </div>

      {/* Summary */}
      <div className="finance-card p-5">
        <Sk className="h-4 w-20 mb-4" />
        <div className="space-y-3">
          {[1,2,3,4].map(i => (
            <div key={i} className="flex justify-between items-center">
              <Sk className="h-3 w-24" />
              <Sk className="h-3 w-20" />
            </div>
          ))}
        </div>
      </div>

    </div>

    {/* ── Mobile skeleton ── */}
    <div className="lg:hidden mb-4">
      <div className="finance-card p-5 mb-4">
        <Sk className="h-3 w-20 mb-3" />
        <Sk className="h-10 w-40 mb-3 rounded-xl" />
        <div className="flex items-end gap-1.5 h-16">
          {Array.from({ length: 12 }).map((_, i) => (
            <div key={i} className="flex-1 flex flex-col justify-end">
              <Sk style={{ height: `${40 + ((i * 17) % 50)}%`, minHeight: 4, borderRadius: '3px 3px 0 0' }} />
            </div>
          ))}
        </div>
      </div>
    </div>

    {/* ── Asset list skeleton (shared) ── */}
    <div className="hidden lg:grid grid-cols-3 gap-5">
      <div className="col-span-2 finance-card overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
          <Sk className="h-4 w-16" />
          <Sk className="h-4 w-16" />
        </div>
        <div className="px-5">
          {/* Group label */}
          <Sk className="h-3 w-14 mt-4 mb-3" />
          {[1,2,3,4,5].map(i => (
            <div key={i} className="flex items-center gap-3 py-3.5 border-b border-white/[0.04] last:border-0">
              <Sk className="w-8 h-8 rounded-full shrink-0" />
              <div className="flex-1 min-w-0">
                <Sk className="h-3.5 w-32 mb-1.5" />
                <Sk className="h-2.5 w-24" />
              </div>
              <Sk className="hidden lg:block h-7 w-20 rounded-full" />
              <Sk className="hidden lg:block h-4 w-20" />
              <Sk className="hidden lg:block h-4 w-20" />
              <Sk className="w-3.5 h-3.5" />
            </div>
          ))}
        </div>
      </div>
      <div className="col-span-1 finance-card p-5">
        <Sk className="h-4 w-28 mb-8" />
        <Sk className="w-20 h-20 rounded-full mx-auto mb-4" />
        <Sk className="h-3 w-32 mx-auto" />
      </div>
    </div>

    {/* Mobile asset list */}
    <div className="lg:hidden finance-card overflow-hidden">
      <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
        <Sk className="h-4 w-16" />
      </div>
      <div className="px-4">
        <Sk className="h-3 w-14 mt-4 mb-3" />
        {[1,2,3,4].map(i => (
          <div key={i} className="flex items-center gap-3 py-3.5 border-b border-white/[0.04] last:border-0">
            <Sk className="w-8 h-8 rounded-full shrink-0" />
            <div className="flex-1">
              <Sk className="h-3.5 w-28 mb-1.5" />
              <Sk className="h-2.5 w-20" />
            </div>
            <div className="text-right">
              <Sk className="h-3.5 w-20 mb-1.5 ml-auto" />
              <Sk className="h-2.5 w-14 ml-auto" />
            </div>
          </div>
        ))}
      </div>
    </div>

  </div>
);

export default AssetsPage;








