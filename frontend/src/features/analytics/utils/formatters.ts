import { PRIVACY_MASK, isPrivacyModeActive } from '@/utils/privacyDisplay';

type DateInput = string | number | Date;

function toDate(input: DateInput): Date {
  return input instanceof Date ? input : new Date(input);
}

function parseTimestamps(timestamps: DateInput[]): Date[] {
  return timestamps
    .map(toDate)
    .filter(d => !Number.isNaN(d.getTime()));
}

/** Pick axis label format from the actual time span covered by the series. */
export function axisDateFormatOptions(timestamps: DateInput[]): Intl.DateTimeFormatOptions {
  const dates = parseTimestamps(timestamps);
  if (dates.length === 0) {
    return { month: 'short', day: 'numeric' };
  }

  const times = dates.map(d => d.getTime());
  const spanDays = (Math.max(...times) - Math.min(...times)) / 86_400_000;

  if (spanDays <= 1) {
    return { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' };
  }
  if (spanDays <= 45) {
    return { month: 'short', day: 'numeric' };
  }

  const years = new Set(dates.map(d => d.getFullYear()));
  if (years.size > 1 || spanDays > 365) {
    return { month: 'short', year: '2-digit' };
  }

  return { month: 'short', day: 'numeric' };
}

export function fmtValue(v: number, currency = 'USD'): string {
  if (isPrivacyModeActive()) return PRIVACY_MASK;
  const abs = Math.abs(v);
  if (abs >= 1_000) {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
      notation: abs >= 1_000_000 ? 'compact' : 'standard',
      maximumFractionDigits: abs >= 1_000_000 ? 1 : 0,
    }).format(v);
  }
  return fmtCurrency(v, currency);
}

export function fmtCurrency(v: number, currency = 'USD'): string {
  if (isPrivacyModeActive()) return PRIVACY_MASK;
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(v);
}

export function fmtAxisDate(ts: DateInput, timestamps: DateInput[]): string {
  const opts = axisDateFormatOptions(timestamps);
  return toDate(ts).toLocaleDateString('en-US', opts);
}

/** Recharts tickFormatter bound to a fixed timestamp series. */
export function createAxisDateFormatter(timestamps: DateInput[]): (ts: DateInput) => string {
  const opts = axisDateFormatOptions(timestamps);
  return (ts: DateInput) => toDate(ts).toLocaleDateString('en-US', opts);
}

/** Compact labels for sparkline bars beneath each column. */
export function fmtSparklineLabel(ts: DateInput, timestamps: DateInput[]): string {
  const dates = parseTimestamps(timestamps);
  const spanDays = dates.length > 1
    ? (Math.max(...dates.map(d => d.getTime())) - Math.min(...dates.map(d => d.getTime()))) / 86_400_000
    : 0;

  const d = toDate(ts);
  if (spanDays <= 1) {
    return d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' }).toUpperCase();
  }
  if (spanDays <= 45) {
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }).toUpperCase();
  }
  return d.toLocaleDateString('en-US', { month: 'short', year: '2-digit' }).toUpperCase();
}

export function fmtMonthLabel(month: string): string {
  const [year, mon] = month.split('-');
  const d = new Date(Number(year), Number(mon) - 1, 1);
  return d.toLocaleDateString('en-US', { month: 'short', year: '2-digit' });
}
