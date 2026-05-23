import { BALANCE_TX_MODULE_TYPES, QUANTITY_TICKER_MODULE_TYPES } from '@/constants/assetTaxonomy';

export type TransactionType = 'buy' | 'sell';

export function supportsSellOnExisting(moduleType: string): boolean {
  return BALANCE_TX_MODULE_TYPES.has(moduleType)
    || QUANTITY_TICKER_MODULE_TYPES.has(moduleType)
    || moduleType === 'crypto';
}

export function getTransactionTypeLabels(moduleType: string): { buy: string; sell: string } {
  switch (moduleType) {
    case 'liability':
      return { buy: 'Borrow', sell: 'Pay Down' };
    case 'cash':
      return { buy: 'Balance increase', sell: 'Balance decrease' };
    case 'manual':
      return { buy: 'Deposit', sell: 'Withdraw' };
    case 'real_estate':
      return { buy: 'Increase Value', sell: 'Decrease Value' };
    default:
      return { buy: 'Buy', sell: 'Sell' };
  }
}

export function formatTransactionType(type: TransactionType, moduleType: string): string {
  const labels = getTransactionTypeLabels(moduleType);
  return type === 'buy' ? labels.buy : labels.sell;
}

const VALUE_FIELD_LABELS: Record<string, { buy: string; sell: string; initial: string; purchase?: string }> = {
  manual: {
    buy: 'Deposit Amount',
    sell: 'Withdrawal Amount',
    initial: 'Current Value',
    purchase: 'Purchase Value',
  },
  cash: { buy: 'Current Value', sell: 'Current Value', initial: 'Current Value' },
  real_estate: { buy: 'Value Increase', sell: 'Value Decrease', initial: 'Estimated Value' },
  liability: { buy: 'Additional Borrowed', sell: 'Payment Amount', initial: 'Amount Owed' },
};

export function usesManualCurrentValueTransactions(moduleType: string): boolean {
  return moduleType === 'manual';
}

/** Cash accounts use a target balance; changes are inferred on the backend. */
export function usesCurrentValueTransactions(moduleType: string): boolean {
  return moduleType === 'cash';
}

export function getCashCurrentBalance(metadata: Record<string, unknown> | undefined): number {
  const raw = metadata?.balance;
  const num = typeof raw === 'number' ? raw : Number.parseFloat(String(raw ?? ''));
  return Number.isFinite(num) ? num : 0;
}

/** Normalize cash account names the same way the backend identifier_key does. */
export function normalizeCashAccountName(name: string): string {
  return name.trim().toLowerCase();
}

export function findCashAssetByAccountName(
  assets: Array<{
    id: number;
    module_type: string;
    friendly_name: string;
    identifier_key?: string | null;
    asset_metadata?: Record<string, unknown>;
  }>,
  accountName: string,
) {
  const key = normalizeCashAccountName(accountName);
  if (!key) return undefined;

  return assets.find((asset) => {
    if (asset.module_type !== 'cash') return false;
    if (asset.identifier_key === key) return true;
    const metaName = normalizeCashAccountName(String(asset.asset_metadata?.name ?? ''));
    if (metaName && metaName === key) return true;
    return normalizeCashAccountName(asset.friendly_name) === key;
  });
}

/** Context-aware labels for transaction form fields. */
export function getTransactionFieldLabel(
  moduleType: string,
  field: string,
  transactionType: TransactionType,
  isAddingToExisting: boolean,
  defaultLabel: string,
): string {
  const valueField = {
    manual: 'value',
    cash: 'balance',
    real_estate: 'estimated_value',
    liability: 'amount',
  }[moduleType];

  if (valueField && field === valueField) {
    const labels = VALUE_FIELD_LABELS[moduleType];
    if (labels) {
      if (usesCurrentValueTransactions(moduleType)) {
        return labels.initial;
      }
      if (isAddingToExisting) {
        return transactionType === 'buy' ? labels.buy : labels.sell;
      }
      return labels.initial;
    }
  }

  if (moduleType === 'manual' && field === 'purchase_value') {
    const labels = VALUE_FIELD_LABELS.manual;
    if (labels?.purchase) {
      return isAddingToExisting ? labels.buy : labels.purchase;
    }
  }

  if (moduleType === 'liability' && field === 'amount' && !VALUE_FIELD_LABELS.liability) {
    if (isAddingToExisting) {
      return transactionType === 'buy' ? 'Additional Borrowed' : 'Payment Amount';
    }
    return 'Amount Owed';
  }

  if (QUANTITY_TICKER_MODULE_TYPES.has(moduleType) && field === 'buy_price') {
    return transactionType === 'sell' ? `${defaultLabel} (Sale)` : defaultLabel;
  }

  if ((QUANTITY_TICKER_MODULE_TYPES.has(moduleType) || moduleType === 'crypto') && field === 'quantity') {
    return transactionType === 'sell'
      ? moduleType === 'stock' || moduleType === 'etf' ? 'Shares Sold' : 'Quantity Sold'
      : defaultLabel;
  }

  return defaultLabel;
}

export function getSubmitLabel(
  moduleType: string,
  transactionType: TransactionType,
  isAddingToExisting: boolean,
  isCashBalanceUpdate = false,
): string {
  if (usesCurrentValueTransactions(moduleType) && (isAddingToExisting || isCashBalanceUpdate)) {
    return 'Update Current Value';
  }

  if (!isAddingToExisting) return 'Add Transaction';

  const labels = getTransactionTypeLabels(moduleType);
  if (transactionType === 'sell') {
    return moduleType === 'liability' ? 'Record Pay Down' : `Record ${labels.sell}`;
  }
  return moduleType === 'liability' ? 'Record Borrow' : `Record ${labels.buy}`;
}

export function usesBalanceStyleTransactions(moduleType: string): boolean {
  return BALANCE_TX_MODULE_TYPES.has(moduleType);
}
