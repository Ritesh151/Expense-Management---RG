export type AccountType =
  | "cash"
  | "savings"
  | "current"
  | "bank"
  | "credit_card"
  | "digital_wallet"
  | "investment"
  | "other"
  | "checking";

export interface AccountItem {
  id: string;
  name: string;
  account_type: AccountType;
  is_liability: boolean;
  institution_name: string | null;
  masked_identifier: string | null;
  currency: string;
  minor_unit_exponent: number;
  opening_balance_minor: number;
  current_balance_minor: number;
  outstanding_liability_minor: number;
  credit_limit_minor: number | null;
  available_credit_minor: number | null;
  billing_cycle_day: number | null;
  due_day: number | null;
  description: string | null;
  icon: string;
  color: string;
  is_default: boolean;
  is_archived: boolean;
  include_in_net_worth: boolean;
  created_at: string;
  updated_at: string;
}

export interface AccountCreatePayload {
  name: string;
  account_type: AccountType;
  institution_name?: string | null;
  account_number_or_nickname?: string | null;
  currency: string;
  opening_balance_minor: number;
  credit_limit_minor?: number | null;
  billing_cycle_day?: number | null;
  due_day?: number | null;
  description?: string | null;
  icon?: string;
  color?: string;
  is_default?: boolean;
  include_in_net_worth?: boolean;
}

export interface AccountUpdatePayload {
  name?: string;
  institution_name?: string | null;
  account_number_or_nickname?: string | null;
  credit_limit_minor?: number | null;
  billing_cycle_day?: number | null;
  due_day?: number | null;
  description?: string | null;
  icon?: string;
  color?: string;
  is_default?: boolean;
  is_archived?: boolean;
  include_in_net_worth?: boolean;
}

export interface TransferItem {
  id: string;
  source_account_id: string;
  source_account_name: string;
  destination_account_id: string;
  destination_account_name: string;
  source_amount_minor: number;
  source_currency: string;
  source_exponent: number;
  destination_amount_minor: number;
  destination_currency: string;
  destination_exponent: number;
  exchange_rate: string;
  occurred_at: string;
  description: string | null;
  reference_number: string | null;
  status: "posted" | "reversed";
  created_at: string;
}

export interface TransferCreatePayload {
  source_account_id: string;
  destination_account_id: string;
  amount_minor: number;
  exchange_rate?: string | null;
  occurred_at: string;
  description?: string | null;
  reference_number?: string | null;
  idempotency_key?: string | null;
}

export interface AccountsSummaryResponse {
  currency: string;
  minor_unit_exponent: number;
  total_assets_minor: number;
  total_liabilities_minor: number;
  net_worth_minor: number;
  active_accounts_count: number;
  accounts: AccountItem[];
  recent_transfers: TransferItem[];
}

export interface AccountTransactionItem {
  id: string;
  title: string;
  type: "income" | "expense" | "transfer";
  transfer_direction: "in" | "out" | null;
  amount_minor: number;
  currency: string;
  minor_unit_exponent: number;
  category_name: string;
  occurred_at: string;
  status: "posted" | "pending" | "reversed";
  reference_number: string | null;
}

export interface AccountTransactionsResponse {
  items: AccountTransactionItem[];
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface ManagedCategoryItem {
  id: string;
  name: string;
  type: "income" | "expense";
  description: string | null;
  icon: string;
  color: string;
  is_active: boolean;
  is_system: boolean;
  transaction_count: number;
  created_at: string;
  updated_at: string;
}

export interface CategoryCreatePayload {
  name: string;
  type: "income" | "expense";
  description?: string | null;
  icon?: string;
  color?: string;
  is_active?: boolean;
}

export interface CategoryUpdatePayload {
  name?: string;
  description?: string | null;
  icon?: string;
  color?: string;
  is_active?: boolean;
}

export const ACCOUNT_TYPE_LABELS: Record<AccountType, string> = {
  cash: "Cash",
  savings: "Savings Account",
  current: "Current Account",
  bank: "Bank Account",
  credit_card: "Credit Card",
  digital_wallet: "Digital Wallet",
  investment: "Investment Account",
  other: "Other Account",
  checking: "Checking Account",
};
