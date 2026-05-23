/** Default hero toggle currencies for new users. */
export const DEFAULT_DISPLAY_CURRENCIES = ['EUR', 'INR', 'USD'] as const;

export type DisplayCurrencyCode = (typeof DEFAULT_DISPLAY_CURRENCIES)[number] | string;

export const COMMON_CURRENCY_OPTIONS: Array<{ code: string; label: string; symbol: string }> = [
  { code: 'EUR', label: 'Euro', symbol: '€' },
  { code: 'USD', label: 'US Dollar', symbol: '$' },
  { code: 'INR', label: 'Indian Rupee', symbol: '₹' },
  { code: 'GBP', label: 'British Pound', symbol: '£' },
  { code: 'AED', label: 'UAE Dirham', symbol: 'د.إ' },
  { code: 'JPY', label: 'Japanese Yen', symbol: '¥' },
  { code: 'CHF', label: 'Swiss Franc', symbol: 'Fr' },
  { code: 'CAD', label: 'Canadian Dollar', symbol: 'C$' },
  { code: 'AUD', label: 'Australian Dollar', symbol: 'A$' },
  { code: 'SGD', label: 'Singapore Dollar', symbol: 'S$' },
  { code: 'CNY', label: 'Chinese Yuan', symbol: '¥' },
  { code: 'HKD', label: 'Hong Kong Dollar', symbol: 'HK$' },
];
