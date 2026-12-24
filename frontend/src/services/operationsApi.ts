import { apiRequest } from "./httpClient";

export type OrderType = "Sales Order" | "Purchase Order";
export type OrderStatus = "Draft" | "Confirmed" | "In Production" | "Delivered" | "Cancelled";

export interface Order {
  orderId: string;
  counterparty: string;
  orderType: OrderType;
  item: string;
  quantity: number;
  unitPrice: number;
  totalAmount: number;
  orderDate: string;
  expectedDelivery: string;
  status: OrderStatus;
  notes: string;
}

export interface OrderInput {
  orderId: string;
  counterparty: string;
  orderType: OrderType;
  item: string;
  quantity: number;
  unitPrice: number;
  orderDate: string;
  expectedDelivery: string;
  status: OrderStatus;
  notes: string;
}

export type MfgStatus = "Planned" | "In Progress" | "Quality Check" | "Completed" | "Delayed";

export interface ManufacturingRun {
  runId: string;
  productName: string;
  orderRef: string | null;
  machineLine: string;
  batchSize: number;
  completedQty: number;
  unitCost: number;
  totalCost: number;
  progressPct: number;
  startDate: string;
  targetDate: string;
  status: MfgStatus;
}

export interface ManufacturingRunInput {
  runId: string;
  productName: string;
  orderRef: string | null;
  machineLine: string;
  batchSize: number;
  completedQty: number;
  unitCost: number;
  startDate: string;
  targetDate: string;
  status: MfgStatus;
}

export interface AiSuggestion {
  id: number;
  severity: "critical" | "warning" | "opportunity" | "info";
  category: string;
  title: string;
  detail: string;
  actionLabel: string;
  actionTo: string;
}

export interface AiChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  createdAt: number;
  sources?: string[];
  mode?: string;
}

// ── Orders ───────────────────────────────────────────────────────────────────
export const getOrders = (params: { type?: string; status?: string; search?: string } = {}) => {
  const qs = new URLSearchParams();
  if (params.type && params.type !== "All") qs.set("type", params.type);
  if (params.status && params.status !== "All") qs.set("status", params.status);
  if (params.search) qs.set("search", params.search);
  const q = qs.toString();
  return apiRequest<Order[]>(`/orders${q ? `?${q}` : ""}`);
};
export const createOrder = (body: OrderInput) =>
  apiRequest<Order>("/orders", { method: "POST", body: JSON.stringify(body) });
export const updateOrder = (originalId: string, body: OrderInput) =>
  apiRequest<Order>(`/orders/${encodeURIComponent(originalId)}`, { method: "PUT", body: JSON.stringify(body) });
export const deleteOrder = (orderId: string) =>
  apiRequest<void>(`/orders/${encodeURIComponent(orderId)}`, { method: "DELETE" });

// ── Manufacturing ────────────────────────────────────────────────────────────
export const getManufacturingRuns = (params: { status?: string; search?: string } = {}) => {
  const qs = new URLSearchParams();
  if (params.status && params.status !== "All") qs.set("status", params.status);
  if (params.search) qs.set("search", params.search);
  const q = qs.toString();
  return apiRequest<ManufacturingRun[]>(`/manufacturing/runs${q ? `?${q}` : ""}`);
};
export const createManufacturingRun = (body: ManufacturingRunInput) =>
  apiRequest<ManufacturingRun>("/manufacturing/runs", { method: "POST", body: JSON.stringify(body) });
export const updateManufacturingRun = (originalId: string, body: ManufacturingRunInput) =>
  apiRequest<ManufacturingRun>(`/manufacturing/runs/${encodeURIComponent(originalId)}`, { method: "PUT", body: JSON.stringify(body) });
export const deleteManufacturingRun = (runId: string) =>
  apiRequest<void>(`/manufacturing/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });

// ── AI Suggestions & Chat ────────────────────────────────────────────────────
export const getAiSuggestions = () =>
  apiRequest<{ asOf: string; mode: string; suggestions: AiSuggestion[] }>("/ai/suggestions");
export const getAiChatHistory = () =>
  apiRequest<{ messages: AiChatMessage[] }>("/ai/chat/history");
export const sendAiChatMessage = (message: string) =>
  apiRequest<AiChatMessage>("/ai/chat", { method: "POST", body: JSON.stringify({ message }) });
export const clearAiChatHistory = () =>
  apiRequest<void>("/ai/chat/history", { method: "DELETE" });
