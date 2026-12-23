import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { CheckCircle2, Factory, Loader2, Pencil, Plus, RefreshCw, Search, Trash2, X } from "lucide-react";
import Panel from "../components/ui/Panel.jsx";
import { BTN_GHOST, BTN_PRIMARY, FIELD } from "../components/transactions/fieldStyles.js";
import {
  createManufacturingRun,
  deleteManufacturingRun,
  getManufacturingRuns,
  updateManufacturingRun,
  type ManufacturingRun,
  type ManufacturingRunInput,
  type MfgStatus,
} from "../services/operationsApi";
import { formatDate, formatINRCompact, todayISO } from "../utils/transactionUtils.js";

const MFG_STATUSES: MfgStatus[] = ["Planned", "In Progress", "Quality Check", "Completed", "Delayed"];
const STATUS_STYLE: Record<MfgStatus, string> = {
  Planned: "bg-slate-500/20 text-slate-300",
  "In Progress": "bg-brand-sky/20 text-brand-sky",
  "Quality Check": "bg-brand-violet/25 text-violet-300",
  Completed: "bg-good/20 text-good",
  Delayed: "bg-bad/20 text-bad",
};

function RunModal({
  initial,
  onSave,
  onDelete,
  onClose,
}: {
  initial?: ManufacturingRun | null;
  onSave: (payload: ManufacturingRunInput, originalId?: string) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  onClose: () => void;
}) {
  const isEdit = Boolean(initial);
  const [runId, setRunId] = useState(initial?.runId ?? "");
  const [productName, setProductName] = useState(initial?.productName ?? "");
  const [orderRef, setOrderRef] = useState(initial?.orderRef ?? "");
  const [machineLine, setMachineLine] = useState(initial?.machineLine ?? "Line A");
  const [batchSize, setBatchSize] = useState(initial ? String(initial.batchSize) : "100");
  const [completedQty, setCompletedQty] = useState(initial ? String(initial.completedQty) : "0");
  const [unitCost, setUnitCost] = useState(initial ? String(initial.unitCost) : "500");
  const [startDate, setStartDate] = useState(initial?.startDate ?? todayISO());
  const [targetDate, setTargetDate] = useState(initial?.targetDate ?? todayISO());
  const [status, setStatus] = useState<MfgStatus>(initial?.status ?? "Planned");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    const batch = Number(batchSize);
    const done = Number(completedQty);
    const cost = Number(unitCost);
    if (!runId.trim() || !productName.trim()) {
      setError("Run ID and product name are required.");
      return;
    }
    if (!Number.isFinite(batch) || batch <= 0 || done < 0 || done > batch) {
      setError("Completed quantity must be between 0 and batch size.");
      return;
    }
    if (targetDate < startDate) {
      setError("Target date cannot be before start date.");
      return;
    }
    setBusy(true);
    try {
      await onSave(
        {
          runId: runId.trim(),
          productName: productName.trim(),
          orderRef: orderRef.trim() || null,
          machineLine: machineLine.trim() || "Line A",
          batchSize: batch,
          completedQty: done,
          unitCost: Number.isFinite(cost) && cost >= 0 ? cost : 0,
          startDate,
          targetDate,
          status,
        },
        initial?.runId
      );
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save run.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/75 p-4 backdrop-blur-sm" role="dialog" aria-modal="true">
      <div className="panel w-full max-w-lg p-6">
        <div className="flex items-center justify-between border-b border-sky-400/20 pb-3">
          <h2 className="text-lg font-semibold">{isEdit ? `Edit ${initial?.runId}` : "New Production Run"}</h2>
          <button type="button" onClick={onClose} aria-label="Close"><X className="h-5 w-5 text-slate-300" /></button>
        </div>
        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs text-slate-300">Run ID *
              <input required value={runId} onChange={(e) => setRunId(e.target.value)} placeholder="MFG-2026-001" className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Machine / Line
              <input value={machineLine} onChange={(e) => setMachineLine(e.target.value)} placeholder="CNC Line A" className={`${FIELD} mt-1`} />
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs text-slate-300">Product Name *
              <input required value={productName} onChange={(e) => setProductName(e.target.value)} placeholder="Hydraulic Valve Housing" className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Linked Order ID
              <input value={orderRef} onChange={(e) => setOrderRef(e.target.value)} placeholder="SO-2026-001 (optional)" className={`${FIELD} mt-1`} />
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block text-xs text-slate-300">Batch Size *
              <input type="number" min="1" step="1" required value={batchSize} onChange={(e) => setBatchSize(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Completed Qty
              <input type="number" min="0" step="1" value={completedQty} onChange={(e) => setCompletedQty(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Unit Cost (INR)
              <input type="number" min="0" step="0.01" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block text-xs text-slate-300">Start Date *
              <input type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Target Date *
              <input type="date" required value={targetDate} onChange={(e) => setTargetDate(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Status
              <select value={status} onChange={(e) => setStatus(e.target.value as MfgStatus)} className={`${FIELD} mt-1`}>
                {MFG_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
          </div>
          {error && <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 px-3 py-2 text-xs text-red-200">{error}</p>}
          <div className="flex items-center justify-between border-t border-sky-400/20 pt-3">
            <div>
              {isEdit && initial && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try { await onDelete(initial.runId); onClose(); } catch (err) { setError(err instanceof Error ? err.message : "Delete failed."); setBusy(false); }
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-bad/40 bg-bad/10 px-3 py-1.5 text-xs text-red-200 hover:bg-bad/20"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Delete
                </button>
              )}
            </div>
            <div className="flex gap-2">
              <button type="button" onClick={onClose} className={BTN_GHOST}>Cancel</button>
              <button type="submit" disabled={busy} className={BTN_PRIMARY}>
                {busy && <Loader2 className="h-4 w-4 animate-spin" />}
                {isEdit ? "Save Changes" : "Create Run"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function ManufacturingPage() {
  const [runs, setRuns] = useState<ManufacturingRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [showCreate, setShowCreate] = useState(false);
  const [editing, setEditing] = useState<ManufacturingRun | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setRuns(await getManufacturingRuns({ status: statusFilter, search }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load manufacturing runs.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => { load(); }, [load]);

  const stats = useMemo(() => {
    const today = todayISO();
    const totalBatch = runs.reduce((s, r) => s + r.batchSize, 0);
    const totalDone = runs.reduce((s, r) => s + r.completedQty, 0);
    const active = runs.filter((r) => r.status !== "Completed").length;
    const delayed = runs.filter((r) => r.status === "Delayed" || (r.status !== "Completed" && r.targetDate < today)).length;
    const totalCost = runs.reduce((s, r) => s + r.totalCost, 0);
    return {
      active,
      completionPct: totalBatch > 0 ? Math.round((totalDone / totalBatch) * 100) : 0,
      totalDone,
      totalBatch,
      totalCost,
      delayed,
    };
  }, [runs]);

  async function handleSave(payload: ManufacturingRunInput, originalId?: string) {
    if (originalId) {
      await updateManufacturingRun(originalId, payload);
      setNotice(`Updated run ${payload.runId}.`);
    } else {
      await createManufacturingRun(payload);
      setNotice(`Created production run ${payload.runId}.`);
    }
    await load();
  }

  async function handleDelete(id: string) {
    await deleteManufacturingRun(id);
    setNotice(`Deleted production run ${id}.`);
    await load();
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Manufacturing</h1>
          <p className="mt-1 text-slate-200">Track production batches, unit costs, completion progress, and schedule delays.</p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={load} className={BTN_GHOST}><RefreshCw className="h-4 w-4" /> Refresh</button>
          <button type="button" onClick={() => { setShowCreate(true); setNotice(""); }} className={BTN_PRIMARY}>
            <Plus className="h-4 w-4" /> New Run
          </button>
        </div>
      </header>

      {notice && (
        <p role="status" className="flex items-center gap-2 rounded-lg border border-good/40 bg-good/10 p-3 text-sm text-good">
          <CheckCircle2 className="h-4 w-4" /> {notice}
        </p>
      )}
      {error && <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 p-3 text-sm text-red-200">{error}</p>}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Active Runs</p>
          <p className="mt-1 text-2xl font-bold text-brand-sky">{stats.active}</p>
          <p className="mt-1 text-xs text-slate-400">across {runs.length} total batch{runs.length !== 1 ? "es" : ""}</p>
        </div>
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Completion Rate</p>
          <p className="mt-1 text-2xl font-bold text-good">{stats.completionPct}%</p>
          <p className="mt-1 text-xs text-slate-400">{stats.totalDone} / {stats.totalBatch} units</p>
        </div>
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Production Cost</p>
          <p className="mt-1 text-2xl font-bold text-violet-300">{formatINRCompact(stats.totalCost)}</p>
          <p className="mt-1 text-xs text-slate-400">total batch commitment</p>
        </div>
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Delayed Batches</p>
          <p className={`mt-1 text-2xl font-bold ${stats.delayed ? "text-bad" : "text-good"}`}>{stats.delayed}</p>
          <p className="mt-1 text-xs text-slate-400">needs floor attention</p>
        </div>
      </div>

      {(showCreate || editing) && (
        <RunModal initial={editing} onSave={handleSave} onDelete={handleDelete} onClose={() => { setShowCreate(false); setEditing(null); }} />
      )}

      <Panel title="Production Runs" icon={Factory}>
        <div className="mb-4 grid gap-3 sm:grid-cols-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-brand-sky" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search run ID, product, line, order" className={`${FIELD} pl-9`} />
          </div>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className={FIELD}>
            <option value="All">All statuses</option>
            {MFG_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>

        {loading && runs.length === 0 ? (
          <p role="status" className="flex items-center gap-2 text-sm text-slate-300"><Loader2 className="h-4 w-4 animate-spin" /> Loading production runs…</p>
        ) : runs.length === 0 ? (
          <div className="flex flex-col items-center gap-3 py-10 text-center">
            <Factory className="h-10 w-10 text-brand-sky" strokeWidth={1.5} />
            <p className="font-medium">No production runs yet</p>
            <p className="max-w-sm text-sm text-slate-400">Log your first manufacturing batch to monitor progress, costs, and schedule risks.</p>
            <button type="button" onClick={() => setShowCreate(true)} className={BTN_PRIMARY}><Plus className="h-4 w-4" /> Create first run</button>
          </div>
        ) : (
          <div className="space-y-3">
            {runs.map((r) => (
              <div key={r.runId} className="rounded-xl border border-sky-400/20 bg-navy-900/50 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-slate-100">{r.runId}</span>
                      <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${STATUS_STYLE[r.status]}`}>{r.status}</span>
                      {r.orderRef && <span className="rounded bg-navy-800 px-2 py-0.5 text-xs text-slate-300">Order: {r.orderRef}</span>}
                    </div>
                    <p className="mt-1 text-sm text-slate-200">{r.productName} • <span className="text-slate-400">{r.machineLine}</span></p>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="text-right text-xs">
                      <p className="font-semibold text-slate-100">{formatINRCompact(r.totalCost)}</p>
                      <p className="text-slate-400">Target {formatDate(r.targetDate)}</p>
                    </div>
                    <button type="button" onClick={() => setEditing(r)} className="inline-flex items-center gap-1 rounded-md border border-sky-400/25 px-2.5 py-1 text-xs text-brand-sky hover:border-brand-cyan">
                      <Pencil className="h-3 w-3" /> Edit
                    </button>
                  </div>
                </div>
                <div className="mt-3">
                  <div className="mb-1 flex justify-between text-xs text-slate-300">
                    <span>Progress: {r.completedQty} / {r.batchSize} units</span>
                    <span>{r.progressPct}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-navy-800">
                    <div className={`h-full rounded-full ${r.status === "Delayed" ? "bg-bad" : r.status === "Completed" ? "bg-good" : "bg-brand-sky"}`} style={{ width: `${Math.min(100, r.progressPct)}%` }} />
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
