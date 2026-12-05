import { ApiClientError, apiRequest } from "@/lib/api-client";
import { publicEnv } from "@/lib/env";
import type { ApiEnvelope } from "@/types/auth";
import type {
  ExpenseAnalyticsData,
  ExpenseAttachment,
  ExpenseCategory,
  ExpenseListResponse,
  ExpensePaymentMethod,
  ExpenseRecord,
  ExpenseSummaryData,
  RecurringExpenseRecord,
  RecurringExpenseStatus,
} from "@/types/expense";
import type { IncomeAccountOption, RecurringFrequency } from "@/types/income";

export interface ExpenseListQuery {
  q?: string;
  category_id?: string;
  account_id?: string;
  payment_method?: string;
  tag?: string;
  start_date?: string;
  end_date?: string;
  min_amount_minor?: number;
  max_amount_minor?: number;
  sort_by?: "occurred_at" | "amount_minor" | "title" | "merchant";
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

function toQueryString(params: ExpenseListQuery): string {
  const sp = new URLSearchParams();
  if (params.q) sp.set("q", params.q);
  if (params.category_id) sp.set("category_id", params.category_id);
  if (params.account_id) sp.set("account_id", params.account_id);
  if (params.payment_method) sp.set("payment_method", params.payment_method);
  if (params.tag) sp.set("tag", params.tag);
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

function readCsrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    if (trimmed.startsWith("csrf_token=")) {
      return decodeURIComponent(trimmed.slice("csrf_token=".length));
    }
  }
  return null;
}

export const expenseService = {
  listAccounts() {
    return apiRequest<{ accounts: IncomeAccountOption[] }>("/api/v1/expenses/accounts");
  },

  listCategories() {
    return apiRequest<{ categories: ExpenseCategory[] }>("/api/v1/expenses/categories");
  },

  createCategory(payload: { name: string; description?: string; color?: string }) {
    return apiRequest<{ category: ExpenseCategory }>("/api/v1/expenses/categories", {
      method: "POST",
      body: payload,
    });
  },

  getSummary() {
    return apiRequest<ExpenseSummaryData>("/api/v1/expenses/summary");
  },

  getAnalytics() {
    return apiRequest<ExpenseAnalyticsData>("/api/v1/expenses/analytics");
  },

  list(query: ExpenseListQuery) {
    const qs = toQueryString(query);
    return apiRequest<ExpenseListResponse>(`/api/v1/expenses${qs ? `?${qs}` : ""}`);
  },

  getById(id: string) {
    return apiRequest<{ expense: ExpenseRecord }>(`/api/v1/expenses/${id}`);
  },

  create(payload: {
    title: string;
    amount_minor: number;
    category_id: string;
    account_id: string;
    payment_method: ExpensePaymentMethod;
    occurred_at: string;
    merchant?: string | null;
    description?: string | null;
    notes?: string | null;
    reference_number?: string | null;
    tags?: string[];
  }) {
    return apiRequest<{ expense: ExpenseRecord }>("/api/v1/expenses", {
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
      payment_method: ExpensePaymentMethod;
      occurred_at: string;
      merchant: string | null;
      description: string | null;
      notes: string | null;
      reference_number: string | null;
      tags: string[];
    }>,
  ) {
    return apiRequest<{ expense: ExpenseRecord }>(`/api/v1/expenses/${id}`, {
      method: "PATCH",
      body: payload,
    });
  },

  remove(id: string) {
    return apiRequest<{ message: string }>(`/api/v1/expenses/${id}`, {
      method: "DELETE",
    });
  },

  async uploadAttachment(expenseId: string, file: File): Promise<ExpenseAttachment> {
    const formData = new FormData();
    formData.append("file", file);
    const csrf = readCsrfCookie();

    const res = await fetch(
      `${publicEnv.apiBaseUrl}/api/v1/expenses/${expenseId}/attachments`,
      {
        method: "POST",
        credentials: "include",
        headers: csrf ? { "X-CSRF-Token": csrf } : {},
        body: formData,
      },
    );
    const payload = (await res.json()) as ApiEnvelope<{ attachment: ExpenseAttachment }>;
    if (!res.ok || !payload.success || !payload.data) {
      throw new ApiClientError(
        payload.error?.message ?? "Receipt upload failed",
        payload.error?.code ?? "UPLOAD_FAILED",
        res.status,
      );
    }
    return payload.data.attachment;
  },

  getAttachmentDownloadUrl(expenseId: string, attachmentId: string): string {
    return `${publicEnv.apiBaseUrl}/api/v1/expenses/${expenseId}/attachments/${attachmentId}/download`;
  },

  deleteAttachment(expenseId: string, attachmentId: string) {
    return apiRequest<{ message: string }>(
      `/api/v1/expenses/${expenseId}/attachments/${attachmentId}`,
      { method: "DELETE" },
    );
  },

  listRecurring() {
    return apiRequest<{ items: RecurringExpenseRecord[] }>("/api/v1/expenses/recurring");
  },

  createRecurring(payload: {
    title: string;
    amount_minor: number;
    category_id: string;
    account_id: string;
    payment_method: ExpensePaymentMethod;
    merchant?: string | null;
    frequency: RecurringFrequency;
    custom_interval_days: number;
    start_date: string;
    end_date?: string | null;
    reminder_days_before: number;
    auto_pay: boolean;
  }) {
    return apiRequest<{ recurring: RecurringExpenseRecord }>(
      "/api/v1/expenses/recurring",
      { method: "POST", body: payload },
    );
  },

  updateRecurring(
    id: string,
    payload: Partial<{ status: RecurringExpenseStatus; auto_pay: boolean }>,
  ) {
    return apiRequest<{ recurring: RecurringExpenseRecord }>(
      `/api/v1/expenses/recurring/${id}`,
      { method: "PATCH", body: payload },
    );
  },

  deleteRecurring(id: string) {
    return apiRequest<{ message: string }>(`/api/v1/expenses/recurring/${id}`, {
      method: "DELETE",
    });
  },

  payOccurrence(recurringId: string, occurrenceId: string) {
    return apiRequest<{ expense: ExpenseRecord }>(
      `/api/v1/expenses/recurring/${recurringId}/occurrences/${occurrenceId}/pay`,
      { method: "POST" },
    );
  },

  skipOccurrence(recurringId: string, occurrenceId: string) {
    return apiRequest<{ message: string }>(
      `/api/v1/expenses/recurring/${recurringId}/occurrences/${occurrenceId}/skip`,
      { method: "POST" },
    );
  },
};
