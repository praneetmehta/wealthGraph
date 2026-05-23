import { YFINANCE_MODULE_TYPES } from '@/constants/assetTaxonomy';

/** Build a Yahoo Finance quote page URL for a ticker symbol. */
export function getYahooFinanceQuoteUrl(ticker: string): string {
  const normalized = ticker.trim().toUpperCase();
  if (!normalized) return '';
  return `https://finance.yahoo.com/quote/${encodeURIComponent(normalized)}/`;
}

/** Ticker symbol when this asset can be opened on Yahoo Finance, else null. */
export function resolveAssetYahooFinanceTicker(
  moduleType: string,
  metadata: Record<string, unknown>,
): string | null {
  if (!YFINANCE_MODULE_TYPES.has(moduleType)) return null;
  const ticker = String(metadata.ticker ?? '').trim().toUpperCase();
  return ticker || null;
}

/** Yahoo Finance quote URL for yfinance-backed assets, else null. */
export function resolveAssetYahooFinanceUrl(
  moduleType: string,
  metadata: Record<string, unknown>,
): string | null {
  const ticker = resolveAssetYahooFinanceTicker(moduleType, metadata);
  return ticker ? getYahooFinanceQuoteUrl(ticker) : null;
}
