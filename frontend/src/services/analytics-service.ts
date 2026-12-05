import { apiRequest } from "@/lib/api-client";
import type {
  AccountsAnalyticsResponse,
  AnalyticsDatePreset,
  CashFlowAnalyticsResponse,
  CategoriesAnalyticsResponse,
  ExpenseAnalyticsResponse,
  FinancialReportResponse,
  IncomeAnalyticsResponse,
  InsightsAnalyticsResponse,
  OverviewAnalyticsResponse,
  PeriodComparisonResponse,
  ReportType,
  SavingsAnalyticsResponse,
  TrendGranularity,
  TrendsAnalyticsResponse,
} from "@/types/analytics";

function buildQuery(params: {
  preset?: AnalyticsDatePreset;
  start_date?: string;
  end_date?: string;
  currency?: string;
  granularity?: TrendGranularity;
  report_type?: ReportType;
  category_id?: string;
  account_id?: string;
  page?: number;
  page_size?: number;
}): string {
  const s = new URLSearchParams();
  if (params.preset) s.set("preset", params.preset);
  if (params.start_date) s.set("start_date", params.start_date);
  if (params.end_date) s.set("end_date", params.end_date);
  if (params.currency) s.set("currency", params.currency);
  if (params.granularity) s.set("granularity", params.granularity);
  if (params.report_type) s.set("report_type", params.report_type);
  if (params.category_id) s.set("category_id", params.category_id);
  if (params.account_id) s.set("account_id", params.account_id);
  if (params.page) s.set("page", String(params.page));
  if (params.page_size) s.set("page_size", String(params.page_size));
  const qs = s.toString();
  return qs ? `?${qs}` : "";
}

export const analyticsService = {
  getOverview: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<OverviewAnalyticsResponse>(
      `/api/v1/analytics/overview${buildQuery(params)}`,
    ),

  getIncome: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<IncomeAnalyticsResponse>(
      `/api/v1/analytics/income${buildQuery(params)}`,
    ),

  getExpenses: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<ExpenseAnalyticsResponse>(
      `/api/v1/analytics/expenses${buildQuery(params)}`,
    ),

  getCashFlow: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<CashFlowAnalyticsResponse>(
      `/api/v1/analytics/cash-flow${buildQuery(params)}`,
    ),

  getSavings: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<SavingsAnalyticsResponse>(
      `/api/v1/analytics/savings${buildQuery(params)}`,
    ),

  getCategories: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<CategoriesAnalyticsResponse>(
      `/api/v1/analytics/categories${buildQuery(params)}`,
    ),

  getAccounts: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<AccountsAnalyticsResponse>(
      `/api/v1/analytics/accounts${buildQuery(params)}`,
    ),

  getTrends: (params: {
    preset?: AnalyticsDatePreset;
    granularity?: TrendGranularity;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<TrendsAnalyticsResponse>(
      `/api/v1/analytics/trends${buildQuery(params)}`,
    ),

  getComparison: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<PeriodComparisonResponse>(
      `/api/v1/analytics/comparison${buildQuery(params)}`,
    ),

  getInsights: (params: {
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    currency?: string;
  } = {}) =>
    apiRequest<InsightsAnalyticsResponse>(
      `/api/v1/analytics/insights${buildQuery(params)}`,
    ),

  getReport: (params: {
    report_type?: ReportType;
    preset?: AnalyticsDatePreset;
    start_date?: string;
    end_date?: string;
    category_id?: string;
    account_id?: string;
    currency?: string;
    page?: number;
    page_size?: number;
  } = {}) =>
    apiRequest<FinancialReportResponse>(`/api/v1/reports${buildQuery(params)}`),
};
