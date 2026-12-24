import * as mock from "./mockData.js";
import { apiRequest } from "./httpClient";

/**
 * Dashboard API client. Backed by real FastAPI `/api/dashboard` endpoints when USE_MOCK is false.
 */
export const USE_MOCK = false;
const delay = (data, ms = 100) => new Promise((r) => setTimeout(() => r(data), ms));

async function get(path, mockValue) {
  if (USE_MOCK) return delay(mockValue);
  return apiRequest(path);
}

export const getDashboard = () =>
  get("/dashboard", {
    userFirstName: mock.currentUser.firstName,
    kpis: mock.kpis,
    cashFlow: mock.cashFlow,
    healthScore: mock.healthScore,
    alerts: mock.alerts,
    recentTransactions: mock.transactions,
    quickActions: mock.quickActions,
    openingBalanceSet: true,
  });

export const getUser = () => get("/auth/me", mock.currentUser);
export const getKpis = () => get("/dashboard/kpis", mock.kpis);
export const getCashFlow = () => get("/dashboard/cash-flow", mock.cashFlow);
export const getHealthScore = () => get("/dashboard/health-score", mock.healthScore);
export const getAlerts = () => get("/dashboard/alerts", mock.alerts);
export const getRecentTransactions = async () => {
  if (USE_MOCK) return delay(mock.transactions);
  const d = await apiRequest("/dashboard");
  return d.recentTransactions;
};
export const getQuickActions = () => get("/dashboard/quick-actions", mock.quickActions);
