import { apiRequest } from "@/lib/api-client";
import type {
  IncomeAccountOption,
  IncomeAnalyticsData,
  IncomeCategory,
  IncomeListResponse,
  IncomeRecord,
  IncomeSummaryData,
  PaymentMethod,
  RecurringFrequency,
  RecurringIncomeRecord,
} from "@/types/income";

export interface IncomeListQuery {
  q?: string;
  category_id?: string;
  account_id?: string;
  start_date?: string;
  end_date?: string;
  min_amount_minor?: number;
  max_amount_minor?: number;
  sort_by?: "occurred_at" | "amount_minor" | "title";
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

function toQueryString(params: IncomeListQuery): string {
  const sp = new URLSearchParams();
  if (params.q) sp.set("q", params.q);
  if (params.category_id) sp.set("category_id", params.category_id);
  if (params.account_id) sp.set("account_id", params.account_id);
  if (params.start_date) sp.set("start_date", params.start_date);
  if (params.end_date) sp.set("end_date", params.end_date);
  if (params.min_amount_minor !== undefined) {
    sp.set("min_amount_minor", String(params.min_amount_minor));
  }
  if (params.max_amount_minor !== undefined) {
    sp.set("max_amount_minor", String(params.max_amount_minor));
  }
  if (params.sort_by) sp.set("sort_by", params.sort_by);
  if (params.sort_order) sp.set("sort_order", params.sort_order);
  if (params.page !== undefined) sp.set("page", String(params.page));
  if (params.page_size !== undefined) sp.set("page_size", String(params.page_size));
  return sp.toString();
}

export const incomeService = {
  listAccounts() {
    return apiRequest<{ accounts: IncomeAccountOption[] }>("/api/v1/income/accounts");
  },

  listCategories() {
    return apiRequest<{ categories: IncomeCategory[] }>("/api/v1/income/categories");
  },

  createCategory(payload: {
    name: string;
    description?: string;
    icon?: string;
    color?: string;
  }) {
    return apiRequest<{ category: IncomeCategory }>("/api/v1/income/categories", {
      method: "POST",
      body: payload,
    });
  },

  getSummary() {
    return apiRequest<IncomeSummaryData>("/api/v1/income/summary");
  },

  getAnalytics() {
    return apiRequest<IncomeAnalyticsData>("/api/v1/income/analytics");
  },

  list(query: IncomeListQuery) {
    const qs = toQueryString(query);
    return apiRequest<IncomeListResponse>(`/api/v1/income${qs ? `?${qs}` : ""}`);
  },

  getById(id: string) {
    return apiRequest<{ income: IncomeRecord }>(`/api/v1/income/${id}`);
  },

  create(payload: {
    title: string;
    amount_minor: number;
    category_id: string;
    account_id: string;
    payment_method: PaymentMethod;
    occurred_at: string;
    description?: string | null;
    notes?: string | null;
    reference_number?: string | null;
    attachment_name?: string | null;
  }) {
    return apiRequest<{ income: IncomeRecord }>("/api/v1/income", {
      method: "POST",
      body: payload,
    });
  },

  update(
    id: string,
    payload: Partial<{
      title: string;
      amount_minor: number;
      category_id: string;
      account_id: string;
      payment_method: PaymentMethod;
      occurred_at: string;
      description: string | null;
      notes: string | null;
      reference_number: string | null;
      attachment_name: string | null;
    }>,
  ) {
    return apiRequest<{ income: IncomeRecord }>(`/api/v1/income/${id}`, {
      method: "PATCH",
      body: payload,
    });
  },

  remove(id: string) {
    return apiRequest<{ message: string }>(`/api/v1/income/${id}`, {
      method: "DELETE",
    });
  },

  listRecurring() {
    return apiRequest<{ items: RecurringIncomeRecord[] }>("/api/v1/income/recurring");
  },

  createRecurring(payload: {
    title: string;
    amount_minor: number;
    category_id: string;
    account_id: string;
    payment_method: PaymentMethod;
    frequency: RecurringFrequency;
    custom_interval_days: number;
    start_date: string;
    end_date?: string | null;
    description?: string | null;
  }) {
    return apiRequest<{ recurring: RecurringIncomeRecord }>(
      "/api/v1/income/recurring",
      { method: "POST", body: payload },
    );
  },

  updateRecurring(
    id: string,
    payload: Partial<{
      title: string;
      amount_minor: number;
      is_active: boolean;
      frequency: RecurringFrequency;
    }>,
  ) {
    return apiRequest<{ recurring: RecurringIncomeRecord }>(
      `/api/v1/income/recurring/${id}`,
      { method: "PATCH", body: payload },
    );
  },

  deleteRecurring(id: string) {
    return apiRequest<{ message: string }>(`/api/v1/income/recurring/${id}`, {
      method: "DELETE",
    });
  },
};

