import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  CheckCircle2,
  Loader2,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
  Wallet,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Panel from "../ui/Panel.jsx";
import { BTN_GHOST, BTN_PRIMARY, FIELD } from "../transactions/fieldStyles.js";
import {
  getForecast,
  getOpeningBalance,
  getPredictions,
  getRecommendations,
  getRisks,
  runSimulation,
  setOpeningBalance,
} from "../../services/forecastApi";
import { formatINRCompact } from "../../utils/transactionUtils.js";
import type {
  ForecastResponse,
  Intervention,
  InterventionKind,
  PredictionsResponse,
  RecommendationsResponse,
  RisksResponse,
  SimulateResponse,
} from "../../types/api";

const AXIS = { fill: "#cbd5e1", fontSize: 11 };

export default function CashFlowWorkspace() {
  const [days, setDays] = useState(30);
  const [usePredictions, setUsePredictions] = useState(false);
  const [openingInput, setOpeningInput] = useState("");
  const [openingSaved, setOpeningSaved] = useState(false);
  const [savingBalance, setSavingBalance] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [risks, setRisks] = useState<RisksResponse | null>(null);
  const [recs, setRecs] = useState<RecommendationsResponse | null>(null);
  const [preds, setPreds] = useState<PredictionsResponse | null>(null);

  const [simKind, setSimKind] = useState<InterventionKind>("delay_supplier");
  const [simTxId, setSimTxId] = useState("");
  const [simDays, setSimDays] = useState("14");
  const [simPercent, setSimPercent] = useState("50");
  const [simulating, setSimulating] = useState(false);
  const [simResult, setSimResult] = useState<SimulateResponse | null>(null);
  const [simError, setSimError] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ob, fc, rk, rc, pr] = await Promise.all([
        getOpeningBalance(),
        getForecast(days, usePredictions),
        getRisks(days),
        getRecommendations(days),
        getPredictions(),
      ]);
      setOpeningSaved(ob.isSet);
      setOpeningInput(ob.amount !== null ? String(ob.amount) : "");
      setForecast(fc);
      setRisks(rk);
      setRecs(rc);
      setPreds(pr);
      if (!simTxId) {
        const firstOut = fc.outgoing[0]?.transactionId;
        const firstIn = fc.incoming[0]?.transactionId;
        setSimTxId(firstOut || firstIn || "");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load cash-flow analysis.");
    } finally {
      setLoading(false);
    }
  }, [days, usePredictions, simTxId]);

  useEffect(() => {
    loadAll();
  }, [days, usePredictions]); // eslint-disable-line react-hooks/exhaustive-deps

  async function handleSaveOpening() {
    const val = Number(openingInput);
    if (!Number.isFinite(val)) {
      setError("Enter a valid numeric opening balance.");
      return;
    }
    setSavingBalance(true);
    setError("");
    setNotice("");
    try {
      await setOpeningBalance(val);
      setNotice("Opening balance updated. Forecast recalculated.");
      setSimResult(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't save opening balance.");
    } finally {
      setSavingBalance(false);
    }
  }

  async function handleSimulate(interventions?: Intervention[]) {
    setSimulating(true);
    setSimError("");
    try {
      const ivs: Intervention[] = interventions ?? [
        {
          kind: simKind,
          transactionId: simTxId,
          days: Number(simDays) || 7,
          percent: simKind === "partial_payment" ? Number(simPercent) || 50 : undefined,
        },
      ];
      const result = await runSimulation(days, ivs, usePredictions);
      setSimResult(result);
    } catch (err) {
      setSimError(err instanceof Error ? err.message : "Simulation failed.");
    } finally {
      setSimulating(false);
    }
  }

  const chartData = (forecast?.daily ?? []).map((p, idx) => ({
    date: p.date.slice(5),
    balance: p.balance,
    simulated: simResult?.after_daily[idx]?.balance,
  }));

  const availableTxOptions = simKind === "delay_supplier" ? forecast?.outgoing ?? [] : forecast?.incoming ?? [];

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Cash Flow & Runway</h1>
          <p className="mt-1 text-slate-200">
            Forecast liquidity, spot shortages, simulate interventions, and review delayed-payment risk.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Forecast horizon"
            value={days}
            onChange={(e) => {
              setDays(Number(e.target.value));
              setSimResult(null);
            }}
            className={`${FIELD} w-36`}
          >
            <option value={14}>14 days</option>
            <option value={30}>30 days</option>
            <option value={60}>60 days</option>
            <option value={90}>90 days</option>
          </select>
          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-sky-400/30 bg-navy-900/60 px-3 py-2 text-xs font-medium">
            <input
              type="checkbox"
              checked={usePredictions}
              onChange={(e) => setUsePredictions(e.target.checked)}
              className="accent-brand-cyan"
            />
            Use ML delays
          </label>
          <button type="button" onClick={loadAll} className={BTN_GHOST}>
            <RefreshCw className="h-4 w-4" /> Refresh
          </button>
        </div>
      </header>

      {notice && (
        <p role="status" className="flex items-center gap-2 rounded-lg border border-good/40 bg-good/10 p-3 text-sm text-good">
          <CheckCircle2 className="h-4 w-4" /> {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 p-3 text-sm text-red-200">
          {error}
        </p>
      )}

      {/* Opening balance bar */}
      <Panel title="Opening Cash Balance" icon={Wallet}>
        <div className="flex flex-wrap items-end gap-3">
          <label className="block flex-1 min-w-[200px] max-w-xs text-xs text-slate-300">
            Cash on hand today (INR)
            <input
              type="number"
              step="0.01"
              value={openingInput}
              onChange={(e) => setOpeningInput(e.target.value)}
              placeholder="e.g. 500000"
              className={`${FIELD} mt-1`}
            />
          </label>
          <button type="button" disabled={savingBalance} onClick={handleSaveOpening} className={BTN_PRIMARY}>
            {savingBalance && <Loader2 className="h-4 w-4 animate-spin" />}
            Save Balance
          </button>
          {!openingSaved && (
            <span className="text-xs text-warn">Not set yet — forecast currently starts from ₹0.</span>
          )}
        </div>
      </Panel>

      {loading && !forecast ? (
        <p role="status" className="flex items-center gap-2 text-sm text-slate-300">
          <Loader2 className="h-4 w-4 animate-spin" /> Calculating cash-flow forecast…
        </p>
      ) : forecast ? (
        <>
          {/* Summary cards */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="panel p-4">
              <p className="text-xs text-slate-300">Minimum Balance</p>
              <p className={`mt-1 text-2xl font-bold ${forecast.summary.min_balance < 0 ? "text-bad" : "text-good"}`}>
                {formatINRCompact(forecast.summary.min_balance)}
              </p>
              <p className="mt-1 text-xs text-slate-400">on {forecast.summary.min_balance_date}</p>
            </div>
            <div className="panel p-4">
              <p className="text-xs text-slate-300">Earliest Shortage</p>
              <p className="mt-1 text-2xl font-bold text-slate-100">
                {forecast.summary.earliest_negative_date ?? "None"}
              </p>
              <p className="mt-1 text-xs text-slate-400">within next {forecast.days} days</p>
            </div>
            <div className="panel p-4">
              <p className="text-xs text-slate-300">Shortage Days</p>
              <p className={`mt-1 text-2xl font-bold ${forecast.summary.shortage_days > 0 ? "text-bad" : "text-good"}`}>
                {forecast.summary.shortage_days}
              </p>
              <p className="mt-1 text-xs text-slate-400">days below ₹0</p>
            </div>
            <div className="panel p-4">
              <p className="text-xs text-slate-300">Peak Shortfall</p>
              <p className="mt-1 text-2xl font-bold text-warn">
                {formatINRCompact(forecast.summary.shortage_amount)}
              </p>
              <p className="mt-1 text-xs text-slate-400">
                {forecast.uses_predictions ? "ML-adjusted" : "Deterministic"}
              </p>
            </div>
          </div>

          {/* Forecast chart */}
          <Panel title="Projected Cash Balance" icon={Activity}>
            <div className="h-[280px]" role="img" aria-label="Projected daily cash balance">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="cfBase" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0" stopColor="#38bdf8" stopOpacity={0.45} />
                      <stop offset="1" stopColor="#0ea5e9" stopOpacity={0.05} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid vertical={false} stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="date" tick={AXIS} axisLine={false} tickLine={false} />
                  <YAxis tickFormatter={(v) => formatINRCompact(Number(v))} tick={AXIS} axisLine={false} tickLine={false} width={72} />
                  <ReferenceLine y={0} stroke="#f43f5e" strokeDasharray="4 4" />
                  <Tooltip
                    formatter={(v, name) => [formatINRCompact(Number(v)), name === "simulated" ? "Simulated" : "Baseline"]}
                    contentStyle={{ background: "#050d22", border: "1px solid rgba(56,189,248,0.4)", borderRadius: 8 }}
                  />
                  <Area type="monotone" dataKey="balance" stroke="#38bdf8" strokeWidth={2} fill="url(#cfBase)" />
                  {simResult && (
                    <Area type="monotone" dataKey="simulated" stroke="#10d9a0" strokeWidth={2} fill="none" strokeDasharray="5 3" />
                  )}
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-400">
              {forecast.assumptions.map((a) => <li key={a}>{a}</li>)}
            </ul>
          </Panel>

          {/* Simulator + Risks */}
          <div className="grid gap-4 xl:grid-cols-2">
            <Panel title="What-If Simulator" icon={SlidersHorizontal}>
              <div className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block text-xs text-slate-300">
                    Action
                    <select
                      value={simKind}
                      onChange={(e) => {
                        const next = e.target.value as InterventionKind;
                        setSimKind(next);
                        const list = next === "delay_supplier" ? forecast.outgoing : forecast.incoming;
                        setSimTxId(list[0]?.transactionId ?? "");
                      }}
                      className={`${FIELD} mt-1`}
                    >
                      <option value="delay_supplier">Delay supplier payment</option>
                      <option value="collect_earlier">Collect receivable earlier</option>
                      <option value="partial_payment">Request partial payment</option>
                    </select>
                  </label>
                  <label className="block text-xs text-slate-300">
                    Transaction
                    <select value={simTxId} onChange={(e) => setSimTxId(e.target.value)} className={`${FIELD} mt-1`}>
                      {availableTxOptions.length === 0 ? (
                        <option value="">No eligible unpaid items</option>
                      ) : (
                        availableTxOptions.map((tx) => (
                          <option key={tx.transactionId} value={tx.transactionId}>
                            {tx.transactionId} • {tx.party} ({formatINRCompact(tx.amount)})
                          </option>
                        ))
                      )}
                    </select>
                  </label>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block text-xs text-slate-300">
                    Days
                    <input type="number" min="1" max="365" value={simDays} onChange={(e) => setSimDays(e.target.value)} className={`${FIELD} mt-1`} />
                  </label>
                  {simKind === "partial_payment" && (
                    <label className="block text-xs text-slate-300">
                      Percent (%)
                      <input type="number" min="1" max="99" value={simPercent} onChange={(e) => setSimPercent(e.target.value)} className={`${FIELD} mt-1`} />
                    </label>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={simulating || !simTxId}
                    onClick={() => handleSimulate()}
                    className={BTN_PRIMARY}
                  >
                    {simulating && <Loader2 className="h-4 w-4 animate-spin" />}
                    Run simulation
                  </button>
                  {simResult && (
                    <button type="button" onClick={() => setSimResult(null)} className={BTN_GHOST}>
                      Reset
                    </button>
                  )}
                </div>
                {simError && <p role="alert" className="text-xs text-red-200">{simError}</p>}
                {simResult && (
                  <div className="rounded-xl border border-sky-400/20 bg-navy-900/60 p-3 text-xs">
                    <p className="font-semibold text-good">
                      {simResult.eliminates_shortage
                        ? "This action eliminates the projected cash shortage!"
                        : `Min balance change: ${simResult.min_balance_change >= 0 ? "+" : ""}${formatINRCompact(simResult.min_balance_change)}`}
                    </p>
                    <p className="mt-1 text-slate-300">
                      Shortage days: {simResult.before.shortage_days} → {simResult.after.shortage_days} • Min balance: {formatINRCompact(simResult.before.min_balance)} → {formatINRCompact(simResult.after.min_balance)}
                    </p>
                  </div>
                )}
              </div>
            </Panel>

            <Panel title="Risk Drivers & Concentration" icon={AlertTriangle}>
              {risks && risks.customerConcentration.length > 0 ? (
                <ul className="space-y-2 text-xs">
                  {risks.customerConcentration.slice(0, 5).map((c) => (
                    <li key={c.party} className="flex items-center justify-between rounded-lg border border-sky-400/15 bg-navy-900/40 px-3 py-2">
                      <div>
                        <p className="font-medium text-slate-100">{c.party}</p>
                        <p className="text-slate-400">{c.count} unpaid receivable{c.count !== 1 ? "s" : ""}</p>
                      </div>
                      <div className="text-right">
                        <p className="font-semibold">{formatINRCompact(c.amount)}</p>
                        <p className={c.concentrated ? "text-warn" : "text-slate-400"}>
                          {c.sharePct}% share {c.concentrated ? "(High)" : ""}
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-400">No unpaid incoming receivables inside this horizon.</p>
              )}
            </Panel>
          </div>

          {/* Recommendations + ML Predictions */}
          <div className="grid gap-4 xl:grid-cols-2">
            <Panel title="Recommended Actions" icon={Sparkles}>
              {recs?.recommendations.length ? (
                <ul className="space-y-3 text-xs">
                  {recs.recommendations.slice(0, 5).map((r) => (
                    <li key={r.id} className="rounded-xl border border-sky-400/20 bg-navy-900/50 p-3">
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-semibold text-slate-100">{r.title}</p>
                        {r.eliminatesShortage && (
                          <span className="shrink-0 rounded bg-good/20 px-2 py-0.5 text-[10px] font-semibold text-good">
                            Fixes Shortage
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-slate-300">
                        Min balance: {r.minBalanceChange >= 0 ? "+" : ""}{formatINRCompact(r.minBalanceChange)} • Shortage days: {r.before.shortage_days} → {r.after.shortage_days}
                      </p>
                      <p className="mt-1 text-slate-400">{r.tradeoffs[0]}</p>
                      <button
                        type="button"
                        onClick={() => handleSimulate(r.interventions)}
                        className="mt-2 text-xs font-medium text-brand-sky hover:text-brand-cyan"
                      >
                        Preview on chart →
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-300">{recs?.message ?? "No recommendations needed."}</p>
              )}
            </Panel>

            <Panel title="Delayed-Payment Predictions" icon={BrainCircuit}>
              {preds?.modelAvailable ? (
                <ul className="space-y-2 text-xs">
                  <li className="text-slate-400">
                    Model: <strong className="text-slate-200">{preds.modelType}</strong> ({preds.sampleSize} paid invoices analyzed)
                  </li>
                  {preds.predictions.slice(0, 6).map((p) => (
                    <li key={p.transactionId} className="flex items-center justify-between rounded-lg border border-sky-400/15 bg-navy-900/40 px-3 py-2">
                      <div>
                        <p className="font-medium text-slate-100">{p.transactionId} • {p.party}</p>
                        <p className="text-slate-400">
                          Due {p.dueDate} → Est. {p.expectedPaymentDate} ({p.predictedDelayDays}d delay)
                        </p>
                      </div>
                      <div className="text-right">
                        <p className={p.lateProbability >= 0.5 ? "font-semibold text-warn" : "text-good"}>
                          {Math.round(p.lateProbability * 100)}% late
                        </p>
                        <p className="text-[10px] uppercase text-slate-400">{p.confidence} conf.</p>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-300">{preds?.message ?? "Insufficient paid invoice history."}</p>
              )}
            </Panel>
          </div>
        </>
      ) : null}
    </div>
  );
}
