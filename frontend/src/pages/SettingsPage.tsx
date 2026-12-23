import { useEffect, useState } from "react";
import { CheckCircle2, Loader2, ShieldCheck, User, Wallet } from "lucide-react";
import Panel from "../components/ui/Panel.jsx";
import { BTN_PRIMARY, FIELD } from "../components/transactions/fieldStyles.js";
import { useAuth } from "../components/auth/AuthContext.jsx";
import { getOpeningBalance, setOpeningBalance } from "../services/forecastApi";
import type { AuthUser } from "../types/api";

export default function SettingsPage() {
  const { user } = useAuth() as { user: AuthUser | null };
  const [balanceInput, setBalanceInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    getOpeningBalance()
      .then((ob) => setBalanceInput(ob.amount !== null ? String(ob.amount) : ""))
      .catch(() => {});
  }, []);

  async function handleSaveBalance() {
    const val = Number(balanceInput);
    if (!Number.isFinite(val)) {
      setError("Enter a valid numeric amount.");
      return;
    }
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await setOpeningBalance(val);
      setNotice("Opening cash balance saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save balance.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Settings</h1>
        <p className="mt-1 text-slate-200">Manage workspace defaults, opening balance, and account security details.</p>
      </header>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Account & Workspace" icon={User}>
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between border-b border-sky-400/15 pb-2">
              <dt className="text-slate-400">Email</dt>
              <dd className="font-medium text-slate-100">{user?.email ?? "—"}</dd>
            </div>
            <div className="flex justify-between border-b border-sky-400/15 pb-2">
              <dt className="text-slate-400">Role</dt>
              <dd className="font-medium text-brand-sky">{user?.role ?? "—"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-400">User ID</dt>
              <dd className="font-mono text-slate-300">{user?.id ?? "—"}</dd>
            </div>
          </dl>
        </Panel>

        <Panel title="Opening Cash Balance" icon={Wallet}>
          <p className="text-xs text-slate-300">Used as the starting point for every forecast, runway, and simulation calculation.</p>
          <div className="mt-3 flex flex-wrap items-end gap-3">
            <label className="block flex-1 min-w-[180px] text-xs text-slate-300">
              Amount (INR)
              <input type="number" step="0.01" value={balanceInput} onChange={(e) => setBalanceInput(e.target.value)} className={`${FIELD} mt-1`} />
            </label>
            <button type="button" disabled={saving} onClick={handleSaveBalance} className={BTN_PRIMARY}>
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              Save
            </button>
          </div>
          {notice && <p role="status" className="mt-2 flex items-center gap-1.5 text-xs text-good"><CheckCircle2 className="h-3.5 w-3.5" /> {notice}</p>}
          {error && <p role="alert" className="mt-2 text-xs text-red-200">{error}</p>}
        </Panel>
      </div>

      <Panel title="Security Posture" icon={ShieldCheck}>
        <ul className="space-y-2 text-xs text-slate-300">
          <li>• Session stored in an <strong>HttpOnly</strong>, <strong>SameSite</strong> cookie (raw tokens never stored in browser storage or DB).</li>
          <li>• State-changing requests protected by <strong>Origin allow-list</strong> and per-session <strong>X-CSRF-Token</strong>.</li>
          <li>• Financial data strictly isolated per company workspace with immutable audit logging.</li>
        </ul>
      </Panel>
    </div>
  );
}
