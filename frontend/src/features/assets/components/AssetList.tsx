import React, { useMemo, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useAssets } from '../hooks/useAssets';
import {
  Loader2, AlertCircle, TrendingUp, TrendingDown,
  ChevronDown, ChevronRight,
} from 'lucide-react';
import { formatCount, PRIVACY_MASK } from '@/utils/privacyDisplay';
import usePrivacyModeStore from '@store/usePrivacyModeStore';
import {
  FlowCurrency, FlowNumber, FlowPercent, FlowSignedCurrency, FLOW_STATIC,
} from '@components/shared/FlowNumber';
import { computeGrossAssets, pctOfGrossAssets } from '@features/analytics/utils/portfolioMetrics';
import { areCurrentValuesInDisplayCurrency, resolveAssetLiveCurrency } from '@features/analytics/utils/displayCurrencyConsistency';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import {
  getModuleColor,
  getModuleLabel,
  moduleOrderFromTaxonomy,
  QUANTITY_TICKER_MODULE_TYPES,
} from '@/constants/assetTaxonomy';
import { isZeroHolding } from '../utils/zeroHoldings';
import {
  resolveAssetYahooFinanceTicker,
  resolveAssetYahooFinanceUrl,
} from '../utils/yahooFinance';

/* ── Props ───────────────────────────────────────────── */
interface AssetListProps {
  onAssetClick: (assetId: number) => void;
  hideZeroHoldings?: boolean;
}

