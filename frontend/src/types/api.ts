export type TxType = "Incoming" | "Outgoing";
export type TxStatus = "Paid" | "Pending" | "Overdue";
export type UserRole = "SUPER_ADMIN" | "OWNER" | "MANAGER" | "ACCOUNTANT";

export interface AuthUser {
  id: number;
  email: string;
  role: UserRole;
  companyId?: number | null;
}

export interface SessionResponse {
  user: AuthUser;
  csrfToken: string;
}

export interface Transaction {
  transactionId: string;
  party: string;
  type: TxType;
  amount: number;
  invoiceDate: string;
  dueDate: string;
  paymentDate: string | null;
  status: TxStatus;
}

export interface TransactionInput {
  transactionId: string;
  party: string;
  type: TxType;
  amount: number;
  invoiceDate: string;
  dueDate: string;
  paymentDate: string | null;
  status: TxStatus | null;
}

export interface TransactionPage {
  items: Transaction[];
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
}

export interface ImportResult {
  imported: number;
  skipped: number;
}

export interface OpeningBalance {
  amount: number | null;
  isSet: boolean;
}

export interface DayPoint {
  date: string;
  inflow: number;
  outflow: number;
  balance: number;
}

export interface ForecastSummary {
  min_balance: number;
  min_balance_date: string;
  earliest_negative_date: string | null;
  shortage_days: number;
  shortage_amount: number;
}

export interface ForecastEventRow {
  transactionId: string;
  party: string;
  amount: number;
  date: string;
  dueDate: string;
  note: string;
}

export interface ForecastResponse {
  as_of: string;
  opening_balance: number;
  opening_balance_set: boolean;
  uses_predictions: boolean;
  days: number;
  assumptions: string[];
  daily: DayPoint[];
  summary: ForecastSummary;
  incoming: ForecastEventRow[];
  outgoing: ForecastEventRow[];
}

export interface ConcentrationRow {
  party: string;
  amount: number;
  count: number;
  transactionIds: string[];
  sharePct: number;
  concentrated: boolean;
}

export interface RisksResponse {
  as_of: string;
  days: number;
  summary: ForecastSummary;
  contributingPayments: ForecastEventRow[];
  lateCollections: ForecastEventRow[];
  supplierPressure: ForecastEventRow[];
  topImpactTransactions: ForecastEventRow[];
  customerConcentration: ConcentrationRow[];
}

export type InterventionKind = "collect_earlier" | "partial_payment" | "delay_supplier";

export interface Intervention {
  kind: InterventionKind;
  transactionId: string;
  days: number;
  percent?: number | null;
}

export interface SimulateResponse {
  before: ForecastSummary;
  after: ForecastSummary;
  eliminates_shortage: boolean;
  shortage_days_change: number;
  min_balance_change: number;
  before_daily: DayPoint[];
  after_daily: DayPoint[];
}

export interface RecommendationItem {
  id: number;
  title: string;
  interventions: Intervention[];
  before: ForecastSummary;
  after: ForecastSummary;
  eliminatesShortage: boolean;
  shortageDaysChange: number;
  minBalanceChange: number;
  tradeoffs: string[];
}

export interface RecommendationsResponse {
  as_of: string;
  baseline: ForecastSummary;
  recommendations: RecommendationItem[];
  message: string | null;
}

export interface PaymentPredictionItem {
  transactionId: string;
  party: string;
  amount: number;
  dueDate: string;
  predictedDelayDays: number;
  expectedPaymentDate: string;
  lateProbability: number;
  confidence: "high" | "medium" | "low" | "none";
  basis: string;
}

export interface PredictionsResponse {
  asOf: string;
  modelType: string;
  modelAvailable: boolean;
  sampleSize: number;
  minimumRequired: number;
  globalMedianDelayDays?: number;
  globalLateRate?: number;
  message: string | null;
  predictions: PaymentPredictionItem[];
}

export interface DashboardKpi {
  id: string;
  label: string;
  value: string;
  change: number;
  tone: "cyan" | "blue" | "violet" | "green" | "rose";
  icon: "database" | "handshake" | "card" | "calendar";
  trend: number[];
}

export interface DashboardResponse {
  asOf: string;
  openingBalanceSet: boolean;
  userFirstName: string;
  kpis: DashboardKpi[];
  cashFlow: { month: string; income: number; expenses: number; incomeInr: number; expensesInr: number }[];
  healthScore: { score: number; label: string; change: number };
  alerts: { id: number; level: "danger" | "warning" | "info"; title: string; detail: string }[];
  recentTransactions: {
    id: string;
    date: string;
    description: string;
    type: string;
    amount: number;
    status: TxStatus;
    icon: string;
  }[];
  quickActions: { id: string; label: string; icon: string; to: string }[];
}
