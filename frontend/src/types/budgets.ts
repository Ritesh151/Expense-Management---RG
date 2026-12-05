export type BudgetType =
  | "monthly"
  | "weekly"
  | "yearly"
  | "custom"
  | "category"
  | "overall";

export type BudgetFrequency = "weekly" | "monthly" | "yearly" | "custom" | "one_time";
export type BudgetStatus = "active" | "archived" | "completed" | "upcoming";
export type RolloverPolicy = "none" | "carry_unused" | "carry_all";
export type AlertType =
  | "approaching_limit"
  | "nearly_exhausted"
  | "exceeded"
  | "period_completed";

export interface BudgetCategoryRef {
  id: string;
  name: string;
  color: string;
  icon: string;
  is_active: boolean;
}

export interface BudgetAccountRef {
  id: string;
  name: string;
  currency: string;
}

export interface BudgetItem {
  id: string;
  name: string;
  budget_type: BudgetType;
  frequency: BudgetFrequency;
  status: "active" | "archived";
  effective_status: BudgetStatus;
  currency: string;
  minor_unit_exponent: number;
  amount_minor: number;
  rollover_amount_minor: number;
  effective_limit_minor: number;
  spent_minor: number;
  remaining_minor: number;
  utilization_pct: number;
  is_overspent: boolean;
  start_date: string;
  end_date: string;
  timezone: string;
  category_ids: string[];
  categories: BudgetCategoryRef[];
  account_ids: string[];
  accounts: BudgetAccountRef[];
  alert_thresholds: number[];
  notifications_enabled: boolean;
  rollover_policy: RolloverPolicy;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface BudgetDashboardTotals {
  currency: string;
  minor_unit_exponent: number;
  total_budget_minor: number;
  total_spent_minor: number;
  total_remaining_minor: number;
  overall_utilization_pct: number;
  active_count: number;
  completed_count: number;
  overspent_count: number;
  upcoming_count: number;
}

export interface BudgetListResponse {
  items: BudgetItem[];
  summary: BudgetDashboardTotals;
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface BudgetCreatePayload {
  name: string;
  budget_type: BudgetType;
  amount_minor: number;
  currency: string;
  start_date: string;
  end_date: string;
  frequency: BudgetFrequency;
  category_ids: string[];
  account_ids: string[];
  alert_thresholds: number[];
  notifications_enabled: boolean;
  rollover_policy: RolloverPolicy;
  notes?: string | null;
  status?: "active" | "archived";
  timezone?: string | null;
}

export interface BudgetUpdatePayload {
  name?: string;
  budget_type?: BudgetType;
  amount_minor?: number;
  start_date?: string;
  end_date?: string;
  frequency?: BudgetFrequency;
  category_ids?: string[];
  account_ids?: string[];
  alert_thresholds?: number[];
  notifications_enabled?: boolean;
  rollover_policy?: RolloverPolicy;
  notes?: string | null;
  status?: "active" | "archived";
  timezone?: string | null;
}

export interface BudgetTransactionItem {
  id: string;
  title: string;
  amount_minor: number;
  is_refund: boolean;
  currency: string;
  minor_unit_exponent: number;
  category_id: string | null;
  category_name: string;
  account_id: string | null;
  account_name: string;
  occurred_at: string;
}

export interface BudgetCategoryUsage {
  category_id: string | null;
  category_name: string;
  color: string;
  budgeted_minor: number;
  spent_minor: number;
  remaining_minor: number;
  utilization_pct: number;
  is_overspent: boolean;
}

export interface BudgetAlertItem {
  id: string;
  budget_id: string;
  budget_name: string;
  period_key: string;
  threshold_pct: number;
  alert_type: AlertType;
  utilization_pct: number;
  spent_minor: number;
  limit_minor: number;
  currency: string;
  minor_unit_exponent: number;
  delivery_status: "delivered" | "skipped_disabled";
  is_read: boolean;
  message: string;
  created_at: string;
}

export interface BudgetSummaryResponse {
  budget: BudgetItem;
  eligible_transactions: BudgetTransactionItem[];
  category_breakdown: BudgetCategoryUsage[];
  alerts: BudgetAlertItem[];
}

export interface MonthlyBudgetPoint {
  month: string;
  budgeted_minor: number;
  spent_minor: number;
  utilization_pct: number;
}

export interface BudgetRecommendation {
  kind: "overspending" | "spending_increase" | "under_budget" | "insufficient_data";
  title: string;
  detail: string;
  category_name?: string | null;
}

export interface BudgetAnalyticsResponse {
  currency: string;
  minor_unit_exponent: number;
  monthly_performance: MonthlyBudgetPoint[];
  category_spending: BudgetCategoryUsage[];
  overspending_count: number;
  total_budgeted_minor: number;
  total_spent_minor: number;
  overall_utilization_pct: number;
  recommendations: BudgetRecommendation[];
}

export interface BudgetSettingsItem {
  default_budget_currency: string;
  default_alert_thresholds: number[];
  budget_notifications_enabled: boolean;
  default_rollover_policy: RolloverPolicy;
  week_starts_on: "monday" | "sunday";
  timezone: string;
}

export const BUDGET_TYPE_LABELS: Record<BudgetType, string> = {
  monthly: "Monthly Budget",
  weekly: "Weekly Budget",
  yearly: "Yearly Budget",
  custom: "Custom Date Range",
  category: "Category-wise Budget",
  overall: "Overall Spending Budget",
};
