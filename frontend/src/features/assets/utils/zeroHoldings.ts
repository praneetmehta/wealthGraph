import type { Asset } from '@app-types/asset';
import type { AssetValue } from '../services/assetService';

export type AssetWithLive = Asset & { live?: AssetValue };

/** True when the position has no current market value (sold out / empty). */
export function isZeroHolding(asset: AssetWithLive): boolean {
  const native = asset.live?.native_current_value;
  const display = asset.live?.current_value;
  if (native != null) return Math.abs(native) < 1e-6;
  if (display != null) return Math.abs(display) < 1e-6;

  const meta = asset.asset_metadata ?? {};
  const qty = meta.quantity;
  if (typeof qty === 'number' && !Number.isNaN(qty)) return qty <= 0;

  const balance = meta.balance;
  if (typeof balance === 'number' && !Number.isNaN(balance)) return Math.abs(balance) < 1e-6;

  return false;
}

export function filterZeroHoldings<T extends AssetWithLive>(assets: T[], hide: boolean): T[] {
  if (!hide) return assets;
  return assets.filter((a) => !isZeroHolding(a));
}
