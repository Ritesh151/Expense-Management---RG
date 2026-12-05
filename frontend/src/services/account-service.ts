import { apiRequest } from "@/lib/api-client";
import type {
  AccountCreatePayload,
  AccountItem,
  AccountsSummaryResponse,
  AccountTransactionsResponse,
  AccountUpdatePayload,
  TransferCreatePayload,
  TransferItem,
} from "@/types/accounts";

export async function fetchAccountsSummary(): Promise<AccountsSummaryResponse> {
  return apiRequest<AccountsSummaryResponse>("/api/v1/accounts/summary");
}

export async function fetchAccounts(includeArchived = false): Promise<AccountItem[]> {
  const query = includeArchived ? "?include_archived=true" : "";
  const data = await apiRequest<{ accounts: AccountItem[] }>(`/api/v1/accounts${query}`);
  return data.accounts;
}

export async function fetchAccount(accountId: string): Promise<AccountItem> {
  const data = await apiRequest<{ account: AccountItem }>(`/api/v1/accounts/${accountId}`);
  return data.account;
}

export async function createAccount(payload: AccountCreatePayload): Promise<AccountItem> {
  const data = await apiRequest<{ account: AccountItem }>("/api/v1/accounts", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return data.account;
}

export async function updateAccount(
  accountId: string,
  payload: AccountUpdatePayload,
): Promise<AccountItem> {
  const data = await apiRequest<{ account: AccountItem }>(`/api/v1/accounts/${accountId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
  return data.account;
}

export async function deleteOrArchiveAccount(accountId: string): Promise<string> {
  const data = await apiRequest<{ message: string }>(`/api/v1/accounts/${accountId}`, {
    method: "DELETE",
  });
  return data.message;
}

export async function fetchAccountTransactions(
  accountId: string,
  params: {
    q?: string;
    type?: "income" | "expense" | "transfer" | "";
    start_date?: string;
    end_date?: string;
    sort_order?: "asc" | "desc";
    page?: number;
    page_size?: number;
  } = {},
): Promise<AccountTransactionsResponse> {
  const search = new URLSearchParams();
  if (params.q) search.set("q", params.q);
  if (params.type) search.set("type", params.type);
  if (params.start_date) search.set("start_date", params.start_date);
  if (params.end_date) search.set("end_date", params.end_date);
  if (params.sort_order) search.set("sort_order", params.sort_order);
  if (params.page) search.set("page", String(params.page));
  if (params.page_size) search.set("page_size", String(params.page_size));
  const qs = search.toString();
  return apiRequest<AccountTransactionsResponse>(
    `/api/v1/accounts/${accountId}/transactions${qs ? `?${qs}` : ""}`,
  );
}

export async function createTransfer(payload: TransferCreatePayload): Promise<TransferItem> {
  const data = await apiRequest<{ transfer: TransferItem }>("/api/v1/accounts/transfers", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return data.transfer;
}

export async function reverseTransfer(transferId: string): Promise<TransferItem> {
  const data = await apiRequest<{ transfer: TransferItem }>(
    `/api/v1/accounts/transfers/${transferId}/reverse`,
    {
      method: "POST",
    },
  );
  return data.transfer;
}
