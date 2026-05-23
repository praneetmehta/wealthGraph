import React from 'react';
import {
  Loader2, Check, AlertTriangle, Sparkles, Wand2, EyeOff, Eye, Ban,
  ArrowRight, RefreshCw, ChevronDown, ChevronUp,
  CheckCheck, XCircle, Pencil,
} from 'lucide-react';
import csvImportService, {
  type BulkActionSuggestion,
  type CsvAnalyzeProgress,
  type CsvAnalyzeResolution,
  type CsvImportStudioAnalyzeResponse,
  type CsvImportStudioPreviewResponse,
  type CsvImportCommitResponse,
  type ImportField,
  type ImportStudioRow,
  type RowKind,
  type StudioRowOverride,
} from '../services/csvImportService';
import CsvImportAnalyzeProgress from './CsvImportAnalyzeProgress';

const FIELD_OPTIONS: { value: ImportField; label: string; short: string }[] = [
  { value: 'skip', label: 'Skip', short: '—' },
  { value: 'trade_date', label: 'Investment date', short: 'Date' },
  { value: 'ticker', label: 'Ticker / symbol', short: 'Ticker' },
  { value: 'security_name', label: 'Company / security name', short: 'Name' },
  { value: 'coin_id', label: 'Coin ID', short: 'Coin' },
  { value: 'quantity', label: 'Quantity', short: 'Qty' },
  { value: 'buy_price', label: 'Price / unit', short: 'Price' },
  { value: 'currency', label: 'Currency', short: 'Ccy' },
  { value: 'transaction_type', label: 'Buy / sell', short: 'Side' },
  { value: 'module_type', label: 'Asset type', short: 'Type' },
  { value: 'note', label: 'Note', short: 'Note' },
];

const FIELD_LABEL = Object.fromEntries(FIELD_OPTIONS.map((o) => [o.value, o.label])) as Record<ImportField, string>;
const FIELD_SHORT = Object.fromEntries(FIELD_OPTIONS.map((o) => [o.value, o.short])) as Record<ImportField, string>;

const FIELD_HEADER_COLOR: Partial<Record<ImportField, string>> = {
  trade_date: 'text-sky-300 border-sky-500/30 bg-sky-500/10',
  ticker: 'text-violet-300 border-violet-500/30 bg-violet-500/10',
  security_name: 'text-violet-300 border-violet-500/30 bg-violet-500/10',
  coin_id: 'text-violet-300 border-violet-500/30 bg-violet-500/10',
  quantity: 'text-emerald-300 border-emerald-500/30 bg-emerald-500/10',
  buy_price: 'text-emerald-300 border-emerald-500/30 bg-emerald-500/10',
  currency: 'text-amber-300 border-amber-500/30 bg-amber-500/10',
  transaction_type: 'text-cyan-300 border-cyan-500/30 bg-cyan-500/10',
  module_type: 'text-fuchsia-300 border-fuchsia-500/30 bg-fuchsia-500/10',
  note: 'text-neutral-300 border-white/10 bg-white/[0.04]',
};

const ColumnFieldSelect: React.FC<{
  value: ImportField;
  onChange: (field: ImportField) => void;
  compact?: boolean;
  className?: string;
}> = ({ value, onChange, compact, className }) => (
  <select
    value={value}
    onChange={(e) => onChange(e.target.value as ImportField)}
    className={
      className ?? (
        compact
          ? 'w-full mt-0.5 px-1 py-0.5 rounded text-[9px] bg-neutral-900/90 border border-white/10 text-white'
          : 'w-32 px-2 py-1 rounded text-[11px] bg-neutral-900 border border-white/10 text-white shrink-0'
      )
    }
    onClick={(e) => e.stopPropagation()}
  >
    {FIELD_OPTIONS.map((opt) => (
      <option key={opt.value} value={opt.value}>{compact ? opt.short : opt.label}</option>
    ))}
  </select>
);

const ROW_KIND_STYLE: Record<RowKind, string> = {
  trade: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/20',
  fee: 'text-red-300 bg-red-500/10 border-red-500/20',
  cash: 'text-amber-300 bg-amber-500/10 border-amber-500/20',
  dividend: 'text-sky-300 bg-sky-500/10 border-sky-500/20',
  unknown: 'text-neutral-400 bg-white/5 border-white/10',
};

const METHOD_BADGE: Record<string, string> = {
  rule: 'Rule',
  pattern: 'Pattern',
  heuristic: 'Guess',
  unmapped: '',
};

type RowFilter = 'all' | 'included' | 'excluded' | 'issues';

const MANY_COLUMNS_THRESHOLD = 7;

const IMPORTABLE_MODULE_TYPES = ['stock', 'etf', 'mutual_fund', 'crypto', 'commodities'] as const;

const MODULE_TYPE_OPTIONS: { value: typeof IMPORTABLE_MODULE_TYPES[number]; label: string }[] = [
  { value: 'stock', label: 'Stocks' },
  { value: 'etf', label: 'ETFs' },
  { value: 'mutual_fund', label: 'Mutual funds' },
  { value: 'crypto', label: 'Crypto' },
  { value: 'commodities', label: 'Commodities' },
];

interface CsvImportStudioProps {
  initial: CsvImportStudioAnalyzeResponse;
  onBack: () => void;
  onComplete: (result: CsvImportCommitResponse) => void;
}

function rawRowsFromStudio(data: CsvImportStudioAnalyzeResponse): Record<string, string>[] {
  return data.rows.map((r) => r.original);
}

function fieldForColumn(mapping: Record<string, ImportField>, col: string): ImportField {
  return mapping[col] ?? 'skip';
}

function applyOverrideToRow(row: ImportStudioRow, override?: StudioRowOverride): ImportStudioRow {
  if (!override) return row;
  const parsed = { ...row.parsed };
  if (override.identifier !== undefined) parsed.identifier = override.identifier || null;
  if (override.quantity !== undefined) parsed.quantity = override.quantity;
  if (override.price_per_unit !== undefined) parsed.price_per_unit = override.price_per_unit;
  if (override.currency !== undefined) parsed.currency = override.currency;
  if (override.trade_date !== undefined) parsed.trade_date = override.trade_date || null;
  if (override.transaction_type !== undefined) parsed.transaction_type = override.transaction_type;
  if (override.module_type !== undefined) parsed.module_type = override.module_type;
  if (override.note !== undefined) parsed.note = override.note;
  if (override.identifier !== undefined && override.identifier.trim()) {
    const trimmed = override.identifier.trim();
    const moduleType = override.module_type ?? parsed.module_type;
    parsed.identifier = moduleType === 'mutual_fund' && /^\d+$/.test(trimmed)
      ? trimmed
      : trimmed.toUpperCase();
    parsed.identifier_source = 'manual';
    parsed.identifier_confidence = 1;
  }
  return { ...row, parsed };
}

function hasTradeIdentifier(parsed: ImportStudioRow['parsed']): boolean {
  if (parsed.identifier?.trim()) return true;
  const display = parsed.identifier_display?.trim();
  return Boolean(display) && (
    parsed.identifier_source === 'unresolved_name'
    || parsed.identifier_source === 'isin_pending'
    || parsed.identifier_source === 'unresolved_scheme'
  );
}

/** Mirror backend _validation_issues — no API needed for manual row fixes. */
function revalidationIssues(
  parsed: ImportStudioRow['parsed'],
  rowKind: RowKind,
  previousIssues: string[] = [],
  defaultCurrency = '',
  defaultModuleType = '',
  defaultTradeDate = '',
): string[] {
  const issues = previousIssues.filter((i) => i.startsWith('Low confidence'));
  if (rowKind === 'fee' || rowKind === 'cash' || rowKind === 'dividend') {
    issues.push(`Classified as ${rowKind} — drop row or fix column mapping`);
    return issues;
  }
  if (rowKind === 'unknown') {
    issues.push('Unclassified row — not a trade');
    return issues;
  }
  if (rowKind !== 'trade') return issues;

  const hasIdentity = hasTradeIdentifier(parsed);
  const hasTicker = Boolean(parsed.identifier?.trim());
  const isMutualFund = parsed.module_type === 'mutual_fund';
  if (hasIdentity && !hasTicker) {
    if (
      parsed.identifier_source === 'unresolved_name'
      || parsed.identifier_source === 'isin_pending'
      || parsed.identifier_source === 'unresolved_scheme'
    ) {
      issues.push(isMutualFund ? 'Unresolved scheme — lookup failed' : 'Unresolved ticker — lookup failed');
    } else {
      issues.push(isMutualFund ? 'Missing scheme code or fund name' : 'Missing ticker or security name');
    }
  } else if (!hasIdentity) {
    issues.push(isMutualFund ? 'Missing scheme code or fund name' : 'Missing ticker or security name');
  }
  if (parsed.quantity == null || parsed.quantity <= 0) issues.push('Missing or invalid quantity');
  if (parsed.price_per_unit == null || parsed.price_per_unit <= 0) issues.push('Missing or invalid price');
  if (!parsed.trade_date && !isValidTradeDate(defaultTradeDate)) issues.push('Missing trade date');
  if (!isValidCurrencyCode(parsed.currency) && !isValidCurrencyCode(defaultCurrency)) {
    issues.push('Missing currency');
  }
  if (!isValidModuleType(parsed.module_type) && !isValidModuleType(defaultModuleType)) {
    issues.push('Missing asset type');
  }
  return issues;
}

function isValidModuleType(value: string | null | undefined): value is string {
  return !!value && IMPORTABLE_MODULE_TYPES.includes(value as typeof IMPORTABLE_MODULE_TYPES[number]);
}

function isValidCurrencyCode(value: string | null | undefined): value is string {
  return !!value && /^[A-Z]{3}$/i.test(value.trim());
}

