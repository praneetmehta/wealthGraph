import React from 'react';
import { X, Loader2 } from 'lucide-react';
import type { Transaction, TransactionUpdate } from '../services/assetService';

interface TransactionEditModalProps {
  transaction: Transaction;
  moduleType: string;
  onClose: () => void;
  onSave: (patch: TransactionUpdate) => Promise<void>;
  isSaving: boolean;
}

const TransactionEditModal: React.FC<TransactionEditModalProps> = ({
  transaction,
  moduleType,
  onClose,
  onSave,
  isSaving,
}) => {
  const isBalanceStyle = moduleType === 'manual' || moduleType === 'real_estate' || moduleType === 'liability';
  const [transactionType, setTransactionType] = React.useState(transaction.transaction_type);
  const [quantity, setQuantity] = React.useState(String(transaction.quantity));
  const [price, setPrice] = React.useState(String(transaction.purchase_price ?? transaction.price_per_unit));
  const [currency, setCurrency] = React.useState(
    (transaction.purchase_currency ?? transaction.currency ?? 'USD').toUpperCase(),
  );
  const [note, setNote] = React.useState(transaction.note ?? '');
  const [tradeDate, setTradeDate] = React.useState(transaction.timestamp.slice(0, 10));
  const [error, setError] = React.useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const qty = Number.parseFloat(quantity);
    const unitPrice = Number.parseFloat(price);
    const currencyCode = currency.trim().toUpperCase();
    if (!Number.isFinite(qty) || qty <= 0 || !Number.isFinite(unitPrice) || unitPrice <= 0) {
      setError('Amount and price must be greater than zero');
      return;
    }
    if (!/^[A-Z]{3}$/.test(currencyCode)) {
      setError('Enter a valid 3-letter currency code');
      return;
    }
    setError(null);
    await onSave({
      transaction_type: transactionType,
      quantity: isBalanceStyle ? 1 : qty,
      price_per_unit: unitPrice,
      currency: currencyCode,
      note: note.trim() || undefined,
      trade_date: tradeDate || undefined,
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4">
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="w-full max-w-md rounded-2xl border border-white/10 bg-neutral-950 p-4 shadow-xl"
      >
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-white">Edit transaction</h3>
          <button type="button" onClick={onClose} className="p-1 rounded hover:bg-white/10 text-neutral-400">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="space-y-3">
          <label className="block text-xs text-neutral-400">
            Type
            <select
              value={transactionType}
              onChange={(e) => setTransactionType(e.target.value as 'buy' | 'sell')}
              className="mt-1 w-full rounded-lg bg-neutral-900 border border-white/10 px-3 py-2 text-sm text-white"
            >
              <option value="buy">Buy / deposit</option>
              <option value="sell">Sell / withdraw</option>
            </select>
          </label>

          {!isBalanceStyle && (
            <label className="block text-xs text-neutral-400">
              Quantity
              <input
                type="number"
                step="any"
                min="0"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                className="mt-1 w-full rounded-lg bg-neutral-900 border border-white/10 px-3 py-2 text-sm text-white"
              />
            </label>
          )}

          <label className="block text-xs text-neutral-400">
            {isBalanceStyle ? 'Amount' : 'Price per unit'}
            <input
              type="number"
              step="any"
              min="0"
              value={price}
              onChange={(e) => setPrice(e.target.value)}
              className="mt-1 w-full rounded-lg bg-neutral-900 border border-white/10 px-3 py-2 text-sm text-white"
            />
          </label>

          <label className="block text-xs text-neutral-400">
            Currency
            <input
              type="text"
              value={currency}
              onChange={(e) => setCurrency(e.target.value.toUpperCase().slice(0, 3))}
              maxLength={3}
              placeholder="USD"
              className="mt-1 w-full rounded-lg bg-neutral-900 border border-white/10 px-3 py-2 text-sm text-white uppercase"
            />
          </label>

          <label className="block text-xs text-neutral-400">
            Date
            <input
              type="date"
              value={tradeDate}
              onChange={(e) => setTradeDate(e.target.value)}
              className="mt-1 w-full rounded-lg bg-neutral-900 border border-white/10 px-3 py-2 text-sm text-white"
            />
          </label>

          <label className="block text-xs text-neutral-400">
            Note
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="mt-1 w-full rounded-lg bg-neutral-900 border border-white/10 px-3 py-2 text-sm text-white"
            />
          </label>

          {error && <p className="text-xs text-red-400">{error}</p>}
        </div>

        <div className="mt-5 flex justify-end gap-2">
          <button type="button" onClick={onClose} className="px-3 py-2 text-sm text-neutral-400 hover:text-white">
            Cancel
          </button>
          <button
            type="submit"
            disabled={isSaving}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-sm font-semibold bg-white text-black disabled:opacity-50"
          >
            {isSaving && <Loader2 className="w-4 h-4 animate-spin" />}
            Save
          </button>
        </div>
      </form>
    </div>
  );
};

export default TransactionEditModal;
