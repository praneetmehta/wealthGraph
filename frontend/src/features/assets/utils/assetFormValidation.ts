import { getTransactionFieldLabel } from './transactionLabels';
import { BALANCE_TX_MODULE_TYPES, QUANTITY_TICKER_MODULE_TYPES } from '@/constants/assetTaxonomy';

export interface AssetSchemaField {
  field: string;
  type: string;
  label: string;
  group?: 'asset' | 'transaction';
  options?: Array<{ value: string; label: string }>;
}

const VALUE_FIELDS: Record<string, string> = {
  manual: 'value',
  cash: 'balance',
  real_estate: 'estimated_value',
  liability: 'amount',
};

const MANUAL_PURCHASE_FIELD = 'purchase_value';

/** Validate asset form fields before submit. Returns field-keyed error messages. */
export function validateAssetForm(params: {
  schemaFields: AssetSchemaField[];
  metadata: Record<string, string>;
  currency: string;
  isAddingToExisting?: boolean;
  moduleType?: string;
  transactionType?: 'buy' | 'sell';
  currentBalance?: number;
}): Record<string, string> {
  const {
    schemaFields,
    metadata,
    currency,
    isAddingToExisting = false,
    moduleType = '',
    transactionType = 'buy',
    currentBalance,
  } = params;
  const errors: Record<string, string> = {};

  if (!/^[A-Z]{3}$/.test(currency.trim())) {
    errors.currency = 'Enter a valid 3-letter currency code';
  }

  for (const field of schemaFields) {
    const isAssetField = field.group === 'asset' || !field.group;
    if (isAddingToExisting && isAssetField) continue;

    const label = moduleType
      ? getTransactionFieldLabel(moduleType, field.field, transactionType, isAddingToExisting, field.label)
      : field.label;

    const raw = metadata[field.field];
    const val = raw == null ? '' : String(raw).trim();

    if (field.type === 'string') {
      if (!val) errors[field.field] = `${label} is required`;
      continue;
    }

    if (field.type === 'select') {
      if (!val) errors[field.field] = `${label} is required`;
      continue;
    }

    if (field.type === 'number') {
      if (!val) {
        errors[field.field] = `${label} is required`;
        continue;
      }
      const num = Number.parseFloat(val);
      if (!Number.isFinite(num)) {
        errors[field.field] = `${label} must be a valid number`;
        continue;
      }

      const isCashCurrentValue = moduleType === 'cash' && field.field === 'balance';
      if (isCashCurrentValue) {
        if (num < 0) {
          errors[field.field] = `${label} cannot be negative`;
        } else if (currentBalance != null) {
          if (num === currentBalance) {
            errors[field.field] = 'Enter a different current value';
          }
        } else if (num <= 0) {
          errors[field.field] = `${label} must be greater than zero`;
        }
        continue;
      }

      if (num <= 0) {
        errors[field.field] = `${label} must be greater than zero`;
      }
    }
  }

  return errors;
}

/** Map form metadata to API transaction quantity/price fields. */
export function toTransactionPayload(
  moduleType: string,
  metadata: Record<string, string | number>,
): { quantity: number; price_per_unit: number } {
  if (QUANTITY_TICKER_MODULE_TYPES.has(moduleType) || moduleType === 'crypto') {
    return {
      quantity: Number(metadata.quantity),
      price_per_unit: Number(metadata.buy_price),
    };
  }

  const field = VALUE_FIELDS[moduleType];
  if (field) {
    if (moduleType === 'manual') {
      const amount = metadata.value ?? metadata[MANUAL_PURCHASE_FIELD];
      return { quantity: 1, price_per_unit: Number(amount) };
    }
    return { quantity: 1, price_per_unit: Number(metadata[field]) };
  }

  throw new Error(`Unsupported module type: ${moduleType}`);
}

/** Parse validated metadata strings into API payload values. */
export function parseAssetMetadata(
  schemaFields: AssetSchemaField[],
  metadata: Record<string, string>,
): Record<string, string | number> {
  const parsed: Record<string, string | number> = {};
  for (const field of schemaFields) {
    const raw = metadata[field.field];
    if (raw == null || String(raw).trim() === '') continue;
    parsed[field.field] = field.type === 'number' ? Number.parseFloat(String(raw)) : String(raw).trim();
  }
  return parsed;
}

export function isBalanceTransactionModule(moduleType: string): boolean {
  return BALANCE_TX_MODULE_TYPES.has(moduleType);
}
