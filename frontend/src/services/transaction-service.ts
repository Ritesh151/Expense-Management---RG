import { apiRequest } from "@/lib/api-client";
import type {
  BulkActionResponse,
  SavedFilterItem,
  TransactionDetailResponse,
  TransactionFilterState,
  TransactionListResponse,
  TransactionRecord,
} from "@/types/transactions";

function buildFilterSearchParams(
  filters: Partial<TransactionFilterState>,
  page = 1,
  pageSize = 20,
): string {
  const search = new URLSearchParams();
  if (filters.date_preset && filters.date_preset !== "all") {
    search.set("date_preset", filters.date_preset);
  }
  if (filters.start_date) search.set("start_date", filters.start_date);
  if (filters.end_date) search.set("end_date", filters.end_date);
  if (filters.kind && filters.kind !== "all") search.set("kind", filters.kind);
  if (filters.category_id) search.set("category_id", filters.category_id);
  if (filters.account_id) search.set("account_id", filters.account_id);
  if (filters.payment_method) search.set("payment_method", filters.payment_method);
  if (filters.status) search.set("status", filters.status);
  if (filters.currency) search.set("currency", filters.currency);
  if (filters.merchant) search.set("merchant", filters.merchant);
  if (filters.tag) search.set("tag", filters.tag);
  if (filters.min_amount_minor != null) {
    search.set("min_amount_minor", String(filters.min_amount_minor));
  }
  if (filters.max_amount_minor != null) {
    search.set("max_amount_minor", String(filters.max_amount_minor));
  }
  if (filters.exact_amount_minor != null) {
    search.set("exact_amount_minor", String(filters.exact_amount_minor));
  }
  if (filters.include_archived) search.set("include_archived", "true");
  if (filters.q) search.set("q", filters.q);
  if (filters.sort) search.set("sort", filters.sort);
  search.set("page", String(page));
  search.set("page_size", String(pageSize));
  return search.toString();
}

export async function fetchTransactions(
  filters: Partial<TransactionFilterState> = {},
  page = 1,
  pageSize = 20,
): Promise<TransactionListResponse> {
  const qs = buildFilterSearchParams(filters, page, pageSize);
  return apiRequest<TransactionListResponse>(`/api/v1/transactions?${qs}`);
}

export async function fetchTransactionDetail(
  transactionId: string,
): Promise<TransactionDetailResponse> {
  return apiRequest<TransactionDetailResponse>(`/api/v1/transactions/${transactionId}`);
}

export async function updateTransaction(
  transactionId: string,
  payload: Record<string, unknown>,
): Promise<TransactionRecord> {
  const data = await apiRequest<{ transaction: TransactionRecord }>(
    `/api/v1/transactions/${transactionId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
  return data.transaction;
}

export async function reverseTransaction(
  transactionId: string,
  reason?: string,
): Promise<TransactionRecord> {
  const data = await apiRequest<{ transaction: TransactionRecord }>(
    `/api/v1/transactions/${transactionId}/reverse`,
    {
      method: "POST",
      body: JSON.stringify({ reason: reason || null }),
    },
  );
  return data.transaction;
}

export async function fetchSavedFilters(): Promise<SavedFilterItem[]> {
  const data = await apiRequest<{ saved_filters: SavedFilterItem[] }>(
    "/api/v1/transactions/saved-filters",
  );
  return data.saved_filters;
}

export async function createSavedFilter(payload: {
  name: string;
  is_default: boolean;
  filters: TransactionFilterState;
}): Promise<SavedFilterItem> {
  const data = await apiRequest<{ saved_filter: SavedFilterItem }>(
    "/api/v1/transactions/saved-filters",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
  return data.saved_filter;
}

export async function updateSavedFilter(
  filterId: string,
  payload: Partial<{ name: string; is_default: boolean; filters: TransactionFilterState }>,
): Promise<SavedFilterItem> {
  const data = await apiRequest<{ saved_filter: SavedFilterItem }>(
    `/api/v1/transactions/saved-filters/${filterId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
  return data.saved_filter;
}

export async function deleteSavedFilter(filterId: string): Promise<void> {
  await apiRequest<{ message: string }>(`/api/v1/transactions/saved-filters/${filterId}`, {
    method: "DELETE",
  });
}

export async function runBulkTransactionAction(payload: {
  transaction_ids: string[];
  action: "reassign_category" | "add_tags" | "archive" | "unarchive" | "export";
  category_id?: string | null;
  tags?: string[];
}): Promise<BulkActionResponse> {
  return apiRequest<BulkActionResponse>("/api/v1/transactions/bulk-actions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function exportTransactionsCsv(
  filters: Partial<TransactionFilterState> = {},
): Promise<{ csv_content: string; filename: string }> {
  const qs = buildFilterSearchParams(filters, 1, 100);
  return apiRequest<{ csv_content: string; filename: string }>(
    `/api/v1/transactions/export?${qs}`,
    { method: "POST" },
  );
}
