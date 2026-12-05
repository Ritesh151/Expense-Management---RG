export type AnalyticsDatePreset =
  | "this_week"
  | "this_month"
  | "last_month"
  | "last_3_months"
  | "last_6_months"
  | "this_year"
  | "last_year"
  | "custom";

export type TrendGranularity =
  | "daily"
  | "weekly"
  | "monthly"
  | "quarterly"
  | "yearly";

export type ReportType =
  | "income"
  | "expense"
  | "cash_flow"
  | "category"
  | "account"
  | "budget"
  | "monthly_summary"
  | "annual_summary";

export interface AnalyticsPeriodMeta {
  preset: AnalyticsDatePreset;
  start_date: string;
  end_date: string;
  timezone: string;
  currency: string;
  minor_unit_exponent: number;
  currencies_present: string[];
}

export interface AnalyticsSeriesPoint {
  bucket: string;
  income_minor: number;
  expense_minor: number;
  net_minor: number;
  savings_rate_pct: number | null;
  transaction_count: number;
}

export interface CategoryAnalyticsItem {
  category_id: string | null;
  category_name: string;
  color: string;
  is_archived: boolean;
  amount_minor: number;
  transaction_count: number;
  average_amount_minor: number;
  percent_of_total: number;
  previous_amount_minor: number;
  change_pct: number | null;
}

export interface AccountAnalyticsItem {
  account_id: string;
  account_name: string;
  account_type: string;
  is_liability: boolean;
  currency: string;
  minor_unit_exponent: number;
  current_balance_minor: number;
  outstanding_liability_minor: number;
  credits_minor: number;
  debits_minor: number;
  net_cash_flow_minor: number;
  transaction_count: number;
}

export interface OverviewAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  total_income_minor: number;
  total_expenses_minor: number;
  net_savings_minor: number;
  savings_rate_pct: number | null;
  total_assets_minor: number;
  total_liabilities_minor: number;
  net_worth_minor: number;
  avg_monthly_income_minor: number;
  avg_monthly_expenses_minor: number;
  previous_income_minor: number;
  previous_expenses_minor: number;
  income_change_pct: number | null;
  expense_change_pct: number | null;
}

export interface IncomeAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  total_income_minor: number;
  average_income_minor: number;
  highest_period: AnalyticsSeriesPoint | null;
  series: AnalyticsSeriesPoint[];
  by_category: CategoryAnalyticsItem[];
  by_account: AccountAnalyticsItem[];
}

export interface ExpenseAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  total_expenses_minor: number;
  average_daily_minor: number;
  average_monthly_minor: number;
  series: AnalyticsSeriesPoint[];
  by_category: CategoryAnalyticsItem[];
  by_account: AccountAnalyticsItem[];
  by_payment_method: {
    method: string;
    amount_minor: number;
    transaction_count: number;
    percent_of_total: number;
  }[];
  by_merchant: {
    merchant: string;
    amount_minor: number;
    transaction_count: number;
  }[];
  largest_expenses: {
    id: string;
    title: string;
    amount_minor: number;
    category_name: string;
    account_name: string;
    occurred_at: string;
  }[];
}

export interface CashFlowAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  cash_inflows_minor: number;
  cash_outflows_minor: number;
  net_cash_flow_minor: number;
  monthly_series: AnalyticsSeriesPoint[];
  weekly_series: AnalyticsSeriesPoint[];
}

export interface SavingsAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  total_income_minor: number;
  total_expenses_minor: number;
  net_savings_minor: number;
  savings_rate_pct: number | null;
  best_month: AnalyticsSeriesPoint | null;
  lowest_month: AnalyticsSeriesPoint | null;
  series: AnalyticsSeriesPoint[];
  note: string;
}

export interface CategoriesAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  expense_categories: CategoryAnalyticsItem[];
  income_categories: CategoryAnalyticsItem[];
}

export interface AccountsAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  total_assets_minor: number;
  total_liabilities_minor: number;
  net_worth_minor: number;
  accounts: AccountAnalyticsItem[];
  multi_currency_accounts: boolean;
}

export interface TrendsAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  granularity: TrendGranularity;
  series: AnalyticsSeriesPoint[];
  signals: {
    direction: "increasing" | "decreasing" | "stable" | "unusual_spike";
    title: string;
    detail: string;
  }[];
}

export interface PeriodComparisonResponse {
  currency: string;
  minor_unit_exponent: number;
  period_a_label: string;
  period_b_label: string;
  metrics: {
    label: string;
    period_a_minor: number;
    period_b_minor: number;
    absolute_diff_minor: number;
    percent_diff: number | null;
    direction: "up" | "down" | "flat";
  }[];
  category_changes: CategoryAnalyticsItem[];
}

export interface InsightsAnalyticsResponse {
  period: AnalyticsPeriodMeta;
  insights: {
    kind: string;
    title: string;
    detail: string;
  }[];
}

export interface FinancialReportResponse {
  report_type: ReportType;
  period: AnalyticsPeriodMeta;
  total_primary_minor: number;
  total_secondary_minor: number;
  rows: {
    id: string;
    label: string;
    sublabel: string;
    amount_minor: number;
    secondary_amount_minor: number | null;
    count: number | null;
    currency: string;
    minor_unit_exponent: number;
    occurred_at: string | null;
  }[];
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}
