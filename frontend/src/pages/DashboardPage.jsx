import { useCallback, useEffect, useState } from "react";
import { Loader2, RefreshCw } from "lucide-react";
import WelcomeBanner from "../components/dashboard/WelcomeBanner.jsx";
import KpiCard from "../components/dashboard/KpiCard.jsx";
import CashFlowChart from "../components/dashboard/CashFlowChart.jsx";
import HealthScore from "../components/dashboard/HealthScore.jsx";
import FinancialAlerts from "../components/dashboard/FinancialAlerts.jsx";
import RecentTransactions from "../components/dashboard/RecentTransactions.jsx";
import QuickActions from "../components/dashboard/QuickActions.jsx";
import Panel from "../components/ui/Panel.jsx";
import { BTN_GHOST } from "../components/transactions/fieldStyles.js";
import { getDashboard } from "../services/api.js";

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await getDashboard());
    } catch (err) {
      setError(err.message || "Couldn't load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading && !data) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-slate-300">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading financial dashboard…
      </p>
    );
  }

  if (error) {
    return (
      <Panel title="Couldn't load dashboard">
        <p role="alert" className="text-sm text-red-200">{error}</p>
        <button type="button" onClick={load} className={`${BTN_GHOST} mt-3`}>
          <RefreshCw className="h-4 w-4" /> Try again
        </button>
      </Panel>
    );
  }

  const kpis = data?.kpis ?? [];
  const cashFlow = data?.cashFlow ?? [];
  const health = data?.healthScore;
  const alerts = data?.alerts ?? [];
  const txns = data?.recentTransactions ?? [];
  const actions = data?.quickActions ?? [];

  return (
    <div className="space-y-5">
      <WelcomeBanner name={data?.userFirstName} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((k) => <KpiCard key={k.id} {...k} />)}
      </div>

      <div className="grid gap-4 xl:grid-cols-[2fr_1fr_1fr]">
        <CashFlowChart data={cashFlow} />
        {health && <HealthScore {...health} />}
        <FinancialAlerts alerts={alerts} />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.4fr_1fr]">
        <RecentTransactions rows={txns} />
        <QuickActions actions={actions} />
      </div>
    </div>
  );
}
