export type TransactionKind = "income" | "expense" | "transfer";

export type DatePeriodPreset =
  | "today"
  | "this_week"
  | "this_month"
  | "last_month"
  | "last_3_months"
  | "this_year"
  | "custom";

export interface PeriodComparison {
  current_minor: number;
  previous_minor: number;
  delta_minor: number;
  delta_percent: number | null;
  trend: "up" | "down" | "neutral";
}

export interface DashboardSummaryData {
  period: DatePeriodPreset;
  start_date: string;
  end_date: string;
  timezone: string;
  currency: string;
  currency_symbol: string;
  minor_unit_exponent: number;
  total_balance: PeriodComparison;
  total_income: PeriodComparison;
  total_expenses: PeriodComparison;
  net_savings: PeriodComparison;
  savings_rate_percent: number;
  health_status: "healthy" | "balanced" | "deficit" | "no_activity";
}

export interface CashFlowPoint {
  bucket: string;
  label: string;
  income_minor: number;
  expense_minor: number;
  net_cash_flow_minor: number;
}

export interface CashFlowResponseData {
  currency: string;
  minor_unit_exponent: number;
  granularity: "day" | "week" | "month";
  points: CashFlowPoint[];
}

export interface IncomeExpenseResponseData {
  currency: string;
  minor_unit_exponent: number;
  points: CashFlowPoint[];
}

export interface SpendingTrendPoint {
  bucket: string;
  label: string;
  expense_minor: number;
}

export interface SpendingTrendResponseData {
  currency: string;
  minor_unit_exponent: number;
  granularity: "day" | "week" | "month";
  points: SpendingTrendPoint[];
}

export interface CategoryBreakdownItem {
  category_id: string | null;
  category_name: string;
  color: string;
  amount_minor: number;
  percentage: number;
}

export interface CategoryBreakdownResponseData {
  currency: string;
  minor_unit_exponent: number;
  total_expense_minor: number;
  categories: CategoryBreakdownItem[];
}

export interface RecentTransactionItem {
  id: string;
  title: string;
  category_name: string;
  account_name: string;
  occurred_at: string;
  type: TransactionKind;
  status: "posted" | "pending" | "reversed";
  is_refund: boolean;
  amount_minor: number;
  currency: string;
  minor_unit_exponent: number;
}

export interface RecentTransactionsResponseData {
  items: RecentTransactionItem[];
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface BudgetOverviewItem {
  budget_id: string;
  category_id: string | null;
  category_name: string;
  month: string;
  limit_minor: number;
  spent_minor: number;
  remaining_minor: number;
  utilization_percent: number;
  status: "on_track" | "warning" | "exceeded";
}

export interface BudgetOverviewResponseData {
  month: string;
  currency: string;
  minor_unit_exponent: number;
  total_limit_minor: number;
  total_spent_minor: number;
  total_remaining_minor: number;
  items: BudgetOverviewItem[];
}

/* Phase 3 reusable UI preview types */
export interface DemoTransaction {
  id: string;
  title: string;
  accountName: string;
  category: string;
  categoryTone: "income" | "expense" | "warning" | "info" | "neutral" | "accent";
  date: string;
  amount: number;
  type: TransactionKind;
}

export interface DemoBudget {
  id: string;
  category: string;
  spent: number;
  limit: number;
}

export interface DemoCashFlowPoint {
  month: string;
  income: number;
  expenses: number;
  savings: number;
}

export interface DemoCategorySlice {
  name: string;
  value: number;
  color: string;
}
