import usePrivacyModeStore from '@store/usePrivacyModeStore';

export const PRIVACY_MASK = '***';

export function isPrivacyModeActive(): boolean {
  return usePrivacyModeStore.getState().privacyMode;
}

/** Mask formatted currency/number strings when privacy mode is on. */
export function privacyMask(formatted: string): string {
  return isPrivacyModeActive() ? PRIVACY_MASK : formatted;
}

export function formatPlainNumber(
  value: number,
  options?: Intl.NumberFormatOptions,
): string {
  if (isPrivacyModeActive()) return PRIVACY_MASK;
  return value.toLocaleString(undefined, options);
}

export function formatCount(value: number): string {
  if (isPrivacyModeActive()) return PRIVACY_MASK;
  return String(value);
}
