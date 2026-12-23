import { MOCK_TRANSACTIONS } from "./transactionsMock.js";
import { apiRequest } from "./httpClient";

/**
 * Transactions API client (CRUD + server-side pagination + CSV import).
 * Uses shared `httpClient` so session cookies and X-CSRF-Token are attached automatically.
 */
export const USE_MOCK = false;

let mockStore = [...MOCK_TRANSACTIONS];
const wait = (value, ms = 250) => new Promise((resolve) => setTimeout(() => resolve(value), ms));

export async function getTransactions(filters = {}) {
  if (USE_MOCK) return wait([...mockStore]);
  const params = new URLSearchParams();
  if (filters.search) params.set("search", filters.search);
  if (filters.type && filters.type !== "All") params.set("type", filters.type);
  if (filters.status && filters.status !== "All") params.set("status", filters.status);
  if (filters.from) params.set("from", filters.from);
  if (filters.to) params.set("to", filters.to);
  const qs = params.toString();
  return apiRequest(`/transactions${qs ? `?${qs}` : ""}`);
}

export async function getTransactionsPaged(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "" && v !== "All") qs.set(k, String(v));
  });
  return apiRequest(`/transactions/paged?${qs.toString()}`);
}

export async function createTransaction(payload) {
  if (USE_MOCK) {
    mockStore = [payload, ...mockStore];
    return wait(payload);
  }
  return apiRequest("/transactions", { method: "POST", body: JSON.stringify(payload) });
}

export async function updateTransaction(originalId, payload) {
  if (USE_MOCK) {
    mockStore = mockStore.map((t) => (t.transactionId === originalId ? { ...t, ...payload } : t));
    return wait(payload);
  }
  return apiRequest(`/transactions/${encodeURIComponent(originalId)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function deleteTransaction(transactionId) {
  if (USE_MOCK) {
    mockStore = mockStore.filter((t) => t.transactionId !== transactionId);
    return wait(undefined);
  }
  return apiRequest(`/transactions/${encodeURIComponent(transactionId)}`, { method: "DELETE" });
}

export async function importTransactions(transactions) {
  if (USE_MOCK) {
    const known = new Set(mockStore.map((t) => t.transactionId));
    const fresh = transactions.filter((t) => !known.has(t.transactionId));
    mockStore = [...fresh, ...mockStore];
    return wait({ imported: fresh.length, skipped: transactions.length - fresh.length }, 500);
  }
  return apiRequest("/transactions/import", { method: "POST", body: JSON.stringify({ transactions }) });
}