function isValidTradeDate(value: string | null | undefined): value is string {
  if (!value?.trim()) return false;
  const trimmed = value.trim();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) return false;
  const parsed = new Date(`${trimmed}T12:00:00`);
  return !Number.isNaN(parsed.getTime());
}

function rowTradeDate(
  row: ImportStudioRow,
  overrides: Record<number, StudioRowOverride>,
  fallbackDefault?: string,
): string | null {
  const override = overrides[row.row_number]?.trade_date;
  if (override?.trim()) return override.trim();
  const parsed = row.parsed.trade_date;
  if (parsed) return parsed;
  if (isValidTradeDate(fallbackDefault) && row.included && row.row_kind === 'trade') {
    return fallbackDefault.trim();
  }
  return null;
}

function rowNeedsTradeDate(
  row: ImportStudioRow,
  overrides: Record<number, StudioRowOverride>,
  fallbackDefault?: string,
): boolean {
  return row.included && row.row_kind === 'trade' && !rowTradeDate(row, overrides, fallbackDefault);
}

function rowCurrency(
  row: ImportStudioRow,
  overrides: Record<number, StudioRowOverride>,
  fallbackDefault?: string,
): string | null {
  const override = overrides[row.row_number]?.currency;
  if (isValidCurrencyCode(override)) return override.trim().toUpperCase();
  const parsed = row.parsed.currency;
  if (isValidCurrencyCode(parsed)) return parsed.trim().toUpperCase();
  if (isValidCurrencyCode(fallbackDefault) && row.included && row.row_kind === 'trade') {
    return fallbackDefault.trim().toUpperCase();
  }
  return null;
}

function rowNeedsCurrency(
  row: ImportStudioRow,
  overrides: Record<number, StudioRowOverride>,
  fallbackDefault?: string,
): boolean {
  return row.included && row.row_kind === 'trade' && !rowCurrency(row, overrides, fallbackDefault);
}

function rowModuleType(
  row: ImportStudioRow,
  overrides: Record<number, StudioRowOverride>,
  fallbackDefault?: string,
): string | null {
  const override = overrides[row.row_number]?.module_type;
  if (isValidModuleType(override)) return override;
  const parsed = row.parsed.module_type;
  if (isValidModuleType(parsed)) return parsed;
  if (isValidModuleType(fallbackDefault) && row.included && row.row_kind === 'trade') {
    return fallbackDefault;
  }
  return null;
}

function rowNeedsModuleType(
  row: ImportStudioRow,
  overrides: Record<number, StudioRowOverride>,
  fallbackDefault?: string,
): boolean {
  return row.included && row.row_kind === 'trade' && !rowModuleType(row, overrides, fallbackDefault);
}

function normalizeSecurityKey(value: string): string {
  return value.trim().toLowerCase().replace(/\s+/g, ' ');
}

/** Match key for bulk ticker fixes — same fund/company name or ISIN. */
function getRowSecurityKey(
  row: ImportStudioRow,
  mapping: Record<string, ImportField>,
): string | null {
  const display = row.parsed.identifier_display?.trim();
  if (display) return normalizeSecurityKey(display);

  for (const [col, field] of Object.entries(mapping)) {
    if (field !== 'security_name') continue;
    const val = (row.original[col] ?? '').trim();
    if (val) return normalizeSecurityKey(val);
  }

  for (const val of Object.values(row.original)) {
    const trimmed = (val ?? '').trim();
    if (/^[A-Z]{2}[A-Z0-9]{9}[0-9]$/i.test(trimmed)) {
      return `isin:${trimmed.toUpperCase()}`;
    }
  }
  return null;
}

function findRowsWithSecurityKey(
  rows: ImportStudioRow[],
  anchor: ImportStudioRow,
  mapping: Record<string, ImportField>,
): ImportStudioRow[] {
  const key = getRowSecurityKey(anchor, mapping);
  if (!key) return [anchor];
  return rows.filter((row) => getRowSecurityKey(row, mapping) === key);
}

function securityLabelForRow(
  row: ImportStudioRow,
  mapping: Record<string, ImportField>,
): string {
  const display = row.parsed.identifier_display?.trim();
  if (display) return display;
  for (const [col, field] of Object.entries(mapping)) {
    if (field !== 'security_name') continue;
    const val = (row.original[col] ?? '').trim();
    if (val) return val;
  }
  return `Row ${row.row_number}`;
}

/** Non-blocking preview notes (Yahoo price missing, ticker normalization, etc.). */
function isSoftPreviewIssue(issue: string): boolean {
  return (
    issue.startsWith('Low confidence')
    || issue.startsWith('Auto stock split')
    || issue.includes('Yahoo Finance')
    || issue.includes('Ticker will be saved as')
    || issue.includes('Already in portfolio')
  );
}

function isBlockingPreviewIssue(issue: string): boolean {
  return !isSoftPreviewIssue(issue);
}

/** True when a row can become an import transaction (matches backend _studio_row_to_transaction). */
function isRowImportReady(
  row: ImportStudioRow,
  overrides: Record<number, StudioRowOverride>,
  defaultCurrency: string,
  defaultModuleType: string,
  defaultTradeDate: string,
): boolean {
  if (!row.included || row.row_kind !== 'trade') return false;
  const parsed = applyOverrideToRow(row, overrides[row.row_number]).parsed;
  if (!parsed.identifier?.trim()) return false;
  if ((parsed.quantity ?? 0) <= 0) return false;
  if ((parsed.price_per_unit ?? 0) <= 0) return false;
  if (!rowTradeDate(row, overrides, defaultTradeDate)) return false;
  if (!rowCurrency(row, overrides, defaultCurrency)) return false;
  if (!rowModuleType(row, overrides, defaultModuleType)) return false;
  if (parsed.issues.some(isBlockingPreviewIssue)) return false;
  return true;
}

type IssueGroup = {
  message: string;
  blocking: boolean;
  rowNumbers: number[];
};

function summarizeStudioIssues(
  rows: ImportStudioRow[],
  overrides: Record<number, StudioRowOverride>,
): IssueGroup[] {
  const groups = new Map<string, IssueGroup>();
  for (const row of rows) {
    if (!row.included) continue;
    const issues = applyOverrideToRow(row, overrides[row.row_number]).parsed.issues;
    for (const issue of issues) {
      if (!issue.trim()) continue;
      const existing = groups.get(issue);
      if (existing) {
        existing.rowNumbers.push(row.row_number);
      } else {
        groups.set(issue, {
          message: issue,
          blocking: isBlockingPreviewIssue(issue),
          rowNumbers: [row.row_number],
        });
      }
    }
  }
  return Array.from(groups.values()).sort((a, b) => {
    if (a.blocking !== b.blocking) return a.blocking ? -1 : 1;
    return b.rowNumbers.length - a.rowNumbers.length;
  });
}

function rowHasIssue(
  row: ImportStudioRow,
  overrides: Record<number, StudioRowOverride>,
  issueMessage: string,
): boolean {
  if (!row.included) return false;
  return applyOverrideToRow(row, overrides[row.row_number]).parsed.issues.includes(issueMessage);
}

function formatRowNumberSample(rowNumbers: number[], limit = 6): string {
  if (rowNumbers.length <= limit) return rowNumbers.join(', ');
  return `${rowNumbers.slice(0, limit).join(', ')} +${rowNumbers.length - limit} more`;
}