/* ── Component ───────────────────────────────────────── */
const AssetList: React.FC<AssetListProps> = ({ onAssetClick, hideZeroHoldings = false }) => {
  const { assetsWithValues, currentValues, isLoading, isValuesLoading, taxonomy, moduleMeta } = useAssets();
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);
  const valuesReady = areCurrentValuesInDisplayCurrency(currentValues, displayCurrency);
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});

  const toggle = (type: string) =>
    setCollapsed(prev => ({ ...prev, [type]: !prev[type] }));

  const visibleAssets = useMemo(
    () => (hideZeroHoldings ? assetsWithValues.filter((a) => !isZeroHolding(a)) : assetsWithValues),
    [assetsWithValues, hideZeroHoldings],
  );

  const hiddenZeroCount = hideZeroHoldings
    ? assetsWithValues.filter((a) => isZeroHolding(a)).length
    : 0;

  const { grouped, grossAssets } = useMemo(() => {
    const order = moduleOrderFromTaxonomy(taxonomy);
    const grouped = order.reduce<Record<string, typeof visibleAssets>>((acc, type) => {
      const items = visibleAssets.filter(a => a.module_type === type);
      if (items.length) acc[type] = items;
      return acc;
    }, {});
    [...new Set(visibleAssets.map(a => a.module_type).filter(t => !order.includes(t)))]
      .forEach(type => {
        const items = visibleAssets.filter(a => a.module_type === type);
        if (items.length) grouped[type] = items;
      });
    return { grouped, grossAssets: computeGrossAssets(visibleAssets) };
  }, [visibleAssets, taxonomy]);

  /* ── Loading ─────────────────────────────────────── */
  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12 gap-2" style={{ color: 'var(--text-dimmed)' }}>
        <Loader2 className="w-4 h-4 animate-spin" />
        <span className="text-sm">Loading assets…</span>
      </div>
    );
  }

  /* ── Empty ───────────────────────────────────────── */
  if (assetsWithValues.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-14 px-6 text-center">
        <div className="w-10 h-10 rounded-full mb-4 flex items-center justify-center"
             style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}>
          <AlertCircle className="w-4 h-4" style={{ color: 'var(--text-dimmed)' }} />
        </div>
        <p className="text-sm font-medium mb-1" style={{ color: 'var(--text-secondary)' }}>No assets yet</p>
        <p className="text-xs" style={{ color: 'var(--text-dimmed)' }}>Add your first asset using the button above.</p>
      </div>
    );
  }

  if (visibleAssets.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-14 px-6 text-center">
        <p className="text-sm font-medium mb-1" style={{ color: 'var(--text-secondary)' }}>
          No holdings with value
        </p>
        <p className="text-xs" style={{ color: 'var(--text-dimmed)' }}>
          {formatCount(hiddenZeroCount)} empty position{hiddenZeroCount === 1 ? '' : 's'} hidden — turn off the filter to show them.
        </p>
      </div>
    );
  }

  function getSubtitle(moduleType: string, metadata: Record<string, any>, live?: { unit_price?: number; currency?: string }): string {
    const mask = privacyMode;
    const qtyLabel = (qty: unknown, suffix: string) => {
      if (qty == null || qty === '') return '';
      return mask ? PRIVACY_MASK : `${qty} ${suffix}`.trim();
    };

    if (moduleType === 'mutual_fund') {
      const code = metadata.scheme_code || metadata.ticker;
      const qty = metadata.quantity;
      const nav = live?.unit_price;
      const navPart = nav != null && nav > 0
        ? (mask ? `NAV ${PRIVACY_MASK}` : `NAV ${nav.toLocaleString(undefined, { maximumFractionDigits: 4 })} ${live?.currency ?? ''}`.trim())
        : '';
      const base = code ? `${code}${qty != null ? ` · ${qtyLabel(qty, 'units')}` : ''}` : '';
      return [base, navPart].filter(Boolean).join(' · ');
    }
    if (QUANTITY_TICKER_MODULE_TYPES.has(moduleType)) {
      const unit = moduleType === 'commodities' ? 'units' : 'sh';
      if (!metadata.ticker) return '';
      const qtyPart = metadata.quantity != null ? ` · ${qtyLabel(metadata.quantity, unit)}` : '';
      return `${metadata.ticker}${qtyPart}`;
    }
    if (moduleType === 'crypto') {
      if (!metadata.coin_id) return '';
      const qtyPart = metadata.quantity != null ? ` · ${mask ? PRIVACY_MASK : metadata.quantity}` : '';
      return `${metadata.coin_id}${qtyPart}`;
    }
    if (moduleType === 'cash') return metadata.name ? String(metadata.name) : 'Cash account';
    if (moduleType === 'real_estate') return metadata.property_type ? String(metadata.property_type) : 'Property';
    if (moduleType === 'manual') return 'Other asset';
    if (moduleType === 'liability') return 'Liability';
    return '';
  }

  return (
    <div>
      {/* Desktop column headers */}
      <div
        className="hidden lg:grid lg:grid-cols-[1fr_auto_auto_auto_auto] gap-4 items-center px-5 py-2"
        style={{ borderBottom: '1px solid var(--glass-border)' }}
      >
        {['Asset', 'Change', 'Cost', 'Value', ''].map((h, i) => (
          <span
            key={i}
            className={`text-[10px] tracking-widest uppercase ${i === 1 ? 'w-24 text-center' : ''} ${i === 2 || i === 3 ? 'w-28 text-right' : ''} ${i === 4 ? 'w-6' : ''}`}
            style={{ color: 'var(--text-dimmed)' }}
          >{h}</span>
        ))}
      </div>

      {/* Sections */}
      {Object.entries(grouped).map(([type, assets]) => {
        const color = getModuleColor(type, moduleMeta);
        const sectionTotal = assets.reduce((s, a) => s + (a.live?.current_value ?? 0), 0);
        const sectionPct = pctOfGrossAssets(sectionTotal, grossAssets);
        const isOpen       = !collapsed[type];

        return (
          <div key={type}>
            {/* ── Section header ── */}
            <button
              onClick={() => toggle(type)}
              className="w-full flex items-center gap-3 px-5 py-3 transition-colors hover:bg-white/[0.02]"
              style={{ borderLeft: `3px solid ${color}` }}
            >
              {/* Label */}
              <span className="text-[11px] font-bold uppercase tracking-widest flex-1 text-left"
                    style={{ color }}>
                {getModuleLabel(type, moduleMeta)}
              </span>

              {/* Count pill */}
              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full tabular"
                    style={{ backgroundColor: `${color}18`, color }}>
                {formatCount(assets.length)}
              </span>

              {/* Section total */}
              <span className="text-xs font-semibold"
                    style={{ color: 'var(--text-secondary)' }}>
                {valuesReady ? (
                  <FlowCurrency {...FLOW_STATIC} value={sectionTotal} currency={displayCurrency} maximumFractionDigits={0} />
                ) : (
                  <Loader2 className="w-3.5 h-3.5 animate-spin inline" style={{ color: 'var(--text-dimmed)' }} />
                )}
              </span>

              {/* Allocation bar — desktop only */}
              <div className="hidden lg:flex items-center gap-1.5 w-20 shrink-0">
                <div className="flex-1 h-1 rounded-full overflow-hidden"
                     style={{ backgroundColor: 'var(--glass-border)' }}>
                  <div className="h-full rounded-full transition-all duration-500"
                       style={{ width: `${sectionPct}%`, backgroundColor: color }} />
                </div>
                <span className="text-[9px] w-7 text-right"
                      style={{ color: 'var(--text-dimmed)' }}>
                  <FlowNumber {...FLOW_STATIC} value={sectionPct} format={{ maximumFractionDigits: 0 }} suffix="%" />
                </span>
              </div>

              {/* Chevron */}
              <motion.div animate={{ rotate: isOpen ? 0 : -90 }} transition={{ duration: 0.2 }}>
                <ChevronDown className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--text-dimmed)' }} />
              </motion.div>
            </button>

            {/* ── Rows ── */}
            <AnimatePresence initial={false}>
              {isOpen && (
                <motion.div
                  key="rows"
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.22, ease: [0.04, 0.62, 0.23, 0.98] }}
                  className="overflow-hidden"
                >
                  {assets.map((asset, idx) => {
                    const live       = asset.live;
                    const gainPct    = live?.gain_pct ?? null;
                    const gain       = live?.gain ?? null;
                    const isPositive = (gainPct ?? 0) >= 0;
                    const meta       = asset.asset_metadata || {};
                    const subtitle   = getSubtitle(asset.module_type, meta, live);
                    const isLast     = idx === assets.length - 1;
                    const portPct = pctOfGrossAssets(live?.current_value ?? 0, grossAssets);

                    const { displayCurrency: displayCur, showNative } = resolveAssetLiveCurrency(
                      live,
                      asset.currency,
                      displayCurrency,
                      valuesReady,
                    );
                    const rowReady = valuesReady && !!live;
                    const yahooUrl = resolveAssetYahooFinanceUrl(asset.module_type, meta);
                    const yahooTicker = resolveAssetYahooFinanceTicker(asset.module_type, meta);

                    const renderSubtitle = () => {
                      if (yahooTicker && yahooUrl) {
                        const qty = meta.quantity;
                        const unit = asset.module_type === 'commodities' ? 'units' : 'sh';
                        return (
                          <p className="text-[11px] truncate" style={{ color: 'var(--text-dimmed)' }}>
                            <a
                              href={yahooUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              title={`Open ${yahooTicker} on Yahoo Finance`}
                              className="font-mono hover:underline"
                              style={{ color: 'var(--text-secondary)' }}
                              onClick={(e) => e.stopPropagation()}
                            >
                              {yahooTicker}
                            </a>
                            {qty != null && qty !== '' ? ` · ${qty} ${unit}` : ''}
                          </p>
                        );
                      }
                      if (!subtitle) return null;
                      return (
                        <p className="text-[11px] truncate" style={{ color: 'var(--text-dimmed)' }}>
                          {subtitle}
                        </p>
                      );
                    };

                    return (
                      <div key={asset.id}>
                        {/* ── Desktop row ── */}
                        <div
                          onClick={() => onAssetClick(asset.id)}
                          className="hidden lg:grid lg:grid-cols-[1fr_auto_auto_auto_auto] items-center gap-4 px-5 py-3.5 cursor-pointer group transition-colors hover:bg-white/[0.025]"
                          style={{ borderBottom: isLast ? 'none' : '1px solid var(--glass-border)' }}
                        >
                          {/* Avatar + name */}
                          <div className="flex items-center gap-3 min-w-0">
                            <div className="w-8 h-8 rounded-xl flex items-center justify-center shrink-0 text-xs font-bold"
                                 style={{ backgroundColor: `${color}22`, color }}>
                              {asset.friendly_name.charAt(0).toUpperCase()}
                            </div>
                            <div className="min-w-0">
                              <p className="text-sm font-medium truncate leading-tight"
                                 style={{ color: 'var(--text-primary)' }}>
                                {asset.friendly_name}
                              </p>
                              {renderSubtitle()}
                            </div>
                          </div>

                          {/* Change chip */}
                          <div className="w-24 flex justify-center">
                            {rowReady && gainPct !== null ? (
                              <span
                                className="flex items-center gap-0.5 px-2 py-0.5 rounded-full text-xs font-semibold tabular"
                                style={{
                                  backgroundColor: isPositive ? 'var(--chip-pos-bg)' : 'var(--chip-neg-bg)',
                                  color: isPositive ? 'var(--chip-pos-text)' : 'var(--chip-neg-text)',
                                  border: `1px solid ${isPositive ? 'var(--chip-pos-border)' : 'var(--chip-neg-border)'}`,
                                }}
                              >
                                {isPositive ? <TrendingUp className="w-3 h-3" /> :                                 <TrendingDown className="w-3 h-3" />}
                                <FlowPercent {...FLOW_STATIC} value={gainPct} maximumFractionDigits={2} />
                              </span>
                            ) : isValuesLoading || !valuesReady ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin" style={{ color: 'var(--text-dimmed)' }} />
                            ) : (
                              <span className="text-xs" style={{ color: 'var(--text-dimmed)' }}>—</span>
                            )}
                          </div>

                          {/* Cost */}
                          <div className="w-28 text-right">
                            {rowReady ? (
                              <span className="text-xs tabular" style={{ color: 'var(--text-dimmed)' }}>
                              <FlowCurrency {...FLOW_STATIC} value={live.invested_amount} currency={displayCur} maximumFractionDigits={0} />
                              </span>
                            ) : isValuesLoading || !valuesReady ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin inline" style={{ color: 'var(--text-dimmed)' }} />
                            ) : (
                              <span className="text-xs" style={{ color: 'var(--text-dimmed)' }}>—</span>
                            )}
                          </div>

                          {/* Value */}
                          <div className="w-28 text-right">
                            {rowReady ? (
                              <div>
                                <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                                  <FlowCurrency {...FLOW_STATIC} value={live.current_value} currency={displayCur} maximumFractionDigits={0} />
                                </p>
                                {showNative && (
                                  <p className="text-[10px]" style={{ color: 'var(--text-dimmed)' }}>
                                    <FlowCurrency {...FLOW_STATIC} value={live.native_current_value} currency={asset.currency} maximumFractionDigits={0} />
                                  </p>
                                )}
                                {gain !== null && gain !== 0 && (
                                  <p className="text-[11px]"
                                     style={{ color: gain >= 0 ? 'var(--color-gain)' : 'var(--color-loss)' }}>
                                    <FlowSignedCurrency {...FLOW_STATIC} value={gain} currency={displayCur} maximumFractionDigits={2} />
                                  </p>
                                )}
                              </div>
                            ) : isValuesLoading || !valuesReady ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin inline" style={{ color: 'var(--text-dimmed)' }} />
                            ) : (
                              <span className="text-sm font-semibold" style={{ color: 'var(--text-dimmed)' }}>—</span>
                            )}
                          </div>

                          {/* Chevron hint */}
                          <ChevronRight
                            className="w-3.5 h-3.5 opacity-0 group-hover:opacity-40 transition-opacity shrink-0"
                            style={{ color: 'var(--text-dimmed)' }}
                          />
                        </div>

                        {/* ── Mobile card row ── */}
                        <div
                          onClick={() => onAssetClick(asset.id)}
                          className="lg:hidden cursor-pointer"
                        >
                          <div className="flex items-center gap-3 px-5 py-3.5 hover:bg-white/[0.02] transition-colors active:bg-white/[0.04]">
                            {/* Avatar */}
                            <div className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 text-sm font-bold"
                                 style={{ backgroundColor: `${color}20`, color }}>
                              {asset.friendly_name.charAt(0).toUpperCase()}
                            </div>

                            {/* Name + subtitle */}
                            <div className="flex-1 min-w-0">
                              <p className="text-sm font-semibold truncate leading-tight"
                                 style={{ color: 'var(--text-primary)' }}>
                                {asset.friendly_name}
                              </p>
                              {renderSubtitle()}
                            </div>

                            {/* Value + gain */}
                            <div className="flex flex-col items-end shrink-0">
                              {rowReady ? (
                                <>
                                  <FlowCurrency
                                    {...FLOW_STATIC}
                                    value={live.current_value}
                                    currency={displayCur}
                                    maximumFractionDigits={0}
                                    className="text-sm font-semibold"
                                    style={{ color: 'var(--text-primary)' }}
                                  />
                                  {showNative && (
                                    <span className="text-[10px] mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
                                      <FlowCurrency {...FLOW_STATIC} value={live.native_current_value} currency={asset.currency} maximumFractionDigits={0} />
                                    </span>
                                  )}
                                  {gainPct !== null && (
                                    <span
                                      className="flex items-center gap-0.5 text-[11px] font-medium mt-0.5"
                                      style={{ color: isPositive ? 'var(--color-gain)' : 'var(--color-loss)' }}
                                    >
                                      {isPositive
                                        ? <TrendingUp className="w-2.5 h-2.5" />
                                        : <TrendingDown className="w-2.5 h-2.5" />}
                                      <FlowPercent {...FLOW_STATIC} value={gainPct} maximumFractionDigits={2} />
                                    </span>
                                  )}
                                </>
                              ) : isValuesLoading || !valuesReady ? (
                                <Loader2 className="w-3.5 h-3.5 animate-spin" style={{ color: 'var(--text-dimmed)' }} />
                              ) : (
                                <span className="text-sm" style={{ color: 'var(--text-dimmed)' }}>—</span>
                              )}
                            </div>
                          </div>

                          {/* Portfolio weight bar */}
                          {rowReady && grossAssets > 0 && (
                            <div className="px-5 pb-2.5">
                              <div className="flex items-center gap-2">
                                <div className="flex-1 h-[2px] rounded-full overflow-hidden"
                                     style={{ backgroundColor: 'var(--glass-border)' }}>
                                  <motion.div
                                    className="h-full rounded-full"
                                    initial={{ width: 0 }}
                                    animate={{ width: `${portPct}%` }}
                                    transition={{ duration: 0.4, ease: 'easeOut' }}
                                    style={{ backgroundColor: color }}
                                  />
                                </div>
                                <span className="text-[9px] shrink-0"
                                      style={{ color: 'var(--text-dimmed)' }}>
                                  <FlowNumber {...FLOW_STATIC} value={portPct} format={{ maximumFractionDigits: 1 }} suffix="%" />
                                </span>
                              </div>
                            </div>
                          )}

                          {!isLast && (
                            <div className="mx-5" style={{ borderBottom: '1px solid var(--glass-border)' }} />
                          )}
                        </div>
                      </div>
                    );
                  })}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        );
      })}
    </div>
  );
};

export default AssetList;
