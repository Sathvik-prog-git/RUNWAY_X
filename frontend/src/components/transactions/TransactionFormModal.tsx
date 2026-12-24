import { useState, type FormEvent } from "react";
import { Loader2, Trash2, X } from "lucide-react";
import type { Transaction, TransactionInput, TxStatus, TxType } from "../../types/api";
import { BTN_GHOST, BTN_PRIMARY, FIELD } from "./fieldStyles.js";
import { todayISO } from "../../utils/transactionUtils.js";

interface Props {
  initial?: Transaction | null;
  onSave: (payload: TransactionInput, originalId?: string) => Promise<void>;
  onDelete?: (transactionId: string) => Promise<void>;
  onClose: () => void;
}

export default function TransactionFormModal({ initial, onSave, onDelete, onClose }: Props) {
  const isEdit = Boolean(initial);
  const [transactionId, setTransactionId] = useState(initial?.transactionId ?? "");
  const [party, setParty] = useState(initial?.party ?? "");
  const [type, setType] = useState<TxType>(initial?.type ?? "Incoming");
  const [amount, setAmount] = useState(initial ? String(initial.amount) : "");
  const [invoiceDate, setInvoiceDate] = useState(initial?.invoiceDate ?? todayISO());
  const [dueDate, setDueDate] = useState(initial?.dueDate ?? todayISO());
  const [paymentDate, setPaymentDate] = useState(initial?.paymentDate ?? "");
  const [status, setStatus] = useState<TxStatus | "">(initial?.status ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    const parsedAmount = Number(amount);
    if (!transactionId.trim() || !party.trim()) {
      setError("Transaction ID and party are required.");
      return;
    }
    if (!Number.isFinite(parsedAmount) || parsedAmount <= 0) {
      setError("Amount must be a positive number.");
      return;
    }
    if (dueDate < invoiceDate) {
      setError("Due date cannot be before invoice date.");
      return;
    }
    if (status === "Paid" && !paymentDate) {
      setError("Payment date is required when status is Paid.");
      return;
    }
    if (status && status !== "Paid" && paymentDate) {
      setError(`Remove payment date or set status to Paid.`);
      return;
    }

    setSubmitting(true);
    try {
      await onSave(
        {
          transactionId: transactionId.trim(),
          party: party.trim(),
          type,
          amount: parsedAmount,
          invoiceDate,
          dueDate,
          paymentDate: paymentDate || null,
          status: status || null,
        },
        initial?.transactionId
      );
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save transaction.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete() {
    if (!initial || !onDelete) return;
    setSubmitting(true);
    setError("");
    try {
      await onDelete(initial.transactionId);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete transaction.");
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/75 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tx-modal-title"
    >
      <div className="panel w-full max-w-lg p-6">
        <div className="flex items-center justify-between gap-4 border-b border-sky-400/20 pb-3">
          <h2 id="tx-modal-title" className="text-lg font-semibold">
            {isEdit ? `Edit ${initial?.transactionId}` : "Add Transaction"}
          </h2>
          <button type="button" onClick={onClose} aria-label="Close modal" className="text-slate-300 hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-xs font-medium text-slate-300">
              Transaction ID *
              <input
                type="text"
                required
                value={transactionId}
                onChange={(e) => setTransactionId(e.target.value)}
                placeholder="INV-2026-001"
                className={`${FIELD} mt-1`}
              />
            </label>
            <label className="block text-xs font-medium text-slate-300">
              Type *
              <select
                value={type}
                onChange={(e) => setType(e.target.value as TxType)}
                className={`${FIELD} mt-1`}
              >
                <option value="Incoming">Incoming (Receivable)</option>
                <option value="Outgoing">Outgoing (Payable)</option>
              </select>
            </label>
          </div>

          <label className="block text-xs font-medium text-slate-300">
            Customer / Supplier *
            <input
              type="text"
              required
              value={party}
              onChange={(e) => setParty(e.target.value)}
              placeholder="Acme Manufacturing Pvt Ltd"
              className={`${FIELD} mt-1`}
            />
          </label>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-xs font-medium text-slate-300">
              Amount (INR) *
              <input
                type="number"
                required
                min="0.01"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="150000"
                className={`${FIELD} mt-1`}
              />
            </label>
            <label className="block text-xs font-medium text-slate-300">
              Status (auto if blank)
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value as TxStatus | "")}
                className={`${FIELD} mt-1`}
              >
                <option value="">Auto-detect</option>
                <option value="Pending">Pending</option>
                <option value="Paid">Paid</option>
                <option value="Overdue">Overdue</option>
              </select>
            </label>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <label className="block text-xs font-medium text-slate-300">
              Invoice date *
              <input type="date" required value={invoiceDate} onChange={(e) => setInvoiceDate(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs font-medium text-slate-300">
              Due date *
              <input type="date" required value={dueDate} onChange={(e) => setDueDate(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs font-medium text-slate-300">
              Payment date
              <input type="date" value={paymentDate} onChange={(e) => setPaymentDate(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
          </div>

          {error && (
            <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 px-3 py-2 text-xs text-red-200">
              {error}
            </p>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-sky-400/20 pt-4">
            <div>
              {isEdit && onDelete && (
                confirmDelete ? (
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-red-200">Delete permanently?</span>
                    <button
                      type="button"
                      disabled={submitting}
                      onClick={handleDelete}
                      className="rounded-lg bg-bad px-3 py-1.5 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
                    >
                      Confirm
                    </button>
                    <button type="button" onClick={() => setConfirmDelete(false)} className="text-xs text-slate-300 hover:text-white">
                      Cancel
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(true)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-bad/40 bg-bad/10 px-3 py-2 text-xs font-medium text-red-200 hover:bg-bad/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Delete
                  </button>
                )
              )}
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={onClose} className={BTN_GHOST}>Cancel</button>
              <button type="submit" disabled={submitting} className={BTN_PRIMARY}>
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                {isEdit ? "Save changes" : "Create transaction"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
