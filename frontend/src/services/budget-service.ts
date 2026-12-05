import { apiRequest } from "@/lib/api-client";
import type {
  BudgetAlertItem,
  BudgetAnalyticsResponse,
  BudgetCategoryUsage,
  BudgetCreatePayload,
  BudgetItem,
  BudgetListResponse,
  BudgetSettingsItem,
  BudgetStatus,
  BudgetSummaryResponse,
  BudgetType,
  BudgetUpdatePayload,
} from "@/types/budgets";

export async function fetchBudgets(
  params: {
    status?: BudgetStatus | "";
    budget_type?: BudgetType | "";
    currency?: string;
    q?: string;
    page?: number;
    page_size?: number;
  } = {},
): Promise<BudgetListResponse> {
  const search = new URLSearchParams();
  if (params.status) search.set("status", params.status);
  if (params.budget_type) search.set("budget_type", params.budget_type);
  if (params.currency) search.set("currency", params.currency);
  if (params.q) search.set("q", params.q);
  if (params.page) search.set("page", String(params.page));
  if (params.page_size) search.set("page_size", String(params.page_size));
  const qs = search.toString();
  return apiRequest<BudgetListResponse>(`/api/v1/budgets${qs ? `?${qs}` : ""}`);
}

export async function fetchBudget(budgetId: string): Promise<BudgetItem> {
  const data = await apiRequest<{ budget: BudgetItem }>(`/api/v1/budgets/${budgetId}`);
  return data.budget;
}

export async function fetchBudgetSummary(
  budgetId: string,
): Promise<BudgetSummaryResponse> {
  return apiRequest<BudgetSummaryResponse>(`/api/v1/budgets/${budgetId}/summary`);
}

export async function createBudget(payload: BudgetCreatePayload): Promise<BudgetItem> {
  const data = await apiRequest<{ budget: BudgetItem }>("/api/v1/budgets", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return data.budget;
}

export async function updateBudget(
  budgetId: string,
  payload: BudgetUpdatePayload,
): Promise<BudgetItem> {
  const data = await apiRequest<{ budget: BudgetItem }>(`/api/v1/budgets/${budgetId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
  return data.budget;
}

export async function deleteOrArchiveBudget(budgetId: string): Promise<string> {
  const data = await apiRequest<{ message: string }>(`/api/v1/budgets/${budgetId}`, {
    method: "DELETE",
  });
  return data.message;
}

export async function duplicateBudget(
  budgetId: string,
  payload: { apply_rollover?: boolean; name?: string } = {},
): Promise<BudgetItem> {
  const data = await apiRequest<{ budget: BudgetItem }>(
    `/api/v1/budgets/${budgetId}/duplicate`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
  return data.budget;
}

export async function fetchBudgetAnalytics(
  currency?: string,
): Promise<BudgetAnalyticsResponse> {
  const qs = currency ? `?currency=${encodeURIComponent(currency)}` : "";
  return apiRequest<BudgetAnalyticsResponse>(`/api/v1/budgets/analytics${qs}`);
}

export async function fetchCategoryBudgets(
  currency?: string,
): Promise<BudgetCategoryUsage[]> {
  const qs = currency ? `?currency=${encodeURIComponent(currency)}` : "";
  const data = await apiRequest<{ categories: BudgetCategoryUsage[] }>(
    `/api/v1/budgets/categories${qs}`,
  );
  return data.categories;
}

export async function fetchBudgetAlerts(
  unreadOnly = false,
): Promise<BudgetAlertItem[]> {
  const qs = unreadOnly ? "?unread_only=true" : "";
  const data = await apiRequest<{ alerts: BudgetAlertItem[] }>(
    `/api/v1/budgets/alerts${qs}`,
  );
  return data.alerts;
}

export async function markBudgetAlertRead(alertId: string): Promise<void> {
  await apiRequest<{ message: string }>(`/api/v1/budgets/alerts/${alertId}/read`, {
    method: "POST",
  });
}

export async function fetchBudgetSettings(): Promise<BudgetSettingsItem> {
  const data = await apiRequest<{ settings: BudgetSettingsItem }>(
    "/api/v1/budgets/settings",
  );
  return data.settings;
}

export async function updateBudgetSettings(
  payload: Partial<BudgetSettingsItem>,
): Promise<BudgetSettingsItem> {
  const data = await apiRequest<{ settings: BudgetSettingsItem }>(
    "/api/v1/budgets/settings",
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
  return data.settings;
}
