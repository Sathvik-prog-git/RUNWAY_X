import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, Loader2, RefreshCw } from "lucide-react";
import Panel from "../components/ui/Panel.jsx";
import TransactionTable from "../components/transactions/TransactionTable.jsx";
import TransactionFormModal from "../components/transactions/TransactionFormModal";
import { BTN_GHOST } from "../components/transactions/fieldStyles.js";
import { deleteTransaction, getTransactions, updateTransaction } from "../services/transactionsApi.js";
import { getRisks } from "../services/forecastApi";
import { formatINRCompact, sortByInvoiceDateDesc } from "../utils/transactionUtils.js";
import type { RisksResponse, Transaction, TransactionInput } from "../types/api";

export default function PayablesPage() {
  const [rows, setRows] = useState<Transaction[]>([]);
  const [risks, setRisks] = useState<RisksResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editing, setEditing] = useState<Transaction | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [txs, rk] = await Promise.all([getTransactions({ type: "Outgoing" }), getRisks(30)]);
      setRows(sortByInvoiceDateDesc(txs));
      setRisks(rk);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load payables.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const stats = useMemo(() => {
    const unpaid = rows.filter((r) => r.status !== "Paid");
    const overdue = rows.filter((r) => r.status === "Overdue");
    const paid = rows.filter((r) => r.status === "Paid");
    return {
      unpaidAmt: unpaid.reduce((s, r) => s + r.amount, 0),
      unpaidCount: unpaid.length,
      overdueAmt: overdue.reduce((s, r) => s + r.amount, 0),
      overdueCount: overdue.length,
      paidAmt: paid.reduce((s, r) => s + r.amount, 0),
      paidCount: paid.length,
    };
  }, [rows]);

  async function handleSave(payload: TransactionInput, originalId?: string) {
    if (!originalId) return;
    await updateTransaction(originalId, payload);
    setNotice(`Updated payable ${payload.transactionId}.`);
    await load();
  }

  async function handleDelete(id: string) {
    await deleteTransaction(id);
    setNotice(`Deleted payable ${id}.`);
    await load();
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Payables</h1>
          <p className="mt-1 text-slate-200">Track supplier bills, upcoming due dates, and near-term cash pressure.</p>
        </div>
        <button type="button" onClick={load} className={BTN_GHOST}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </button>
      </header>

      {notice && (
        <p role="status" className="flex items-center gap-2 rounded-lg border border-good/40 bg-good/10 p-3 text-sm text-good">
          <CheckCircle2 className="h-4 w-4" /> {notice}
        </p>
      )}
      {error && <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 p-3 text-sm text-red-200">{error}</p>}

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Open Payables</p>
          <p className="mt-1 text-2xl font-bold text-violet-300">{formatINRCompact(stats.unpaidAmt)}</p>
          <p className="mt-1 text-xs text-slate-400">{stats.unpaidCount} unpaid bill{stats.unpaidCount !== 1 ? "s" : ""}</p>
        </div>
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Overdue Payables</p>
          <p className="mt-1 text-2xl font-bold text-bad">{formatINRCompact(stats.overdueAmt)}</p>
          <p className="mt-1 text-xs text-slate-400">{stats.overdueCount} past due date</p>
        </div>
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Paid Out</p>
          <p className="mt-1 text-2xl font-bold text-good">{formatINRCompact(stats.paidAmt)}</p>
          <p className="mt-1 text-xs text-slate-400">{stats.paidCount} settled bill{stats.paidCount !== 1 ? "s" : ""}</p>
        </div>
      </div>

      {risks && risks.supplierPressure.length > 0 && (
        <Panel title="Supplier Pressure (Due within 7 days)" icon={AlertTriangle}>
          <ul className="grid gap-2 text-xs sm:grid-cols-2 lg:grid-cols-3">
            {risks.supplierPressure.map((s) => (
              <li key={s.transactionId} className="rounded-lg border border-warn/30 bg-warn/10 p-3">
                <p className="font-semibold text-slate-100">{s.transactionId} • {s.party}</p>
                <p className="mt-1 text-warn">{formatINRCompact(s.amount)} due {s.dueDate}</p>
                {s.note && <p className="mt-0.5 text-slate-300">{s.note}</p>}
              </li>
            ))}
          </ul>
        </Panel>
      )}

      {editing && (
        <TransactionFormModal initial={editing} onSave={handleSave} onDelete={handleDelete} onClose={() => setEditing(null)} />
      )}

      <Panel title="Outgoing Bills">
        {loading && rows.length === 0 ? (
          <p role="status" className="flex items-center gap-2 text-sm text-slate-300">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading payables…
          </p>
        ) : (
          <TransactionTable rows={rows} hasAnyData={rows.length > 0} onClearFilters={load} onEdit={setEditing} />
        )}
      </Panel>
    </div>
  );
}
