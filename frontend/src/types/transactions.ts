export type TransactionKind =
  | "all"
  | "income"
  | "expense"
  | "transfer"
  | "refund"
  | "reversal"
  | "adjustment";

export type TransactionSort =
  | "newest"
  | "oldest"
  | "highest_amount"
  | "lowest_amount"
  | "title_asc"
  | "recently_updated";

export type TransactionDatePreset =
  | "all"
  | "today"
  | "yesterday"
  | "last_7_days"
  | "last_30_days"
  | "this_week"
  | "last_week"
  | "this_month"
  | "last_month"
  | "this_year"
  | "custom";

export interface TransactionAttachmentMeta {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  uploaded_at: string | null;
}

export interface TransactionAuditEntry {
  id: string;
  action: string;
  summary: string;
  changes: Record<string, unknown>;
  created_at: string;
}

export interface TransactionRecord {
  id: string;
  title: string;
  type: "income" | "expense" | "transfer";
  display_kind: "income" | "expense" | "transfer" | "refund" | "reversal" | "adjustment";
  amount_minor: number;
  currency: string;
  minor_unit_exponent: number;
  category_id: string | null;
  category_name: string;
  category_color: string;
  account_id: string | null;
  account_name: string;
  transfer_group_id: string | null;
  transfer_direction: "in" | "out" | null;
  counterparty_account_id: string | null;
  counterparty_account_name: string | null;
  is_refund: boolean;
  refund_of_id: string | null;
  reversal_of_id: string | null;
  is_adjustment: boolean;
  payment_method: string | null;
  status: "posted" | "pending" | "reversed";
  is_archived: boolean;
  merchant: string | null;
  description: string | null;
  notes: string | null;
  reference_number: string | null;
  tags: string[];
  attachments_count: number;
  attachments: TransactionAttachmentMeta[];
  occurred_at: string;
  created_at: string;
  updated_at: string;
}

export interface TransactionSummary {
  currency: string;
  minor_unit_exponent: number;
  total_income_minor: number;
  total_expenses_minor: number;
  net_cash_flow_minor: number;
  total_transfers_minor: number;
  transaction_count: number;
  average_expense_minor: number;
  largest_expense_minor: number;
  largest_income_minor: number;
  multi_currency_warning: boolean;
  currencies_present: string[];
}

export interface TransactionListResponse {
  items: TransactionRecord[];
  summary: TransactionSummary;
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
  next_cursor: string | null;
}

export interface TransactionDetailResponse {
  transaction: TransactionRecord;
  audit_history: TransactionAuditEntry[];
  related_transaction: TransactionRecord | null;
}

export interface TransactionFilterState {
  date_preset: TransactionDatePreset;
  start_date?: string | null;
  end_date?: string | null;
  kind: TransactionKind;
  category_id?: string | null;
  account_id?: string | null;
  payment_method?: string | null;
  status?: "posted" | "pending" | "reversed" | null;
  currency?: string | null;
  merchant?: string | null;
  tag?: string | null;
  min_amount_minor?: number | null;
  max_amount_minor?: number | null;
  exact_amount_minor?: number | null;
  q?: string | null;
  sort: TransactionSort;
  include_archived?: boolean;
}

export interface SavedFilterItem {
  id: string;
  name: string;
  is_default: boolean;
  filters: TransactionFilterState;
  created_at: string;
  updated_at: string;
}

export interface BulkActionResponse {
  action: string;
  total_requested: number;
  succeeded_ids: string[];
  failed: { id: string; reason: string }[];
  csv_content: string | null;
}
