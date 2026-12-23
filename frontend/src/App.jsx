import { Suspense, lazy } from "react";
import { Loader2 } from "lucide-react";
import { Routes, Route } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout.jsx";
import PlaceholderPage from "./pages/PlaceholderPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import AuthShell from "./components/auth/AuthShell.jsx";
import { AuthProvider } from "./components/auth/AuthContext.jsx";
import ProtectedRoute from "./components/auth/ProtectedRoute.jsx";
import PublicOnlyRoute from "./components/auth/PublicOnlyRoute.jsx";
import ErrorBoundary from "./components/ui/ErrorBoundary";
import { NAV_ITEMS } from "./components/layout/navItems.js";

// Route-level code splitting keeps the initial JS bundle small (Recharts loads lazily).
const DashboardPage = lazy(() => import("./pages/DashboardPage.jsx"));
const TransactionsPage = lazy(() => import("./pages/TransactionsPage.jsx"));
const CashFlowPage = lazy(() => import("./pages/CashFlowPage.jsx"));
const ReceivablesPage = lazy(() => import("./pages/ReceivablesPage"));
const PayablesPage = lazy(() => import("./pages/PayablesPage"));
const AiIntelligencePage = lazy(() => import("./pages/AiIntelligencePage"));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage"));
const ReportsPage = lazy(() => import("./pages/ReportsPage"));
const SettingsPage = lazy(() => import("./pages/SettingsPage"));

const LIVE_PATHS = new Set([
  "/",
  "/transactions",
  "/cash-flow",
  "/receivables",
  "/payables",
  "/ai-intelligence",
  "/analytics",
  "/reports",
  "/settings",
]);

const PageLoader = () => (
  <div role="status" className="flex items-center gap-2 py-12 text-sm text-slate-300">
    <Loader2 className="h-4 w-4 animate-spin" /> Loading view…
  </div>
);

const AuthPlaceholder = ({ title }) => (
  <AuthShell>
    <PlaceholderPage title={title} />
  </AuthShell>
);

export default function App() {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route element={<PublicOnlyRoute />}>
              <Route path="login" element={<LoginPage />} />
            </Route>
            <Route path="register" element={<RegisterPage />} />
            <Route path="forgot-password" element={<AuthPlaceholder title="Forgot Password" />} />

            <Route element={<ProtectedRoute />}>
              <Route element={<AppLayout />}>
                <Route index element={<DashboardPage />} />
                <Route path="transactions" element={<TransactionsPage />} />
                <Route path="cash-flow" element={<CashFlowPage />} />
                <Route path="receivables" element={<ReceivablesPage />} />
                <Route path="payables" element={<PayablesPage />} />
                <Route path="ai-intelligence" element={<AiIntelligencePage />} />
                <Route path="analytics" element={<AnalyticsPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="settings" element={<SettingsPage />} />
                {NAV_ITEMS.filter((n) => !LIVE_PATHS.has(n.path)).map((n) => (
                  <Route key={n.path} path={n.path.slice(1)} element={<PlaceholderPage title={n.label} />} />
                ))}
                <Route path="*" element={<PlaceholderPage title="Page not found" />} />
              </Route>
            </Route>
          </Routes>
        </Suspense>
      </AuthProvider>
    </ErrorBoundary>
  );
}
