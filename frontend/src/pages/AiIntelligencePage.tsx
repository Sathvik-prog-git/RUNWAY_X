import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, BrainCircuit, Info, Lightbulb, Loader2, MessageSquareText, OctagonAlert, RefreshCw, Sparkles } from "lucide-react";
import Panel from "../components/ui/Panel.jsx";
import AiChatPanel from "../components/ai/AiChatPanel";
import { BTN_GHOST, FIELD } from "../components/transactions/fieldStyles.js";
import { getPredictions, getRecommendations } from "../services/forecastApi";
import { getAiSuggestions, type AiSuggestion } from "../services/operationsApi";
import { formatINRCompact } from "../utils/transactionUtils.js";
import type { PredictionsResponse, RecommendationsResponse } from "../types/api";

const SEVERITY_UI: Record<AiSuggestion["severity"], { icon: typeof Info; cls: string; badge: string }> = {
  critical: { icon: OctagonAlert, cls: "border-bad/40 bg-bad/10", badge: "bg-bad/20 text-bad" },
  warning: { icon: AlertTriangle, cls: "border-warn/40 bg-warn/10", badge: "bg-warn/20 text-warn" },
  opportunity: { icon: Lightbulb, cls: "border-good/40 bg-good/10", badge: "bg-good/20 text-good" },
  info: { icon: Info, cls: "border-sky-400/30 bg-navy-900/60", badge: "bg-brand-sky/20 text-brand-sky" },
};

export default function AiIntelligencePage() {
  const [days, setDays] = useState(30);
  const [recs, setRecs] = useState<RecommendationsResponse | null>(null);
  const [preds, setPreds] = useState<PredictionsResponse | null>(null);
  const [suggestions, setSuggestions] = useState<AiSuggestion[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [rc, pr, sg] = await Promise.all([getRecommendations(days), getPredictions(), getAiSuggestions()]);
      setRecs(rc);
      setPreds(pr);
      setSuggestions(sg.suggestions);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load AI intelligence.");
    } finally {
      setLoading(false);
    }
  }, [days]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">AI Intelligence</h1>
          <p className="mt-1 text-slate-200">
            Proactive suggestions, live financial chat copilot, ranked interventions, and delayed-payment predictions.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select aria-label="Horizon" value={days} onChange={(e) => setDays(Number(e.target.value))} className={`${FIELD} w-32`}>
            <option value={14}>14 days</option>
            <option value={30}>30 days</option>
            <option value={60}>60 days</option>
            <option value={90}>90 days</option>
          </select>
          <button type="button" onClick={load} className={BTN_GHOST}>
            <RefreshCw className="h-4 w-4" /> Refresh
          </button>
        </div>
      </header>

      {error && <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 p-3 text-sm text-red-200">{error}</p>}

      {/* Interactive Chat + Proactive Suggestions */}
      <div className="grid gap-4 xl:grid-cols-[1.2fr_1fr]">
        <Panel title="Chat with RUNWAY X Copilot" icon={MessageSquareText}>
          <AiChatPanel />
        </Panel>

        <Panel title="Proactive AI Suggestions" icon={Lightbulb}>
          {loading && suggestions.length === 0 ? (
            <p role="status" className="flex items-center gap-2 text-sm text-slate-300">
              <Loader2 className="h-4 w-4 animate-spin" /> Generating suggestions…
            </p>
          ) : (
            <ul className="max-h-[440px] space-y-3 overflow-y-auto pr-1 text-xs">
              {suggestions.map((s) => {
                const ui = SEVERITY_UI[s.severity] ?? SEVERITY_UI.info;
                const Icon = ui.icon;
                return (
                  <li key={s.id} className={`rounded-xl border p-3.5 ${ui.cls}`}>
                    <div className="flex items-start gap-2.5">
                      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-slate-100" />
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${ui.badge}`}>
                            {s.category}
                          </span>
                          <p className="font-semibold text-slate-100">{s.title}</p>
                        </div>
                        <p className="mt-1 text-slate-300">{s.detail}</p>
                        <Link to={s.actionTo} className="mt-2 inline-block font-medium text-brand-sky hover:text-brand-cyan">
                          {s.actionLabel} →
                        </Link>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Panel>
      </div>

      {loading && !recs ? (
        <p role="status" className="flex items-center gap-2 text-sm text-slate-300">
          <Loader2 className="h-4 w-4 animate-spin" /> Running analysis…
        </p>
      ) : (
        <div className="grid gap-4 xl:grid-cols-2">
          <Panel title="Intervention Recommendations" icon={Sparkles}>
            {recs?.recommendations.length ? (
              <ul className="space-y-3 text-sm">
                {recs.recommendations.map((r) => (
                  <li key={r.id} className="rounded-xl border border-sky-400/20 bg-navy-900/50 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <p className="font-semibold text-slate-100">{r.title}</p>
                      {r.eliminatesShortage && (
                        <span className="shrink-0 rounded bg-good/20 px-2 py-0.5 text-xs font-semibold text-good">
                          Eliminates Shortage
                        </span>
                      )}
                    </div>
                    <p className="mt-1.5 text-xs text-slate-300">
                      Min balance change: <strong>{r.minBalanceChange >= 0 ? "+" : ""}{formatINRCompact(r.minBalanceChange)}</strong> • Shortage days: {r.before.shortage_days} → {r.after.shortage_days}
                    </p>
                    <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs text-slate-400">
                      {r.tradeoffs.map((t) => <li key={t}>{t}</li>)}
                    </ul>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="space-y-2 text-sm text-slate-300">
                <p>{recs?.message ?? "No shortage detected in this horizon."}</p>
                <Link to="/cash-flow" className="inline-block text-xs font-medium text-brand-sky hover:text-brand-cyan">
                  Open What-If Simulator →
                </Link>
              </div>
            )}
          </Panel>

          <Panel title="Delayed-Payment Model" icon={BrainCircuit}>
            {preds?.modelAvailable ? (
              <div className="space-y-3">
                <p className="text-xs text-slate-300">
                  Model: <strong className="text-slate-100">{preds.modelType}</strong> • Paid invoices analyzed: {preds.sampleSize} • Global median delay: {preds.globalMedianDelayDays}d • Late rate: {Math.round((preds.globalLateRate ?? 0) * 100)}%
                </p>
                <ul className="space-y-2 text-xs">
                  {preds.predictions.map((p) => (
                    <li key={p.transactionId} className="flex items-center justify-between rounded-lg border border-sky-400/15 bg-navy-900/40 px-3 py-2.5">
                      <div>
                        <p className="font-semibold text-slate-100">{p.transactionId} • {p.party}</p>
                        <p className="text-slate-400">Due {p.dueDate} → Est. {p.expectedPaymentDate} ({p.predictedDelayDays}d delay) • {p.basis}</p>
                      </div>
                      <div className="text-right">
                        <p className={p.lateProbability >= 0.5 ? "font-semibold text-warn" : "text-good"}>
                          {Math.round(p.lateProbability * 100)}% late
                        </p>
                        <p className="text-[10px] uppercase text-slate-400">{p.confidence}</p>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="text-sm text-slate-300">{preds?.message ?? "Insufficient history to train delayed-payment predictions."}</p>
            )}
          </Panel>
        </div>
      )}
    </div>
  );
}
