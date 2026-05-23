import React from 'react';
import { QUANTITY_TICKER_MODULE_TYPES } from '@/constants/assetTaxonomy';
import { motion } from 'framer-motion';
import { Trash2, TrendingUp, TrendingDown, Minus, Loader2, ExternalLink } from 'lucide-react';
import {
  FlowCurrency, FlowPercent, FlowSignedCurrency,
} from '@components/shared/FlowNumber';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import {
  areCurrentValuesInDisplayCurrency,
  resolveAssetLiveCurrency,
} from '@features/analytics/utils/displayCurrencyConsistency';
import {
  resolveAssetYahooFinanceTicker,
  resolveAssetYahooFinanceUrl,
} from '../utils/yahooFinance';
import type { AssetValue } from '../services/assetService';

interface AssetCardProps {
  asset: {
    id: string | number;
    friendly_name: string;
    module_type: string;
    currency: string;
    asset_metadata?: Record<string, unknown>;
    live?: AssetValue;
  };
  currentValues?: Array<{ display_currency?: string }>;
  isDeleting: boolean;
  onDelete: (id: string) => void;
  isValuesLoading: boolean;
}

const AssetCard: React.FC<AssetCardProps> = ({
  asset,
  currentValues = [],
  isDeleting,
  onDelete,
  isValuesLoading,
}) => {
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const valuesReady = areCurrentValuesInDisplayCurrency(currentValues, displayCurrency);
  const live = asset.live;
  const hasValues = valuesReady && !!live;
  const gain = live?.gain ?? 0;
  const gainPct = live?.gain_pct ?? 0;
  const isPositive = gain >= 0;
  const metadata = asset.asset_metadata || {};
  const { displayCurrency: displayCur, showNative } = resolveAssetLiveCurrency(
    live,
    asset.currency,
    displayCurrency,
    valuesReady,
  );
  const yahooUrl = resolveAssetYahooFinanceUrl(asset.module_type, metadata);
  const yahooTicker = resolveAssetYahooFinanceTicker(asset.module_type, metadata);
  const symbolLabel = String(metadata.scheme_code ?? metadata.ticker ?? '');

  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.8 }}
      whileHover={{ y: -5 }}
      className="bento-tile group relative overflow-hidden"
    >
      {/* Background Glow Effect on Hover */}
      <div className="absolute -inset-px bg-gradient-to-r from-brand-primary/20 to-brand-secondary/20 opacity-0 group-hover:opacity-100 transition-opacity duration-500" />

      <div className="relative flex justify-between items-start mb-4">
        <div className="flex flex-col">
          <h3 className="font-bold text-obsidian-900 dark:text-frosted-50 text-xl truncate pr-4 flex items-center gap-1.5 min-w-0">
            <span className="truncate">{asset.friendly_name}</span>
            {yahooUrl && (
              <a
                href={yahooUrl}
                target="_blank"
                rel="noopener noreferrer"
                title={`Open ${yahooTicker} on Yahoo Finance`}
                className="shrink-0 text-brand-primary/70 hover:text-brand-primary transition-colors"
                onClick={(e) => e.stopPropagation()}
              >
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
          </h3>
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-brand-primary/10 text-brand-primary border border-brand-primary/20">
            {asset.module_type}
          </span>
        </div>

        <button
          onClick={() => {
            if (window.confirm('Are you certainly sure?')) {
              onDelete(String(asset.id));
            }
          }}
          disabled={isDeleting}
          className="p-2 text-obsidian-400 hover:text-brand-danger hover:bg-brand-danger/10 rounded-full transition-all disabled:opacity-50"
        >
          <Trash2 className="w-5 h-5" />
        </button>
      </div>

      {hasValues ? (
        <div className="space-y-4">
          <div className="flex flex-col">
            <span className="text-xs font-medium text-obsidian-400 dark:text-frosted-100 opacity-70 uppercase tracking-tight">
              Current Value
            </span>
            <span className="text-2xl font-bold text-obsidian-900 dark:text-frosted-50">
              <FlowCurrency value={live.current_value} currency={displayCur} maximumFractionDigits={2} />
            </span>
            {showNative && (
              <span className="text-xs text-obsidian-400 dark:text-frosted-100 opacity-70 mt-1">
                <FlowCurrency value={live.native_current_value} currency={asset.currency} maximumFractionDigits={2} />
              </span>
            )}
          </div>

          {asset.module_type !== 'manual' && asset.module_type !== 'liability' && (
            <div className="pt-4 border-t border-white/5 space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-xs font-medium text-obsidian-400 dark:text-frosted-100 opacity-70 uppercase tracking-tight">
                  Invested
                </span>
                <span className="text-sm font-semibold text-obsidian-700 dark:text-frosted-200">
                  <FlowCurrency value={live.invested_amount} currency={displayCur} maximumFractionDigits={2} />
                </span>
              </div>

              <div className="flex justify-between items-center">
                <span className="text-xs font-medium text-obsidian-400 dark:text-frosted-100 opacity-70 uppercase tracking-tight">
                  Gain / Loss
                </span>
                <div className="flex items-center gap-2">
                  {isPositive ? (
                    <TrendingUp className="w-4 h-4 text-brand-secondary drop-shadow-[0_0_8px_rgba(16,185,129,0.5)]" />
                  ) : gain === 0 ? (
                    <Minus className="w-4 h-4 text-obsidian-400" />
                  ) : (
                    <TrendingDown className="w-4 h-4 text-brand-danger drop-shadow-[0_0_8px_rgba(239,68,68,0.5)]" />
                  )}
                  <span className={`text-sm font-bold ${
                    isPositive ? 'text-brand-secondary' : gain === 0 ? 'text-obsidian-400' : 'text-brand-danger'
                  }`}>
                    <FlowSignedCurrency value={gain} currency={displayCur} maximumFractionDigits={2} />
                    <span className="ml-1 opacity-80 text-[10px]">
                      (<FlowPercent value={gainPct} maximumFractionDigits={2} />)
                    </span>
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Module-specific Metadata */}
          {QUANTITY_TICKER_MODULE_TYPES.has(asset.module_type) && (
            <div className="pt-4 border-t border-white/5 grid grid-cols-2 gap-2">
               <div className="flex flex-col">
                <span className="text-[10px] uppercase opacity-50">
                  {asset.module_type === 'mutual_fund' ? 'Scheme' : 'Symbol'}
                </span>
                <span className="text-xs font-mono font-bold">
                  {yahooUrl ? (
                    <a
                      href={yahooUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      title={`Open ${yahooTicker} on Yahoo Finance`}
                      className="hover:underline text-brand-primary"
                      onClick={(e) => e.stopPropagation()}
                    >
                      {symbolLabel}
                    </a>
                  ) : (
                    symbolLabel
                  )}
                </span>
               </div>
               <div className="flex flex-col text-right">
                <span className="text-[10px] uppercase opacity-50">
                  {asset.module_type === 'mutual_fund' ? 'Units' : 'Qty'}
                </span>
                <span className="text-xs font-medium">{String(metadata.quantity ?? '')}</span>
               </div>
               {live.unit_price != null && live.unit_price > 0 && (
                 <div className="col-span-2 flex justify-between text-[11px] pt-1 border-t border-white/5">
                   <span className="opacity-50 uppercase text-[10px]">
                     {asset.module_type === 'mutual_fund' ? 'Latest NAV' : 'Latest price'}
                   </span>
                   <span className="font-mono font-semibold">
                     <FlowCurrency value={live.unit_price} currency={asset.currency} maximumFractionDigits={4} />
                   </span>
                 </div>
               )}
            </div>
          )}

          {asset.module_type === 'crypto' && (
            <div className="pt-4 border-t border-white/5 grid grid-cols-2 gap-2">
               <div className="flex flex-col">
                <span className="text-[10px] uppercase opacity-50">Coin</span>
                <span className="text-xs font-mono font-bold uppercase">{String(metadata.coin_id ?? '')}</span>
               </div>
               <div className="flex flex-col text-right">
                <span className="text-[10px] uppercase opacity-50">Qty</span>
                <span className="text-xs font-medium">{String(metadata.quantity ?? '')}</span>
               </div>
            </div>
          )}
        </div>
      ) : (
        <div className="py-4 text-center text-xs text-obsidian-400 italic">
          {isValuesLoading || !valuesReady ? (
            <div className="flex items-center justify-center gap-2">
              <Loader2 className="w-3 h-3 animate-spin" />
              Syncing...
            </div>
          ) : (
            'No active value feed'
          )}
        </div>
      )}
    </motion.div>
  );
};

export default AssetCard;
