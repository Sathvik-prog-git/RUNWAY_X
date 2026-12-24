import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { CheckCircle2, ClipboardList, Loader2, Pencil, Plus, RefreshCw, Search, Trash2, X } from "lucide-react";
import Panel from "../components/ui/Panel.jsx";
import { BTN_GHOST, BTN_PRIMARY, FIELD } from "../components/transactions/fieldStyles.js";
import {
  createOrder,
  deleteOrder,
  getOrders,
  updateOrder,
  type Order,
  type OrderInput,
  type OrderStatus,
  type OrderType,
} from "../services/operationsApi";
import { formatDate, formatINR, formatINRCompact, todayISO } from "../utils/transactionUtils.js";

const ORDER_STATUSES: OrderStatus[] = ["Draft", "Confirmed", "In Production", "Delivered", "Cancelled"];
const STATUS_STYLE: Record<OrderStatus, string> = {
  Draft: "bg-slate-500/20 text-slate-300",
  Confirmed: "bg-brand-sky/20 text-brand-sky",
  "In Production": "bg-warn/20 text-warn",
  Delivered: "bg-good/20 text-good",
  Cancelled: "bg-bad/20 text-bad",
};

function OrderModal({
  initial,
  onSave,
  onDelete,
  onClose,
}: {
  initial?: Order | null;
  onSave: (payload: OrderInput, originalId?: string) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  onClose: () => void;
}) {
  const isEdit = Boolean(initial);
  const [orderId, setOrderId] = useState(initial?.orderId ?? "");
  const [orderType, setOrderType] = useState<OrderType>(initial?.orderType ?? "Sales Order");
  const [counterparty, setCounterparty] = useState(initial?.counterparty ?? "");
  const [item, setItem] = useState(initial?.item ?? "");
  const [quantity, setQuantity] = useState(initial ? String(initial.quantity) : "100");
  const [unitPrice, setUnitPrice] = useState(initial ? String(initial.unitPrice) : "");
  const [orderDate, setOrderDate] = useState(initial?.orderDate ?? todayISO());
  const [expectedDelivery, setExpectedDelivery] = useState(initial?.expectedDelivery ?? todayISO());
  const [status, setStatus] = useState<OrderStatus>(initial?.status ?? "Confirmed");
  const [notes, setNotes] = useState(initial?.notes ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    const qty = Number(quantity);
    const price = Number(unitPrice);
    if (!orderId.trim() || !counterparty.trim() || !item.trim()) {
      setError("Order ID, customer/supplier, and item are required.");
      return;
    }
    if (!Number.isFinite(qty) || qty <= 0 || !Number.isFinite(price) || price <= 0) {
      setError("Quantity and unit price must be positive numbers.");
      return;
    }
    if (expectedDelivery < orderDate) {
      setError("Expected delivery cannot be before order date.");
      return;
    }
    setBusy(true);
    try {
      await onSave(
        {
          orderId: orderId.trim(),
          orderType,
          counterparty: counterparty.trim(),
          item: item.trim(),
          quantity: qty,
          unitPrice: price,
          orderDate,
          expectedDelivery,
          status,
          notes: notes.trim(),
        },
        initial?.orderId
      );
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save order.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/75 p-4 backdrop-blur-sm" role="dialog" aria-modal="true">
      <div className="panel w-full max-w-lg p-6">
        <div className="flex items-center justify-between border-b border-sky-400/20 pb-3">
          <h2 className="text-lg font-semibold">{isEdit ? `Edit ${initial?.orderId}` : "New Order"}</h2>
          <button type="button" onClick={onClose} aria-label="Close"><X className="h-5 w-5 text-slate-300" /></button>
        </div>
        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs text-slate-300">Order ID *
              <input required value={orderId} onChange={(e) => setOrderId(e.target.value)} placeholder="SO-2026-001" className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Order Type *
              <select value={orderType} onChange={(e) => setOrderType(e.target.value as OrderType)} className={`${FIELD} mt-1`}>
                <option value="Sales Order">Sales Order</option>
                <option value="Purchase Order">Purchase Order</option>
              </select>
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs text-slate-300">Customer / Supplier *
              <input required value={counterparty} onChange={(e) => setCounterparty(e.target.value)} placeholder="Orion Hydraulics" className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Item / Product *
              <input required value={item} onChange={(e) => setItem(e.target.value)} placeholder="CNC Steel Flange" className={`${FIELD} mt-1`} />
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block text-xs text-slate-300">Quantity *
              <input type="number" min="0.01" step="0.01" required value={quantity} onChange={(e) => setQuantity(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Unit Price (INR) *
              <input type="number" min="0.01" step="0.01" required value={unitPrice} onChange={(e) => setUnitPrice(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Status
              <select value={status} onChange={(e) => setStatus(e.target.value as OrderStatus)} className={`${FIELD} mt-1`}>
                {ORDER_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs text-slate-300">Order Date *
              <input type="date" required value={orderDate} onChange={(e) => setOrderDate(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <label className="block text-xs text-slate-300">Expected Delivery *
              <input type="date" required value={expectedDelivery} onChange={(e) => setExpectedDelivery(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
          </div>
          <label className="block text-xs text-slate-300">Notes
            <input value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Optional delivery or payment terms" className={`${FIELD} mt-1`} />
          </label>
          {error && <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 px-3 py-2 text-xs text-red-200">{error}</p>}
          <div className="flex items-center justify-between border-t border-sky-400/20 pt-3">
            <div>
              {isEdit && initial && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try { await onDelete(initial.orderId); onClose(); } catch (err) { setError(err instanceof Error ? err.message : "Delete failed."); setBusy(false); }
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
                {isEdit ? "Save Changes" : "Create Order"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [showCreate, setShowCreate] = useState(false);
  const [editing, setEditing] = useState<Order | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setOrders(await getOrders({ type: typeFilter, status: statusFilter, search }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load orders.");
    } finally {
      setLoading(false);
    }
  }, [typeFilter, statusFilter, search]);

  useEffect(() => { load(); }, [load]);

  const stats = useMemo(() => {
    const today = todayISO();
    const active = orders.filter((o) => o.status !== "Cancelled");
    const sales = active.filter((o) => o.orderType === "Sales Order");
    const pos = active.filter((o) => o.orderType === "Purchase Order");
    const inProd = active.filter((o) => o.status === "In Production");
    const overdue = active.filter((o) => o.status !== "Delivered" && o.expectedDelivery < today);
    return {
      salesVal: sales.reduce((s, o) => s + o.totalAmount, 0),
      salesCnt: sales.length,
      poVal: pos.reduce((s, o) => s + o.totalAmount, 0),
      poCnt: pos.length,
      inProdCnt: inProd.length,
      overdueCnt: overdue.length,
    };
  }, [orders]);

  async function handleSave(payload: OrderInput, originalId?: string) {
    if (originalId) {
      await updateOrder(originalId, payload);
      setNotice(`Updated order ${payload.orderId}.`);
    } else {
      await createOrder(payload);
      setNotice(`Created order ${payload.orderId}.`);
    }
    await load();
  }

  async function handleDelete(id: string) {
    await deleteOrder(id);
    setNotice(`Deleted order ${id}.`);
    await load();
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Orders</h1>
          <p className="mt-1 text-slate-200">Manage customer sales orders and supplier purchase orders tied to production.</p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={load} className={BTN_GHOST}><RefreshCw className="h-4 w-4" /> Refresh</button>
          <button type="button" onClick={() => { setShowCreate(true); setNotice(""); }} className={BTN_PRIMARY}>
            <Plus className="h-4 w-4" /> New Order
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
          <p className="text-xs text-slate-300">Sales Orders</p>
          <p className="mt-1 text-2xl font-bold text-good">{formatINRCompact(stats.salesVal)}</p>
          <p className="mt-1 text-xs text-slate-400">{stats.salesCnt} active order{stats.salesCnt !== 1 ? "s" : ""}</p>
        </div>
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Purchase Orders</p>
          <p className="mt-1 text-2xl font-bold text-violet-300">{formatINRCompact(stats.poVal)}</p>
          <p className="mt-1 text-xs text-slate-400">{stats.poCnt} active order{stats.poCnt !== 1 ? "s" : ""}</p>
        </div>
        <div className="panel p-4">
          <p className="text-xs text-slate-300">In Production</p>
          <p className="mt-1 text-2xl font-bold text-warn">{stats.inProdCnt}</p>
          <p className="mt-1 text-xs text-slate-400">linked to shop floor</p>
        </div>
        <div className="panel p-4">
          <p className="text-xs text-slate-300">Overdue Deliveries</p>
          <p className={`mt-1 text-2xl font-bold ${stats.overdueCnt ? "text-bad" : "text-good"}`}>{stats.overdueCnt}</p>
          <p className="mt-1 text-xs text-slate-400">past expected date</p>
        </div>
      </div>

      {(showCreate || editing) && (
        <OrderModal initial={editing} onSave={handleSave} onDelete={handleDelete} onClose={() => { setShowCreate(false); setEditing(null); }} />
      )}

      <Panel title="Order Book" icon={ClipboardList}>
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-brand-sky" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search order ID, party, item" className={`${FIELD} pl-9`} />
          </div>
          <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className={FIELD}>
            <option value="All">All types</option>
            <option value="Sales Order">Sales Orders</option>
            <option value="Purchase Order">Purchase Orders</option>
          </select>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className={FIELD}>
            <option value="All">All statuses</option>
            {ORDER_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>

        {loading && orders.length === 0 ? (
          <p role="status" className="flex items-center gap-2 text-sm text-slate-300"><Loader2 className="h-4 w-4 animate-spin" /> Loading orders…</p>
        ) : orders.length === 0 ? (
          <div className="flex flex-col items-center gap-3 py-10 text-center">
            <ClipboardList className="h-10 w-10 text-brand-sky" strokeWidth={1.5} />
            <p className="font-medium">No orders yet</p>
            <p className="max-w-sm text-sm text-slate-400">Create your first Sales Order or Purchase Order to start tracking fulfillment and delivery timelines.</p>
            <button type="button" onClick={() => setShowCreate(true)} className={BTN_PRIMARY}><Plus className="h-4 w-4" /> Create first order</button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] text-left text-sm">
              <thead className="border-b border-sky-400/15 text-xs text-slate-300">
                <tr>
                  {["Order ID", "Type", "Party", "Item", "Qty", "Total", "Delivery", "Status", ""].map((h) => (
                    <th key={h} className="py-2 pr-4 font-medium">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {orders.map((o) => (
                  <tr key={o.orderId} className="border-b border-sky-400/10 last:border-0 hover:bg-white/[0.03]">
                    <td className="py-3 pr-4 font-medium">{o.orderId}</td>
                    <td className="py-3 pr-4 text-xs text-slate-300">{o.orderType}</td>
                    <td className="py-3 pr-4">{o.counterparty}</td>
                    <td className="py-3 pr-4 text-slate-200">{o.item}</td>
                    <td className="py-3 pr-4">{o.quantity}</td>
                    <td className={`py-3 pr-4 font-medium ${o.orderType === "Sales Order" ? "text-good" : "text-violet-300"}`}>
                      {formatINR(o.totalAmount)}
                    </td>
                    <td className="py-3 pr-4 text-slate-300">{formatDate(o.expectedDelivery)}</td>
                    <td className="py-3 pr-4">
                      <span className={`rounded-md px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLE[o.status]}`}>{o.status}</span>
                    </td>
                    <td className="py-3 text-right">
                      <button type="button" onClick={() => setEditing(o)} className="inline-flex items-center gap-1 rounded-md border border-sky-400/25 px-2.5 py-1 text-xs text-brand-sky hover:border-brand-cyan">
                        <Pencil className="h-3 w-3" /> Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