const CsvImportStudio: React.FC<CsvImportStudioProps> = ({ initial, onBack, onComplete }) => {
  const [mapping, setMapping] = React.useState<Record<string, ImportField>>(() => {
    const m: Record<string, ImportField> = {};
    for (const s of initial.suggested_mapping) m[s.column] = s.field;
    return m;
  });
  const [studioRows, setStudioRows] = React.useState<ImportStudioRow[]>(initial.rows);
  const [bulkSuggestions, setBulkSuggestions] = React.useState<BulkActionSuggestion[]>(initial.bulk_suggestions);
  const [showAllBulkActions, setShowAllBulkActions] = React.useState(false);
  const maxVisibleBulkActions = 8;
  const visibleBulkSuggestions = showAllBulkActions
    ? bulkSuggestions
    : bulkSuggestions.slice(0, maxVisibleBulkActions);
  const [excludedRowNumbers, setExcludedRowNumbers] = React.useState<number[]>(() =>
    initial.rows.filter((r) => !r.included).map((r) => r.row_number),
  );
  const [hiddenColumns, setHiddenColumns] = React.useState<string[]>(() => {
    if (initial.columns.length <= MANY_COLUMNS_THRESHOLD) return [];
    const m: Record<string, ImportField> = {};
    for (const s of initial.suggested_mapping) m[s.column] = s.field;
    return initial.columns.filter((c) => (m[c] ?? 'skip') === 'skip');
  });
  const [rowOverrides, setRowOverrides] = React.useState<Record<number, StudioRowOverride>>({});
  const [defaultCurrency, setDefaultCurrency] = React.useState(
    () => initial.default_currency?.toUpperCase() ?? '',
  );
  const [defaultModuleType, setDefaultModuleType] = React.useState(
    () => initial.default_module_type ?? '',
  );
  const [defaultTradeDate, setDefaultTradeDate] = React.useState(() => {
    const hasTradeDateColumn = initial.suggested_mapping.some((s) => s.field === 'trade_date');
    if (!hasTradeDateColumn) {
      return new Date().toISOString().slice(0, 10);
    }
    return '';
  });
  const [fixingRowNumber, setFixingRowNumber] = React.useState<number | null>(null);
  const [importPreview, setImportPreview] = React.useState<CsvImportStudioPreviewResponse['import_preview'] | null>(null);
  const [warnings, setWarnings] = React.useState<string[]>(initial.warnings);
  const [isRefreshing, setIsRefreshing] = React.useState(false);
  const [isCommitting, setIsCommitting] = React.useState(false);
  const [commitProgress, setCommitProgress] = React.useState<CsvAnalyzeProgress | null>(null);
  const [recentImports, setRecentImports] = React.useState<CsvAnalyzeResolution[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [showMapping, setShowMapping] = React.useState(true);
  const [rowFilter, setRowFilter] = React.useState<RowFilter>('all');
  const [showIssueDetails, setShowIssueDetails] = React.useState(false);
  const [activeIssueMessage, setActiveIssueMessage] = React.useState<string | null>(null);
  const rawRows = React.useMemo(() => rawRowsFromStudio(initial), [initial]);
  const refreshTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const currencyRefreshTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const moduleRefreshTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const tradeDateRefreshTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const mappingSnapshot = React.useRef(JSON.stringify(
    Object.fromEntries(initial.suggested_mapping.map((s) => [s.column, s.field])),
  ));

  const mappedColumns = React.useMemo(
    () => initial.columns.filter((c) => fieldForColumn(mapping, c) !== 'skip'),
    [initial.columns, mapping],
  );
  const unmappedColumns = React.useMemo(
    () => initial.columns.filter((c) => fieldForColumn(mapping, c) === 'skip'),
    [initial.columns, mapping],
  );

  const columnMeta = React.useMemo(() => {
    const byCol = new Map(initial.suggested_mapping.map((s) => [s.column, s]));
    return initial.columns.map((col) => byCol.get(col) ?? {
      column: col,
      field: 'skip' as ImportField,
      confidence: 0,
      reason: 'unmapped',
      detection_method: 'unmapped' as const,
      rule_based: false,
    });
  }, [initial.columns, initial.suggested_mapping]);

  const updateColumnMapping = React.useCallback((col: string, field: ImportField) => {
    setMapping((prev) => {
      const next = { ...prev, [col]: field };
      if (field !== 'skip') {
        for (const [otherCol, otherField] of Object.entries(next)) {
          if (otherCol !== col && otherField === field) {
            next[otherCol] = 'skip';
          }
        }
      }
      return next;
    });
    if (field !== 'skip') {
      setHiddenColumns((hidden) => hidden.filter((c) => c !== col));
    }
  }, []);

  const visibleColumns = React.useMemo(
    () => initial.columns.filter((c) => !hiddenColumns.includes(c)),
    [initial.columns, hiddenColumns],
  );

  const skippedHiddenCount = unmappedColumns.filter((c) => hiddenColumns.includes(c)).length;
  const hideUnmappedColumns = unmappedColumns.length > 0 && skippedHiddenCount === unmappedColumns.length;

  const hasCurrencyColumn = React.useMemo(
    () => Object.values(mapping).some((field) => field === 'currency'),
    [mapping],
  );

  const hasTradeDateColumn = React.useMemo(
    () => Object.values(mapping).some((field) => field === 'trade_date'),
    [mapping],
  );

  const prevHasCurrencyColumn = React.useRef(hasCurrencyColumn);
  React.useEffect(() => {
    if (prevHasCurrencyColumn.current && !hasCurrencyColumn) {
      setDefaultCurrency('');
    }
    prevHasCurrencyColumn.current = hasCurrencyColumn;
  }, [hasCurrencyColumn]);

  const prevHasTradeDateColumn = React.useRef(hasTradeDateColumn);
  React.useEffect(() => {
    if (prevHasTradeDateColumn.current && !hasTradeDateColumn) {
      setDefaultTradeDate(new Date().toISOString().slice(0, 10));
    }
    if (!prevHasTradeDateColumn.current && hasTradeDateColumn) {
      setDefaultTradeDate('');
    }
    prevHasTradeDateColumn.current = hasTradeDateColumn;
  }, [hasTradeDateColumn]);

  const buildRequest = React.useCallback(() => ({
    mapping,
    rows: rawRows,
    excluded_row_numbers: excludedRowNumbers,
    hidden_columns: hiddenColumns,
    row_overrides: Object.fromEntries(
      Object.entries(rowOverrides).map(([k, v]) => [String(k), v]),
    ),
    default_currency: isValidCurrencyCode(defaultCurrency) ? defaultCurrency.trim().toUpperCase() : undefined,
    default_module_type: isValidModuleType(defaultModuleType) ? defaultModuleType : undefined,
    default_trade_date: isValidTradeDate(defaultTradeDate) ? defaultTradeDate.trim() : undefined,
  }), [mapping, rawRows, excludedRowNumbers, hiddenColumns, rowOverrides, defaultCurrency, defaultModuleType, defaultTradeDate]);

  const applyPreviewResult = React.useCallback((result: CsvImportStudioPreviewResponse) => {
    setStudioRows((prev) => {
      const inclusion = new Map(prev.map((r) => [r.row_number, r.included]));
      return result.studio_rows.map((row) => ({
        ...row,
        included: inclusion.get(row.row_number) ?? row.included,
      }));
    });
    setBulkSuggestions(result.bulk_suggestions);
    setImportPreview(result.import_preview);
    setWarnings(result.warnings);
  }, []);

  const refreshPreview = React.useCallback(async () => {
    setIsRefreshing(true);
    setError(null);
    try {
      const result = await csvImportService.previewStudio(buildRequest());
      applyPreviewResult(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to refresh preview');
    } finally {
      setIsRefreshing(false);
    }
  }, [buildRequest, applyPreviewResult]);

  const prevMappingRef = React.useRef(mapping);

  React.useEffect(() => {
    const prev = prevMappingRef.current;
    const newlyMapped = initial.columns.filter(
      (col) => (prev[col] ?? 'skip') === 'skip' && fieldForColumn(mapping, col) !== 'skip',
    );
    if (newlyMapped.length > 0) {
      setHiddenColumns((hidden) => hidden.filter((col) => !newlyMapped.includes(col)));
    }
    prevMappingRef.current = mapping;
  }, [mapping, initial.columns]);

  React.useEffect(() => {
    const mappingKey = JSON.stringify(mapping);
    if (mappingKey === mappingSnapshot.current) return;
    mappingSnapshot.current = mappingKey;
    if (refreshTimer.current) clearTimeout(refreshTimer.current);
    refreshTimer.current = setTimeout(() => { void refreshPreview(); }, 400);
    return () => { if (refreshTimer.current) clearTimeout(refreshTimer.current); };
  }, [mapping, refreshPreview]);

  const currencyPreviewBootstrapped = React.useRef(false);
  React.useEffect(() => {
    if (!currencyPreviewBootstrapped.current) {
      currencyPreviewBootstrapped.current = true;
      return;
    }
    if (!isValidCurrencyCode(defaultCurrency)) return;
    if (currencyRefreshTimer.current) clearTimeout(currencyRefreshTimer.current);
    currencyRefreshTimer.current = setTimeout(() => { void refreshPreview(); }, 400);
    return () => { if (currencyRefreshTimer.current) clearTimeout(currencyRefreshTimer.current); };
  }, [defaultCurrency, refreshPreview]);

  const modulePreviewBootstrapped = React.useRef(false);
  React.useEffect(() => {
    if (!modulePreviewBootstrapped.current) {
      modulePreviewBootstrapped.current = true;
      return;
    }
    if (!isValidModuleType(defaultModuleType)) return;
    if (moduleRefreshTimer.current) clearTimeout(moduleRefreshTimer.current);
    moduleRefreshTimer.current = setTimeout(() => { void refreshPreview(); }, 400);
    return () => { if (moduleRefreshTimer.current) clearTimeout(moduleRefreshTimer.current); };
  }, [defaultModuleType, refreshPreview]);

  const tradeDatePreviewBootstrapped = React.useRef(false);
  React.useEffect(() => {
    if (!tradeDatePreviewBootstrapped.current) {
      tradeDatePreviewBootstrapped.current = true;
      return;
    }
    if (!isValidTradeDate(defaultTradeDate)) return;
    if (tradeDateRefreshTimer.current) clearTimeout(tradeDateRefreshTimer.current);
    tradeDateRefreshTimer.current = setTimeout(() => { void refreshPreview(); }, 400);
    return () => { if (tradeDateRefreshTimer.current) clearTimeout(tradeDateRefreshTimer.current); };
  }, [defaultTradeDate, refreshPreview]);

  // Run the import preview once after mount (dedup + Yahoo price check are not run during
  // analyze). Guard with a ref so this fires exactly once regardless of how many times
  // refreshPreview's identity changes due to state updates.
  const initialPreviewFired = React.useRef(false);
  React.useEffect(() => {
    if (initialPreviewFired.current) return;
    initialPreviewFired.current = true;
    void refreshPreview();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshPreview]);

  const applyPatchToMatchingRows = React.useCallback((
    anchorRowNumber: number,
    patch: Partial<StudioRowOverride>,
    scope: 'single' | 'matching' = 'matching',
  ): number => {
    const anchor = studioRows.find((r) => r.row_number === anchorRowNumber);
    if (!anchor) return 0;

    const normalizedPatch = { ...patch };
    if (typeof normalizedPatch.identifier === 'string') {
      const trimmed = normalizedPatch.identifier.trim();
      const moduleType = normalizedPatch.module_type
        ?? anchor.parsed.module_type
        ?? defaultModuleType;
      normalizedPatch.identifier = moduleType === 'mutual_fund' && /^\d+$/.test(trimmed)
        ? trimmed
        : trimmed.toUpperCase();
    }

    const targets = scope === 'matching'
      ? findRowsWithSecurityKey(studioRows, anchor, mapping)
      : [anchor];

    setRowOverrides((prev) => {
      const next = { ...prev };
      for (const row of targets) {
        const merged = { ...next[row.row_number], ...normalizedPatch };
        const cleaned = Object.fromEntries(
          Object.entries(merged).filter(([, v]) => v !== '' && v !== undefined),
        ) as StudioRowOverride;
        next[row.row_number] = cleaned;
      }

      setStudioRows((rows) => rows.map((row) => {
        if (!targets.some((target) => target.row_number === row.row_number)) return row;
        const merged = applyOverrideToRow(row, next[row.row_number]);
        const issues = revalidationIssues(
          merged.parsed,
          row.row_kind,
          row.parsed.issues,
          defaultCurrency,
          defaultModuleType,
          defaultTradeDate,
        );
        return { ...merged, parsed: { ...merged.parsed, issues } };
      }));

      return next;
    });

    setImportPreview(null);
    void refreshPreview();
    return targets.length;
  }, [studioRows, mapping, defaultCurrency, defaultModuleType, defaultTradeDate, refreshPreview]);

  const dropAllIssueRows = () => {
    studioRows.filter((r) =>
      r.included && !isRowImportReady(r, rowOverrides, defaultCurrency, defaultModuleType, defaultTradeDate),
    ).forEach((r) => setRowIncluded(r.row_number, false));
    setFixingRowNumber(null);
  };

  const setRowIncluded = (rowNumber: number, included: boolean) => {
    setStudioRows((rows) => rows.map((r) => (
      r.row_number === rowNumber ? { ...r, included } : r
    )));
    setExcludedRowNumbers((prev) => {
      if (included) return prev.filter((n) => n !== rowNumber);
      if (prev.includes(rowNumber)) return prev;
      return [...prev, rowNumber];
    });
    setRowOverrides((prev) => ({
      ...prev,
      [rowNumber]: { ...prev[rowNumber], included },
    }));
  };

  const applyBulk = (suggestion: BulkActionSuggestion) => {
    if (suggestion.action_type === 'hide_column') {
      setHiddenColumns((prev) => Array.from(new Set([...prev, ...suggestion.affected_columns])));
      return;
    }
    const toExclude = suggestion.affected_row_numbers;
    setStudioRows((rows) => rows.map((r) => (
      toExclude.includes(r.row_number) ? { ...r, included: false } : r
    )));
    setExcludedRowNumbers((prev) => Array.from(new Set([...prev, ...toExclude])));
  };

  const toggleColumnHidden = (col: string) => {
    setHiddenColumns((prev) => (
      prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]
    ));
  };

  const hideSkippedColumns = () => {
    setHiddenColumns((prev) => Array.from(new Set([...prev, ...unmappedColumns])));
  };

  const showSkippedColumns = () => {
    setHiddenColumns((prev) => prev.filter((c) => !unmappedColumns.includes(c)));
  };

  const rowsNeedingCurrency = studioRows.filter((r) => rowNeedsCurrency(r, rowOverrides, defaultCurrency));
  const rowsNeedingModuleType = studioRows.filter((r) => rowNeedsModuleType(r, rowOverrides, defaultModuleType));
  const rowsNeedingTradeDate = studioRows.filter((r) => rowNeedsTradeDate(r, rowOverrides, defaultTradeDate));
  const includedCount = studioRows.filter((r) => r.included).length;
  const showDefaultCurrencyPrompt = !hasCurrencyColumn && includedCount > 0;
  const showDefaultTradeDatePrompt = !hasTradeDateColumn && includedCount > 0;
  const readyCount = studioRows.filter((r) =>
    isRowImportReady(r, rowOverrides, defaultCurrency, defaultModuleType, defaultTradeDate),
  ).length;
  const notReadyCount = studioRows.filter((r) =>
    r.included && !isRowImportReady(r, rowOverrides, defaultCurrency, defaultModuleType, defaultTradeDate),
  ).length;
  const issueCount = notReadyCount;
  const importableCount = readyCount;
  const issueGroups = React.useMemo(
    () => summarizeStudioIssues(studioRows, rowOverrides),
    [studioRows, rowOverrides],
  );
  const blockingIssueGroups = issueGroups.filter((g) => g.blocking);
  const warningIssueGroups = issueGroups.filter((g) => !g.blocking);
  const warningRowCount = studioRows.filter((r) => {
    if (!r.included) return false;
    if (!isRowImportReady(r, rowOverrides, defaultCurrency, defaultModuleType, defaultTradeDate)) return false;
    return applyOverrideToRow(r, rowOverrides[r.row_number]).parsed.issues.some(isSoftPreviewIssue);
  }).length;
  const hardPreviewErrors = importPreview?.errors ?? [];
  const filteredRows = React.useMemo(() => {
    if (activeIssueMessage) {
      return studioRows.filter((r) => rowHasIssue(r, rowOverrides, activeIssueMessage));
    }
    switch (rowFilter) {
      case 'included':
        return studioRows.filter((r) => r.included);
      case 'excluded':
        return studioRows.filter((r) => !r.included);
      case 'issues':
        return studioRows.filter((r) =>
          r.included && !isRowImportReady(r, rowOverrides, defaultCurrency, defaultModuleType, defaultTradeDate),
        );
      default:
        return studioRows;
    }
  }, [studioRows, rowFilter, defaultCurrency, defaultModuleType, defaultTradeDate, rowOverrides, activeIssueMessage]);

  const focusIssueGroup = (message: string, blocking: boolean) => {
    setActiveIssueMessage(message);
    setRowFilter(blocking ? 'issues' : 'all');
    setShowIssueDetails(true);
  };

  const clearIssueFocus = () => {
    setActiveIssueMessage(null);
    setRowFilter('all');
  };

  React.useEffect(() => {
    if (issueGroups.length > 0 || hardPreviewErrors.length > 0) {
      setShowIssueDetails(true);
    }
  }, [issueGroups.length, hardPreviewErrors.length]);

  const handleCommit = async () => {
    if (rowsNeedingModuleType.length > 0) {
      setError(`Choose an asset type for ${rowsNeedingModuleType.length} row(s) before importing.`);
      return;
    }
    if (rowsNeedingCurrency.length > 0 || showDefaultCurrencyPrompt) {
      if (!isValidCurrencyCode(defaultCurrency)) {
        setError(
          hasCurrencyColumn
            ? `Set a default currency for ${rowsNeedingCurrency.length} row(s) before importing.`
            : 'Set a default currency — no currency column is mapped.',
        );
        return;
      }
    }
    if (rowsNeedingTradeDate.length > 0 || showDefaultTradeDatePrompt) {
      if (!isValidTradeDate(defaultTradeDate)) {
        setError(
          hasTradeDateColumn
            ? `Set a default trade date for ${rowsNeedingTradeDate.length} row(s) before importing.`
            : 'Set a default trade date — no date column is mapped.',
        );
        return;
      }
    }
    if (issueCount > 0) {
      setError(`Fix or drop ${issueCount} not-ready row(s) before importing.`);
      setRowFilter('issues');
      return;
    }
    setIsCommitting(true);
    setError(null);
    setCommitProgress({ phase: 'validating', progress: 0, message: 'Starting import…' });
    setRecentImports([]);
    try {
      const result = await csvImportService.commitStudioWithProgress(buildRequest(), (progress) => {
        setCommitProgress(progress);
        if (progress.phase === 'importing' && progress.lookup_label) {
          setRecentImports((prev) => {
            const next = [{
              label: progress.lookup_label!,
              ticker: progress.resolved_ticker ?? null,
            }, ...prev.filter((item) => item.label !== progress.lookup_label)];
            return next.slice(0, 6);
          });
        }
      });
      onComplete(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Import failed');
    } finally {
      setIsCommitting(false);
      setCommitProgress(null);
      setRecentImports([]);
    }
  };

  const applyDefaultModuleTypeForAll = () => {
    if (!isValidModuleType(defaultModuleType)) {
      setError('Choose an asset type (e.g. Stocks or Mutual funds).');
      return;
    }
    setError(null);
    void refreshPreview();
  };

  const applyDefaultCurrencyForAll = () => {
    const code = defaultCurrency.trim().toUpperCase();
    if (!isValidCurrencyCode(code)) {
      setError('Enter a valid 3-letter currency code (e.g. USD, EUR).');
      return;
    }
    setError(null);
    void refreshPreview();
  };

  const applyDefaultTradeDateForAll = () => {
    if (!isValidTradeDate(defaultTradeDate)) {
      setError('Enter a valid trade date (YYYY-MM-DD).');
      return;
    }
    setError(null);
    void refreshPreview();
  };

  const rowFilters: { id: RowFilter; label: string; count: number }[] = [
    { id: 'all', label: 'All', count: studioRows.length },
    { id: 'included', label: 'Included', count: includedCount },
    { id: 'excluded', label: 'Excluded', count: studioRows.length - includedCount },
    { id: 'issues', label: 'Not ready', count: issueCount },
  ];

  const needsSetup = rowsNeedingCurrency.length > 0
    || showDefaultCurrencyPrompt
    || rowsNeedingModuleType.length > 0
    || rowsNeedingTradeDate.length > 0
    || showDefaultTradeDatePrompt;

  return (
    <div className="relative flex flex-col flex-1 min-h-0 gap-3">
      {isCommitting && (
        <div className="absolute inset-0 z-30 flex items-center justify-center rounded-xl bg-black/75 backdrop-blur-sm px-4">
          <CsvImportAnalyzeProgress
            mode="commit"
            progress={commitProgress}
            resolutions={recentImports}
          />
        </div>
      )}

      {/* Single error banner */}
      {error && (
        <div className="flex items-start gap-2 rounded-xl px-3 py-2.5 text-sm text-red-300 bg-red-500/10 border border-red-500/20">
          <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Setup — currency + asset type in one compact strip */}
      {needsSetup && (
        <div className="rounded-xl px-3 py-3 bg-amber-500/[0.07] border border-amber-500/20 flex flex-wrap items-center gap-x-6 gap-y-2.5">
          <span className="flex items-center gap-1.5 text-[11px] font-semibold text-amber-300/90">
            <AlertTriangle className="w-3.5 h-3.5" />
            Setup needed
          </span>

          {(rowsNeedingCurrency.length > 0 || showDefaultCurrencyPrompt) && (
            <div className="flex items-center gap-2">
              <span className="text-[11px] text-amber-200/70">
                {hasCurrencyColumn ? `Currency for ${rowsNeedingCurrency.length} row(s)` : 'Default currency'}
              </span>
              <input
                type="text"
                value={defaultCurrency}
                onChange={(e) => setDefaultCurrency(e.target.value.toUpperCase().slice(0, 3))}
                placeholder="USD"
                maxLength={3}
                className="w-14 px-2 py-1 rounded-lg text-xs uppercase bg-neutral-950 border border-amber-500/30 text-white outline-none focus:ring-1 focus:ring-amber-400/40"
              />
              <button
                type="button"
                onClick={applyDefaultCurrencyForAll}
                disabled={isRefreshing}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-amber-500/20 text-amber-100 border border-amber-500/30 hover:bg-amber-500/30 disabled:opacity-50 transition-colors"
              >
                {isRefreshing ? <Loader2 className="w-3 h-3 animate-spin" /> : <Check className="w-3 h-3" />}
                Apply
              </button>
            </div>
          )}

          {(rowsNeedingTradeDate.length > 0 || showDefaultTradeDatePrompt) && (
            <div className="flex items-center gap-2">
              <span className="text-[11px] text-amber-200/70">
                {hasTradeDateColumn ? `Trade date for ${rowsNeedingTradeDate.length} row(s)` : 'Default trade date'}
              </span>
              <input
                type="date"
                value={defaultTradeDate}
                onChange={(e) => setDefaultTradeDate(e.target.value)}
                className="px-2 py-1 rounded-lg text-xs bg-neutral-950 border border-amber-500/30 text-white outline-none focus:ring-1 focus:ring-amber-400/40"
              />
              <button
                type="button"
                onClick={applyDefaultTradeDateForAll}
                disabled={isRefreshing}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-amber-500/20 text-amber-100 border border-amber-500/30 hover:bg-amber-500/30 disabled:opacity-50 transition-colors"
              >
                {isRefreshing ? <Loader2 className="w-3 h-3 animate-spin" /> : <Check className="w-3 h-3" />}
                Apply
              </button>
            </div>
          )}

          {rowsNeedingModuleType.length > 0 && (
            <div className="flex items-center gap-2">
              <span className="text-[11px] text-amber-200/70">
                Asset type for {rowsNeedingModuleType.length} row{rowsNeedingModuleType.length === 1 ? '' : 's'}
              </span>
              <select
                value={defaultModuleType}
                onChange={(e) => setDefaultModuleType(e.target.value)}
                className="px-2 py-1 rounded-lg text-xs bg-neutral-950 border border-amber-500/30 text-white outline-none focus:ring-1 focus:ring-amber-400/40"
              >
                <option value="">Select…</option>
                {MODULE_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
              <button
                type="button"
                onClick={applyDefaultModuleTypeForAll}
                disabled={isRefreshing}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-amber-500/20 text-amber-100 border border-amber-500/30 hover:bg-amber-500/30 disabled:opacity-50 transition-colors"
              >
                {isRefreshing ? <Loader2 className="w-3 h-3 animate-spin" /> : <Check className="w-3 h-3" />}
                Apply
              </button>
            </div>
          )}
        </div>
      )}

      {/* Issue summary — grouped by message so counts are explainable */}
      {(notReadyCount > 0 || warningRowCount > 0 || hardPreviewErrors.length > 0 || issueGroups.length > 0) && (
        <div className="rounded-xl px-3 py-2.5 bg-white/[0.03] border border-white/[0.06] space-y-2">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11px]">
            {notReadyCount > 0 && (
              <span className="text-amber-300/90 flex items-center gap-1">
                <AlertTriangle className="w-3 h-3 flex-shrink-0" />
                {notReadyCount} row{notReadyCount === 1 ? '' : 's'} blocked
              </span>
            )}
            {warningRowCount > 0 && (
              <span className="text-amber-200/70 flex items-center gap-1">
                <AlertTriangle className="w-3 h-3 flex-shrink-0" />
                {warningRowCount} row{warningRowCount === 1 ? '' : 's'} with warnings
              </span>
            )}
            {hardPreviewErrors.length > 0 && (
              <span className="text-red-400/90 flex items-center gap-1">
                <AlertTriangle className="w-3 h-3 flex-shrink-0" />
                {hardPreviewErrors.length} import error{hardPreviewErrors.length === 1 ? '' : 's'}
              </span>
            )}
            <button
              type="button"
              onClick={() => setShowIssueDetails((open) => !open)}
              className="text-neutral-300 underline decoration-dotted underline-offset-2 hover:text-white inline-flex items-center gap-1"
            >
              {showIssueDetails ? 'Hide details' : 'Show details'}
              {showIssueDetails ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            </button>
            {notReadyCount > 0 && (
              <button
                type="button"
                onClick={() => { clearIssueFocus(); setRowFilter('issues'); }}
                className="text-amber-200/70 underline decoration-dotted underline-offset-2 hover:text-amber-200"
              >
                View blocked rows
              </button>
            )}
            {activeIssueMessage && (
              <button
                type="button"
                onClick={clearIssueFocus}
                className="text-neutral-400 underline decoration-dotted underline-offset-2 hover:text-neutral-300"
              >
                Clear filter
              </button>
            )}
            {notReadyCount > 0 && (
              <button
                type="button"
                onClick={dropAllIssueRows}
                className="text-neutral-400 underline decoration-dotted underline-offset-2 hover:text-neutral-300"
              >
                Drop blocked rows
              </button>
            )}
          </div>

          {showIssueDetails && (
            <div className="space-y-2 pt-1 border-t border-white/[0.05]">
              {blockingIssueGroups.length > 0 && (
                <div className="space-y-1">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-red-300/80">Blocked</p>
                  <ul className="space-y-1">
                    {blockingIssueGroups.map((group) => (
                      <li key={group.message}>
                        <button
                          type="button"
                          onClick={() => focusIssueGroup(group.message, true)}
                          className="w-full text-left rounded-lg px-2 py-1.5 text-[11px] bg-red-500/[0.06] border border-red-500/15 hover:bg-red-500/10 transition-colors"
                        >
                          <span className="text-red-200/90">{group.message}</span>
                          <span className="block text-red-200/60 mt-0.5">
                            {group.rowNumbers.length} row{group.rowNumbers.length === 1 ? '' : 's'} · {formatRowNumberSample(group.rowNumbers)}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {warningIssueGroups.length > 0 && (
                <div className="space-y-1">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-amber-300/70">Warnings (can still import)</p>
                  <ul className="space-y-1 max-h-48 overflow-y-auto">
                    {warningIssueGroups.map((group) => (
                      <li key={group.message}>
                        <button
                          type="button"
                          onClick={() => focusIssueGroup(group.message, false)}
                          className="w-full text-left rounded-lg px-2 py-1.5 text-[11px] bg-amber-500/[0.05] border border-amber-500/10 hover:bg-amber-500/10 transition-colors"
                        >
                          <span className="text-amber-100/90">{group.message}</span>
                          <span className="block text-amber-200/60 mt-0.5">
                            {group.rowNumbers.length} row{group.rowNumbers.length === 1 ? '' : 's'} · {formatRowNumberSample(group.rowNumbers)}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {hardPreviewErrors.length > 0 && (
                <div className="space-y-1">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-red-300/80">Import errors</p>
                  <ul className="space-y-0.5 max-h-36 overflow-y-auto text-[11px] text-red-200/80 list-disc list-inside">
                    {hardPreviewErrors.slice(0, 20).map((entry) => (
                      <li key={entry}>{entry}</li>
                    ))}
                    {hardPreviewErrors.length > 20 && (
                      <li className="list-none text-red-200/50">+{hardPreviewErrors.length - 20} more</li>
                    )}
                  </ul>
                </div>
              )}

              {issueGroups.length === 0 && hardPreviewErrors.length === 0 && (
                <p className="text-[11px] text-neutral-500">No row issues detected.</p>
              )}
            </div>
          )}
        </div>
      )}

      {warnings.length > 0 && (
        <div className="rounded-xl px-3 py-2 text-xs text-amber-200/90 bg-amber-500/10 border border-amber-500/20">
          <p className="font-medium text-amber-100/90 mb-0.5">Review suggested</p>
          <ul className="space-y-0.5 list-disc list-inside text-amber-200/80">
            {warnings.map((w) => <li key={w}>{w}</li>)}
          </ul>
        </div>
      )}

      {/* Column mapping — prominently above the table, applies to all rows */}
      <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] overflow-hidden">
        <button
          type="button"
          onClick={() => setShowMapping((v) => !v)}
          className="w-full flex items-center justify-between gap-2 px-3 py-2.5 text-left hover:bg-white/[0.03] transition-colors"
        >
          <span className="flex items-center gap-2 text-xs font-semibold text-neutral-300">
            <Wand2 className="w-3.5 h-3.5 text-violet-400" />
            Column mapping
            <span className="font-normal text-neutral-500">
              {mappedColumns.length} of {initial.columns.length} mapped — applies to all rows
            </span>
          </span>
          {showMapping ? <ChevronUp className="w-4 h-4 text-neutral-500" /> : <ChevronDown className="w-4 h-4 text-neutral-500" />}
        </button>
        {showMapping && (
          <div className="px-3 pb-3 space-y-3 border-t border-white/[0.04]">
            {mappedColumns.length > 0 && (
              <MappingSection title="Mapped columns">
                {columnMeta
                  .filter((s) => fieldForColumn(mapping, s.column) !== 'skip')
                  .map((s) => (
                    <MappingRow
                      key={s.column}
                      suggestion={s}
                      mapping={mapping}
                      sample={initial.column_profiles.find((p) => p.column === s.column)?.sample_values[0]}
                      onChange={(field) => updateColumnMapping(s.column, field)}
                      onHide={() => toggleColumnHidden(s.column)}
                      isHidden={hiddenColumns.includes(s.column)}
                    />
                  ))}
              </MappingSection>
            )}
            {unmappedColumns.length > 0 && (
              <MappingSection title={`Skipped columns (${unmappedColumns.length})`} muted>
                {columnMeta
                  .filter((s) => fieldForColumn(mapping, s.column) === 'skip')
                  .map((s) => (
                    <MappingRow
                      key={s.column}
                      suggestion={s}
                      mapping={mapping}
                      sample={initial.column_profiles.find((p) => p.column === s.column)?.sample_values[0]}
                      onChange={(field) => updateColumnMapping(s.column, field)}
                      onHide={() => toggleColumnHidden(s.column)}
                      isHidden={hiddenColumns.includes(s.column)}
                      muted
                    />
                  ))}
              </MappingSection>
            )}
          </div>
        )}
      </div>

      {/* Bulk suggestions — compact row */}
      {bulkSuggestions.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[10px] uppercase tracking-wide text-neutral-600 mr-0.5">Quick actions</span>
          {visibleBulkSuggestions.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => applyBulk(s)}
              title={s.description}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] border border-white/10 bg-white/[0.03] text-neutral-400 hover:text-white hover:bg-white/[0.06] transition-colors"
            >
              {s.action_type === 'hide_column' ? <EyeOff className="w-3 h-3" /> : <Ban className="w-3 h-3" />}
              {s.label}
            </button>
          ))}
          {bulkSuggestions.length > maxVisibleBulkActions && !showAllBulkActions && (
            <button
              type="button"
              onClick={() => setShowAllBulkActions(true)}
              className="inline-flex items-center px-2 py-1 rounded-lg text-[11px] text-neutral-500 hover:text-white hover:bg-white/5"
            >
              +{bulkSuggestions.length - maxVisibleBulkActions} more
            </button>
          )}
        </div>
      )}

      {/* Row filter tabs + column controls */}
      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
        {rowFilters.map((f) => (
          <ToolbarButton
            key={f.id}
            active={rowFilter === f.id}
            onClick={() => setRowFilter(f.id)}
          >
            {f.label}
            <span className={rowFilter === f.id ? 'text-violet-400' : 'text-neutral-500'}>{f.count}</span>
          </ToolbarButton>
        ))}
        <span className="w-px h-4 bg-white/10 mx-0.5 hidden sm:block" />
        <button
          type="button"
          onClick={() => studioRows.filter((r) => !r.included).forEach((r) => setRowIncluded(r.row_number, true))}
          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] border border-transparent text-neutral-500 hover:text-white hover:bg-white/[0.04] transition-colors"
        >
          <CheckCheck className="w-3 h-3" /> Include all
        </button>
        <button
          type="button"
          onClick={() => studioRows.filter((r) => r.included).forEach((r) => setRowIncluded(r.row_number, false))}
          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] border border-transparent text-neutral-500 hover:text-white hover:bg-white/[0.04] transition-colors"
        >
          <XCircle className="w-3 h-3" /> Exclude all
        </button>
        <div className="ml-auto flex items-center gap-1.5">
          <ToolbarButton
            active={hideUnmappedColumns}
            onClick={() => (hideUnmappedColumns ? showSkippedColumns() : hideSkippedColumns())}
            title={hideUnmappedColumns ? 'Show all columns in table' : 'Hide unmapped columns in table'}
          >
            {hideUnmappedColumns ? <Eye className="w-3 h-3" /> : <EyeOff className="w-3 h-3" />}
            {hideUnmappedColumns ? 'Show all cols' : 'Hide unmapped'}
          </ToolbarButton>
          <button
            type="button"
            onClick={() => void refreshPreview()}
            disabled={isRefreshing}
            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] border border-transparent text-neutral-500 hover:text-white hover:bg-white/[0.04] disabled:opacity-40 transition-colors"
          >
            <RefreshCw className={`w-3 h-3 ${isRefreshing ? 'animate-spin' : ''}`} />
            {isRefreshing ? 'Updating…' : 'Refresh'}
          </button>
        </div>
      </div>

      {/* Data table — column headers show field label only, no inline dropdowns */}
      <div className="flex-1 min-h-0 overflow-auto rounded-xl border border-white/[0.06] bg-neutral-950/20">
        <table className="w-full text-[11px] border-collapse">
          <thead className="sticky top-0 z-10 bg-neutral-900/98 backdrop-blur-sm shadow-[0_1px_0_rgba(255,255,255,0.06)]">
            <tr className="text-left text-neutral-500">
              <th className="sticky left-0 z-20 px-2 py-2 w-9 bg-neutral-900/98 border-b border-white/[0.06]" />
              <th className="sticky left-9 z-20 px-2 py-2 w-10 bg-neutral-900/98 border-b border-white/[0.06] font-medium">#</th>
              <th className="sticky left-[4.25rem] z-20 px-2 py-2 w-14 bg-neutral-900/98 border-b border-white/[0.06] font-medium text-neutral-500">Kind</th>
              {visibleColumns.map((col) => {
                const field = fieldForColumn(mapping, col);
                const accent = FIELD_HEADER_COLOR[field];
                const isMapped = field !== 'skip';
                return (
                  <th
                    key={col}
                    className={`px-2 py-2.5 font-medium min-w-[96px] max-w-[160px] border-b border-white/[0.06] ${isMapped ? (accent ?? '') : 'text-neutral-600'}`}
                    title={isMapped ? `${col} → ${FIELD_LABEL[field]}` : col}
                  >
                    <div className="truncate text-[11px]">{col}</div>
                    {isMapped && (
                      <div className="text-[9px] font-normal opacity-70 truncate mt-0.5">{FIELD_SHORT[field]}</div>
                    )}
                  </th>
                );
              })}
              <th className="px-2 py-2.5 font-medium text-violet-300/80 border-b border-l border-white/[0.06] bg-violet-500/[0.04] min-w-[72px]">Ticker</th>
              <th className="px-2 py-2.5 font-medium text-emerald-300/80 border-b border-white/[0.06] bg-emerald-500/[0.04]">Qty</th>
              <th className="px-2 py-2.5 font-medium text-emerald-300/80 border-b border-white/[0.06] bg-emerald-500/[0.04]">Price</th>
              <th className="px-2 py-2.5 font-medium text-sky-300/80 border-b border-white/[0.06] bg-sky-500/[0.04]">Date</th>
              <th className="px-2 py-2.5 font-medium border-b border-white/[0.06] min-w-[100px]">Status</th>
            </tr>
          </thead>
          <tbody>
            {filteredRows.length === 0 ? (
              <tr>
                <td colSpan={visibleColumns.length + 8} className="px-4 py-10 text-center text-neutral-500">
                  No rows match this filter.
                  <button type="button" onClick={() => setRowFilter('all')} className="block mx-auto mt-2 text-violet-400 hover:text-violet-300">
                    Show all rows
                  </button>
                </td>
              </tr>
            ) : (
              filteredRows.map((row) => {
                const displayRow = applyOverrideToRow(row, rowOverrides[row.row_number]);
                return (
                <React.Fragment key={row.row_number}>
                  <StudioTableRow
                    row={displayRow}
                    visibleColumns={visibleColumns}
                    mapping={mapping}
                    defaultCurrency={defaultCurrency}
                    defaultModuleType={defaultModuleType}
                    importReady={isRowImportReady(row, rowOverrides, defaultCurrency, defaultModuleType, defaultTradeDate)}
                    onToggleIncluded={(n, inc) => setRowIncluded(n, inc)}
                    onExcludeSimilar={(anchor) => {
                      const peers = studioRows.filter(
                        (r) => r.fingerprint === anchor.fingerprint && r.row_number !== anchor.row_number,
                      );
                      for (const p of peers) setRowIncluded(p.row_number, false);
                    }}
                    onFix={() => setFixingRowNumber(
                      (cur) => (cur === row.row_number ? null : row.row_number),
                    )}
                    isFixing={fixingRowNumber === row.row_number}
                  />
                  {fixingRowNumber === row.row_number && (
                    <RowFixPanel
                      row={row}
                      override={rowOverrides[row.row_number]}
                      colSpan={visibleColumns.length + 8}
                      securityLabel={securityLabelForRow(row, mapping)}
                      matchingCount={findRowsWithSecurityKey(studioRows, row, mapping).length}
                      onApplyToMatching={(patch, scope) => {
                        const ticker = patch.identifier?.trim();
                        if (!ticker) {
                          setError(row.parsed.module_type === 'mutual_fund'
                            ? 'Enter a scheme code or symbol before applying.'
                            : 'Enter a ticker before applying.');
                          return;
                        }
                        setError(null);
                        const count = applyPatchToMatchingRows(row.row_number, patch, scope);
                        setFixingRowNumber(null);
                        if (count > 1) {
                          setWarnings((prev) => [
                            `Applied ticker ${ticker.toUpperCase()} to ${count} rows with the same security name.`,
                            ...prev.filter((w) => !w.startsWith('Applied ticker')),
                          ]);
                        }
                      }}
                      onDrop={() => {
                        setRowIncluded(row.row_number, false);
                        setFixingRowNumber(null);
                      }}
                      onDone={() => setFixingRowNumber(null)}
                    />
                  )}
                </React.Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between gap-3 pt-1">
        <button
          type="button"
          onClick={onBack}
          className="px-3 py-2 rounded-lg text-sm text-neutral-400 hover:text-white hover:bg-white/5 transition-colors"
        >
          Back
        </button>
        <div className="flex items-center gap-3">
          <div className="hidden sm:flex items-center gap-2 text-[11px] text-neutral-500">
            <span>{includedCount} included</span>
            <span className="text-neutral-700">·</span>
            <span className={readyCount > 0 ? 'text-emerald-400/80' : ''}>{readyCount} ready</span>
            {(importPreview?.summary?.duplicate_skipped ?? 0) > 0 && (
              <>
                <span className="text-neutral-700">·</span>
                <span className="text-amber-400/80">{importPreview!.summary!.duplicate_skipped} duplicates skipped</span>
              </>
            )}
            {isRefreshing && (
              <span className="flex items-center gap-1 text-neutral-600">
                <Loader2 className="w-3 h-3 animate-spin" /> updating…
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => void handleCommit()}
            disabled={
              isCommitting
              || isRefreshing
              || importableCount === 0
              || issueCount > 0
              || rowsNeedingCurrency.length > 0
              || rowsNeedingModuleType.length > 0
              || rowsNeedingTradeDate.length > 0
            }
            title={
              rowsNeedingModuleType.length > 0
                ? 'Choose an asset type for rows missing category'
                : rowsNeedingCurrency.length > 0
                  ? 'Set a default currency for rows missing currency'
                  : rowsNeedingTradeDate.length > 0
                    ? 'Set a default trade date for rows missing date'
                    : issueCount > 0
                      ? 'Fix or drop all issue rows first'
                      : undefined
            }
            className="flex items-center gap-1.5 px-4 py-2 rounded-full text-sm font-semibold bg-white text-black hover:bg-neutral-100 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {isCommitting ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <>Import {importableCount} transactions <ArrowRight className="w-4 h-4" /></>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

const ToolbarButton: React.FC<{
  children: React.ReactNode;
  onClick: () => void;
  active?: boolean;
  title?: string;
}> = ({ children, onClick, active, title }) => (
  <button
    type="button"
    onClick={onClick}
    title={title}
    className={`inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium border transition-colors ${
      active
        ? 'border-violet-500/30 bg-violet-500/10 text-violet-200'
        : 'border-white/10 bg-white/[0.03] text-neutral-400 hover:text-white hover:bg-white/[0.06]'
    }`}
  >
    {children}
  </button>
);

const MappingSection: React.FC<{ title: string; children: React.ReactNode; muted?: boolean }> = ({
  title, children, muted,
}) => (
  <div>
    <p className={`text-[10px] uppercase tracking-wide mb-1.5 ${muted ? 'text-neutral-600' : 'text-neutral-500'}`}>
      {title}
    </p>
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-1.5">{children}</div>
  </div>
);

const MappingRow: React.FC<{
  suggestion: CsvImportStudioAnalyzeResponse['suggested_mapping'][number];
  mapping: Record<string, ImportField>;
  sample?: string;
  onChange: (field: ImportField) => void;
  onHide: () => void;
  isHidden: boolean;
  muted?: boolean;
}> = ({ suggestion: s, mapping, sample, onChange, onHide, isHidden, muted }) => (
  <div className={`flex items-center gap-2 rounded-lg px-2 py-1.5 border ${
    muted ? 'bg-transparent border-white/[0.04]' : 'bg-white/[0.03] border-white/[0.06]'
  }`}
  >
    <div className="min-w-0 flex-1">
      <div className="flex items-center gap-1.5">
        <p className="text-xs font-medium text-white truncate">{s.column}</p>
        {isHidden && (
          <span className="text-[9px] px-1 rounded bg-neutral-800 text-neutral-500">hidden</span>
        )}
      </div>
      {sample && (
        <p className="text-[10px] text-neutral-600 truncate mt-0.5" title={sample}>
          e.g. {sample}
        </p>
      )}
      <div className="flex items-center gap-1 mt-0.5">
        {METHOD_BADGE[s.detection_method] && (
          <span className="text-[9px] px-1 py-0.5 rounded bg-white/10 text-neutral-500">
            {METHOD_BADGE[s.detection_method]}
          </span>
        )}
        {s.rule_based && (
          <span className="text-[9px] px-1 py-0.5 rounded bg-emerald-500/15 text-emerald-400">Rule</span>
        )}
      </div>
    </div>
    <button
      type="button"
      onClick={onHide}
      title={isHidden ? 'Show in table' : 'Hide from table'}
      className="p-1 rounded text-neutral-600 hover:text-white hover:bg-white/10 transition-colors shrink-0"
    >
      {isHidden ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
    </button>
    <ColumnFieldSelect value={mapping[s.column] ?? 'skip'} onChange={onChange} />
  </div>
);

const StudioTableRow: React.FC<{
  row: ImportStudioRow;
  visibleColumns: string[];
  mapping: Record<string, ImportField>;
  defaultCurrency: string;
  defaultModuleType: string;
  importReady: boolean;
  onToggleIncluded: (rowNumber: number, included: boolean) => void;
  onExcludeSimilar: (row: ImportStudioRow) => void;
  onFix: () => void;
  isFixing: boolean;
}> = ({ row, visibleColumns, mapping, importReady, onToggleIncluded, onExcludeSimilar, onFix, isFixing }) => {
  const p = row.parsed;
  const dimmed = !row.included;
  const blocking = row.included && !importReady;
  const softIssues = p.issues.filter(isSoftPreviewIssue);
  const hasSoftWarnings = row.included && !blocking && softIssues.length > 0;

  return (
    <tr className={`group border-b border-white/[0.04] ${dimmed ? 'opacity-40' : ''} ${blocking ? 'bg-amber-500/[0.03]' : ''} ${isFixing ? 'ring-1 ring-inset ring-amber-500/30' : 'hover:bg-white/[0.02]'}`}>
      <td className="sticky left-0 z-[1] px-2 py-1.5 bg-neutral-950/90 group-hover:bg-neutral-900/90">
        <button
          type="button"
          onClick={() => onToggleIncluded(row.row_number, !row.included)}
          className={`w-5 h-5 rounded border flex items-center justify-center transition-colors ${
            row.included ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300' : 'border-white/20 text-transparent hover:border-white/40'
          }`}
          aria-label={row.included ? 'Exclude row' : 'Include row'}
        >
          {row.included && <Check className="w-3 h-3" />}
        </button>
      </td>
      <td className="sticky left-9 z-[1] px-2 py-1.5 tabular-nums text-neutral-500 bg-neutral-950/90 group-hover:bg-neutral-900/90">{row.row_number}</td>
      <td className="sticky left-[4.25rem] z-[1] px-2 py-1.5 bg-neutral-950/90 group-hover:bg-neutral-900/90">
        <span className={`inline-block px-1.5 py-0.5 rounded border text-[10px] capitalize ${ROW_KIND_STYLE[row.row_kind]}`}>
          {row.row_kind}
        </span>
      </td>
      {visibleColumns.map((col) => {
        const field = fieldForColumn(mapping, col);
        const isMapped = field !== 'skip';
        return (
          <td
            key={col}
            className={`px-2 py-1.5 max-w-[140px] truncate ${isMapped ? 'text-neutral-200' : 'text-neutral-500'}`}
            title={row.original[col]}
          >
            {row.original[col] || '—'}
          </td>
        );
      })}
      <td className="px-2 py-1.5 border-l border-white/[0.04] bg-violet-500/[0.02]">
        {p.identifier?.trim() ? (
          <button
            type="button"
            onClick={onFix}
            className="text-left w-full group/id rounded px-0.5 -mx-0.5 hover:bg-white/[0.04] transition-colors"
            title={p.module_type === 'mutual_fund' ? 'Change scheme code or symbol' : 'Change ticker'}
          >
            <div className="flex items-center gap-1">
              <span className="text-white font-medium">{p.identifier}</span>
              <Pencil className="w-2.5 h-2.5 text-neutral-600 opacity-0 group-hover/id:opacity-100 shrink-0" />
            </div>
          </button>
        ) : (
          <button
            type="button"
            onClick={onFix}
            className="text-amber-300/90 font-medium hover:text-amber-200 underline decoration-dotted underline-offset-2"
            title={p.module_type === 'mutual_fund' ? 'Set scheme code for this row' : 'Set ticker for this row'}
          >
            {p.module_type === 'mutual_fund' ? 'Set scheme' : 'Set ticker'}
          </button>
        )}
        {p.identifier_display && p.identifier_display !== p.identifier && (
          <div className="text-neutral-500 truncate max-w-[100px]" title={p.identifier_display}>{p.identifier_display}</div>
        )}
        {(p.identifier_source === 'resolved_name'
          || p.identifier_source === 'resolved_isin'
          || p.identifier_source === 'resolved_scheme') && (
          <span className="inline-flex items-center gap-0.5 text-[9px] text-violet-300">
            <Sparkles className="w-2.5 h-2.5" />
            {Math.round(p.identifier_confidence * 100)}%
          </span>
        )}
        {p.transaction_type && (
          <span className="block text-[9px] text-neutral-600 capitalize">{p.transaction_type}</span>
        )}
      </td>
      <td className="px-2 py-1.5 tabular-nums bg-emerald-500/[0.02]">{p.quantity ?? '—'}</td>
      <td className="px-2 py-1.5 tabular-nums bg-emerald-500/[0.02]">
        {p.price_per_unit != null ? `${p.currency ?? ''} ${p.price_per_unit}` : '—'}
      </td>
      <td className="px-2 py-1.5 tabular-nums bg-sky-500/[0.02]">{p.trade_date ?? '—'}</td>
      <td className="px-2 py-1.5">
        {blocking && (
          <div className="space-y-1">
            <span
              className="text-amber-400/90 line-clamp-2 text-[10px]"
              title={p.issues.join('; ')}
            >
              {p.issues.find((i) => !i.startsWith('Low confidence')) ?? p.issues[0]}
            </span>
            <button
              type="button"
              onClick={onFix}
              className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium text-amber-200 border border-amber-500/30 hover:bg-amber-500/10"
            >
              {isFixing ? 'Editing…' : 'Fix row'}
            </button>
          </div>
        )}
        {!blocking && hasSoftWarnings && (
          <span className="text-amber-300/90 text-[10px] line-clamp-2" title={softIssues.join('; ')}>
            {softIssues.find((i) => i.includes('Yahoo Finance') || i.includes('Invalid ticker'))
              ?? softIssues.find((i) => !i.startsWith('Low confidence'))
              ?? softIssues[0]}
          </span>
        )}
        {!blocking && !hasSoftWarnings && row.included && (
          <span className="text-[9px] text-neutral-600">OK</span>
        )}
        {row.included && row.fingerprint && (
          <button
            type="button"
            onClick={() => onExcludeSimilar(row)}
            className="block mt-0.5 text-[9px] text-neutral-600 hover:text-neutral-400 opacity-0 group-hover:opacity-100 transition-opacity"
          >
            Exclude similar
          </button>
        )}
        {!row.included && row.exclude_reason && (
          <span className="text-[9px] text-neutral-600">{row.exclude_reason}</span>
        )}
      </td>
    </tr>
  );
};

const fixInputClass =
  'w-full px-2 py-1 rounded-lg text-[11px] bg-neutral-900 border border-white/10 text-white placeholder:text-neutral-600';

function buildRowFixDraft(row: ImportStudioRow, override?: StudioRowOverride): StudioRowOverride {
  const p = row.parsed;
  return {
    identifier: override?.identifier ?? p.identifier ?? undefined,
    quantity: override?.quantity ?? p.quantity ?? undefined,
    price_per_unit: override?.price_per_unit ?? p.price_per_unit ?? undefined,
    currency: override?.currency ?? p.currency ?? undefined,
    trade_date: override?.trade_date ?? p.trade_date ?? undefined,
    module_type: override?.module_type ?? p.module_type ?? undefined,
    transaction_type: override?.transaction_type ?? p.transaction_type ?? undefined,
    note: override?.note ?? p.note ?? undefined,
  };
}

function cleanRowFixDraft(draft: StudioRowOverride): Partial<StudioRowOverride> {
  const patch: Partial<StudioRowOverride> = {};
  if (draft.identifier?.trim()) patch.identifier = draft.identifier.trim();
  if (draft.quantity != null && !Number.isNaN(draft.quantity)) patch.quantity = draft.quantity;
  if (draft.price_per_unit != null && !Number.isNaN(draft.price_per_unit)) {
    patch.price_per_unit = draft.price_per_unit;
  }
  if (draft.currency?.trim()) patch.currency = draft.currency.trim().toUpperCase();
  if (draft.trade_date?.trim()) patch.trade_date = draft.trade_date.trim();
  if (draft.module_type?.trim()) patch.module_type = draft.module_type.trim();
  if (draft.transaction_type?.trim()) patch.transaction_type = draft.transaction_type.trim();
  if (draft.note?.trim()) patch.note = draft.note.trim();
  return patch;
}

const RowFixPanel: React.FC<{
  row: ImportStudioRow;
  override?: StudioRowOverride;
  colSpan: number;
  securityLabel: string;
  matchingCount: number;
  onApplyToMatching: (patch: Partial<StudioRowOverride>, scope: 'single' | 'matching') => void;
  onDrop: () => void;
  onDone: () => void;
}> = ({
  row,
  override,
  colSpan,
  securityLabel,
  matchingCount,
  onApplyToMatching,
  onDrop,
  onDone,
}) => {
  const p = row.parsed;
  const [draft, setDraft] = React.useState<StudioRowOverride>(() => buildRowFixDraft(row, override));

  const isMutualFund = (draft.module_type ?? p.module_type) === 'mutual_fund';
  const val = (field: keyof StudioRowOverride) => {
    const value = draft[field];
    if (value !== undefined && value !== null && value !== '') return String(value);
    return '';
  };

  const updateDraft = (patch: Partial<StudioRowOverride>) => {
    setDraft((prev) => ({ ...prev, ...patch }));
  };

  const buildPatch = () => cleanRowFixDraft(draft);

  const applyDraft = (scope: 'single' | 'matching') => {
    onApplyToMatching(buildPatch(), scope);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== 'Enter' || event.shiftKey) return;
    const target = event.target as HTMLElement;
    if (target.tagName === 'BUTTON') return;
    event.preventDefault();
    applyDraft(matchingCount > 1 ? 'single' : 'matching');
  };

  return (
    <tr className="bg-amber-500/[0.04] border-b border-amber-500/20">
      <td colSpan={colSpan} className="px-3 py-3">
        <div className="flex flex-wrap items-end gap-3" onKeyDown={handleKeyDown}>
          <div className="w-full">
            <p className="text-[11px] font-medium text-amber-100/90">
              Fix row {row.row_number}
            </p>
            <p className="text-[10px] text-neutral-500 mt-0.5 truncate" title={securityLabel}>
              {securityLabel}
              {matchingCount > 1 && (
                <span className="text-violet-300/80"> · matches {matchingCount} rows</span>
              )}
            </p>
            <p className="text-[10px] text-neutral-600 mt-1">
              Press Enter or Apply to save changes.
            </p>
          </div>
          <label className="flex flex-col gap-0.5 min-w-[100px] flex-1">
            <span className="text-[10px] text-neutral-500">
              {isMutualFund ? 'Scheme code / US symbol' : 'Ticker / symbol'}
            </span>
            <input
              className={fixInputClass}
              value={val('identifier')}
              placeholder={isMutualFund ? 'e.g. 133386 or VFIAX' : 'e.g. AAPL'}
              onChange={(e) => updateDraft({ identifier: e.target.value || undefined })}
            />
          </label>
          <label className="flex flex-col gap-0.5 w-20">
            <span className="text-[10px] text-neutral-500">Qty</span>
            <input
              type="number"
              step="any"
              className={fixInputClass}
              value={val('quantity')}
              onChange={(e) => updateDraft({
                quantity: e.target.value === '' ? undefined : Number(e.target.value),
              })}
            />
          </label>
          <label className="flex flex-col gap-0.5 w-24">
            <span className="text-[10px] text-neutral-500">Price</span>
            <input
              type="number"
              step="any"
              className={fixInputClass}
              value={val('price_per_unit')}
              onChange={(e) => updateDraft({
                price_per_unit: e.target.value === '' ? undefined : Number(e.target.value),
              })}
            />
          </label>
          <label className="flex flex-col gap-0.5 w-16">
            <span className="text-[10px] text-neutral-500">Ccy</span>
            <input
              className={fixInputClass}
              maxLength={3}
              value={val('currency')}
              onChange={(e) => updateDraft({ currency: e.target.value.toUpperCase() || undefined })}
            />
          </label>
          <label className="flex flex-col gap-0.5 w-32">
            <span className="text-[10px] text-neutral-500">Date</span>
            <input
              type="date"
              className={fixInputClass}
              value={val('trade_date')}
              onChange={(e) => updateDraft({ trade_date: e.target.value || undefined })}
            />
          </label>
          <label className="flex flex-col gap-0.5 w-28">
            <span className="text-[10px] text-neutral-500">Asset type</span>
            <select
              className={fixInputClass}
              value={val('module_type')}
              onChange={(e) => updateDraft({ module_type: e.target.value || undefined })}
            >
              <option value="">Select…</option>
              {MODULE_TYPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-0.5 w-24">
            <span className="text-[10px] text-neutral-500">Side</span>
            <select
              className={fixInputClass}
              value={val('transaction_type') || 'buy'}
              onChange={(e) => updateDraft({ transaction_type: e.target.value || undefined })}
            >
              <option value="buy">Buy</option>
              <option value="sell">Sell</option>
            </select>
          </label>
          <div className="flex items-center gap-2 ml-auto flex-wrap justify-end">
            <button
              type="button"
              onClick={onDrop}
              className="px-2.5 py-1.5 rounded-lg text-[11px] text-neutral-400 border border-white/10 hover:bg-white/5"
            >
              Drop row
            </button>
            {matchingCount > 1 && (
              <button
                type="button"
                onClick={() => applyDraft('matching')}
                className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-violet-100 bg-violet-500/20 border border-violet-500/30 hover:bg-violet-500/30"
              >
                Apply to {matchingCount} matching
              </button>
            )}
            <button
              type="button"
              onClick={() => applyDraft(matchingCount > 1 ? 'single' : 'matching')}
              className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-white bg-emerald-500/25 border border-emerald-500/30 hover:bg-emerald-500/35"
            >
              {matchingCount > 1 ? 'Apply this row only' : 'Apply & update'}
            </button>
            <button
              type="button"
              onClick={onDone}
              className="px-2.5 py-1.5 rounded-lg text-[11px] text-neutral-300 border border-white/10 hover:bg-white/5"
            >
              Close
            </button>
          </div>
        </div>
      </td>
    </tr>
  );
};

export default CsvImportStudio;
