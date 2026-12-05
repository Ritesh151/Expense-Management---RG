import { apiRequest } from "@/lib/api-client";
import type {
  BudgetOverviewResponseData,
  CashFlowResponseData,
  CategoryBreakdownResponseData,
  DashboardSummaryData,
  DatePeriodPreset,
  IncomeExpenseResponseData,
  RecentTransactionsResponseData,
  SpendingTrendResponseData,
} from "@/types/dashboard";

export interface DashboardQueryParams {
  period: DatePeriodPreset;
  start_date?: string;
  end_date?: string;
  timezone?: string;
  currency?: string;
  page?: number;
  page_size?: number;
  sort_order?: "asc" | "desc";
}

function buildQuery(params: DashboardQueryParams): string {
  const sp = new URLSearchParams();
  sp.set("period", params.period);
  if (params.period === "custom" && params.start_date && params.end_date) {
    sp.set("start_date", params.start_date);
    sp.set("end_date", params.end_date);
  }
  if (params.timezone) sp.set("timezone", params.timezone);
  if (params.currency) sp.set("currency", params.currency);
  if (params.page !== undefined) sp.set("page", String(params.page));
  if (params.page_size !== undefined) sp.set("page_size", String(params.page_size));
  if (params.sort_order) sp.set("sort_order", params.sort_order);
  return sp.toString();
}

export const dashboardService = {
  getSummary(params: DashboardQueryParams) {
    return apiRequest<DashboardSummaryData>(
      `/api/v1/dashboard/summary?${buildQuery(params)}`,
    );
  },

  getCashFlow(params: DashboardQueryParams) {
    return apiRequest<CashFlowResponseData>(
      `/api/v1/dashboard/cash-flow?${buildQuery(params)}`,
    );
  },

  getIncomeExpenses(params: DashboardQueryParams) {
    return apiRequest<IncomeExpenseResponseData>(
      `/api/v1/dashboard/income-expenses?${buildQuery(params)}`,
    );
  },

  getSpendingTrends(params: DashboardQueryParams) {
    return apiRequest<SpendingTrendResponseData>(
      `/api/v1/dashboard/spending-trends?${buildQuery(params)}`,
    );
  },

  getCategoryBreakdown(params: DashboardQueryParams) {
    return apiRequest<CategoryBreakdownResponseData>(
      `/api/v1/dashboard/category-breakdown?${buildQuery(params)}`,
    );
  },

  getRecentTransactions(params: DashboardQueryParams) {
    return apiRequest<RecentTransactionsResponseData>(
      `/api/v1/dashboard/recent-transactions?${buildQuery(params)}`,
    );
  },

  getBudgetOverview(params: DashboardQueryParams) {
    return apiRequest<BudgetOverviewResponseData>(
      `/api/v1/dashboard/budget-overview?${buildQuery(params)}`,
    );
  },
};
