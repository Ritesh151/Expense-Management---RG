import { apiRequest } from "@/lib/api-client";
import type {
  AccountTransactionsResponse,
  CategoryCreatePayload,
  CategoryUpdatePayload,
  ManagedCategoryItem,
} from "@/types/accounts";

export async function fetchManagedCategories(
  type?: "income" | "expense",
  includeArchived = true,
): Promise<ManagedCategoryItem[]> {
  const search = new URLSearchParams();
  if (type) search.set("type", type);
  search.set("include_archived", includeArchived ? "true" : "false");
  const data = await apiRequest<{ categories: ManagedCategoryItem[] }>(
    `/api/v1/categories?${search.toString()}`,
  );
  return data.categories;
}

export async function createManagedCategory(
  payload: CategoryCreatePayload,
): Promise<ManagedCategoryItem> {
  const data = await apiRequest<{ category: ManagedCategoryItem }>("/api/v1/categories", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return data.category;
}

export async function updateManagedCategory(
  categoryId: string,
  payload: CategoryUpdatePayload,
): Promise<ManagedCategoryItem> {
  const data = await apiRequest<{ category: ManagedCategoryItem }>(
    `/api/v1/categories/${categoryId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
  return data.category;
}

export async function deleteOrReassignCategory(
  categoryId: string,
  reassignToCategoryId?: string,
): Promise<string> {
  const qs = reassignToCategoryId
    ? `?reassign_to_category_id=${encodeURIComponent(reassignToCategoryId)}`
    : "";
  const data = await apiRequest<{ message: string }>(`/api/v1/categories/${categoryId}${qs}`, {
    method: "DELETE",
  });
  return data.message;
}

export async function fetchCategoryTransactions(
  categoryId: string,
  page = 1,
  pageSize = 20,
): Promise<AccountTransactionsResponse> {
  return apiRequest<AccountTransactionsResponse>(
    `/api/v1/categories/${categoryId}/transactions?page=${page}&page_size=${pageSize}`,
  );
}
