import { useCallback, useEffect, useState } from "react";
import { BarChart3, Loader2, RefreshCw, ShieldAlert } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Panel from "../components/ui/Panel.jsx";
import { BTN_GHOST } from "../components/transactions/fieldStyles.js";
import { getDashboard } from "../services/api.js";
import { getRisks } from "../services/forecastApi";
import { formatINRCompact } from "../utils/transactionUtils.js";
import type { DashboardResponse, RisksResponse } from "../types/api";

const AXIS = { fill: "#cbd5e1", fontSize: 12 };

export default function AnalyticsPage() {
  const [dash, setDash] = useState<DashboardResponse | null>(null);
  const [risks, setRisks] = useState<RisksResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [d, r] = await Promise.all([getDashboard(), getRisks(90)]);
      setDash(d);
      setRisks(r);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Analytics</h1>
          <p className="mt-1 text-slate-200">Monthly cash flow comparisons and 90-day customer concentration risk.</p>
        </div>
        <button type="button" onClick={load} className={BTN_GHOST}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </button>
      </header>

      {error && <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 p-3 text-sm text-red-200">{error}</p>}

      {loading && !dash ? (
        <p role="status" className="flex items-center gap-2 text-sm text-slate-300">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading analytics…
        </p>
      ) : (
        <div className="grid gap-4 xl:grid-cols-2">
          <Panel title="Monthly Inflow vs Outflow (₹ Lakhs)" icon={BarChart3}>
            <div className="h-[290px]" role="img" aria-label="Monthly income and expense bar chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dash?.cashFlow ?? []}>
                  <CartesianGrid vertical={false} stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="month" tick={AXIS} axisLine={false} tickLine={false} />
                  <YAxis tickFormatter={(v) => `₹${v}L`} tick={AXIS} axisLine={false} tickLine={false} width={52} />
                  <Tooltip
                    formatter={(v, n) => [`₹${v} L`, n === "income" ? "Income" : "Expenses"]}
                    contentStyle={{ background: "#050d22", border: "1px solid rgba(56,189,248,0.4)", borderRadius: 8 }}
                  />
                  <Legend />
                  <Bar dataKey="income" name="Income" fill="#38bdf8" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="expenses" name="Expenses" fill="#a78bfa" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <Panel title="90-Day Customer Concentration" icon={ShieldAlert}>
            {risks && risks.customerConcentration.length > 0 ? (
              <div className="space-y-3">
                {risks.customerConcentration.map((c) => (
                  <div key={c.party} className="space-y-1 text-xs">
                    <div className="flex justify-between">
                      <span className="font-medium text-slate-100">{c.party} ({c.count})</span>
                      <span className={c.concentrated ? "font-semibold text-warn" : "text-slate-300"}>
                        {formatINRCompact(c.amount)} • {c.sharePct}%
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-navy-800">
                      <div
                        className={`h-full rounded-full ${c.concentrated ? "bg-warn" : "bg-brand-sky"}`}
                        style={{ width: `${Math.min(100, c.sharePct)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-400">No open incoming receivables in the next 90 days.</p>
            )}
          </Panel>
        </div>
      )}
    </div>
  );
}
