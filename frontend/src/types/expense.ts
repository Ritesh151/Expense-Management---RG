import type { RecurringFrequency } from "@/types/income";

export type ExpensePaymentMethod =
  | "cash"
  | "upi"
  | "debit_card"
  | "credit_card"
  | "bank_transfer"
  | "net_banking"
  | "wallet"
  | "other";

export type RecurringExpenseStatus = "active" | "paused" | "cancelled";
export type OccurrenceStatus = "scheduled" | "due" | "paid" | "skipped" | "failed";

export interface ExpenseCategory {
  id: string;
  name: string;
  description: string | null;
  icon: string;
  color: string;
  category_type: "expense";
  is_active: boolean;
  is_system: boolean;
  created_at: string;
}

export interface ExpenseAttachment {
  attachment_id: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  uploaded_at: string;
}

export interface ExpenseRecord {
  id: string;
  title: string;
  amount_minor: number;
  currency: string;
  minor_unit_exponent: number;
  category_id: string | null;
  category_name: string;
  category_color: string;
  account_id: string;
  account_name: string;
  account_type: string;
  payment_method: ExpensePaymentMethod;
  occurred_at: string;
  merchant: string | null;
  description: string | null;
  notes: string | null;
  reference_number: string | null;
  tags: string[];
  attachments: ExpenseAttachment[];
  status: "posted" | "pending" | "reversed";
  recurring_source_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExpenseListResponse {
  items: ExpenseRecord[];
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface ExpenseSummaryData {
  currency: string;
  minor_unit_exponent: number;
  total_expenses_minor: number;
  today_expenses_minor: number;
  current_month_expenses_minor: number;
  previous_month_expenses_minor: number;
  average_daily_spending_minor: number;
  highest_spending_category: string | null;
  highest_spending_category_minor: number;
  month_over_month_percent: number | null;
}

export interface ExpenseBreakdownItem {
  key: string;
  label: string;
  color: string;
  amount_minor: number;
  percentage: number;
}

export interface ExpenseAnalyticsData {
  currency: string;
  minor_unit_exponent: number;
  daily_series: { bucket: string; label: string; amount_minor: number }[];
  weekly_series: { bucket: string; label: string; amount_minor: number }[];
  monthly_series: { bucket: string; label: string; amount_minor: number }[];
  yearly_series: { bucket: string; label: string; amount_minor: number }[];
  category_spending: ExpenseBreakdownItem[];
  account_spending: ExpenseBreakdownItem[];
  payment_method_distribution: ExpenseBreakdownItem[];
}

export interface RecurringOccurrence {
  id: string;
  recurring_id: string;
  scheduled_for_utc: string;
  amount_minor: number;
  currency: string;
  status: OccurrenceStatus;
  transaction_id: string | null;
}

export interface RecurringExpenseRecord {
  id: string;
  title: string;
  amount_minor: number;
  currency: string;
  minor_unit_exponent: number;
  category_id: string;
  category_name: string;
  account_id: string;
  account_name: string;
  payment_method: ExpensePaymentMethod;
  merchant: string | null;
  frequency: RecurringFrequency;
  custom_interval_days: number;
  start_date: string;
  next_occurrence: string;
  end_date: string | null;
  reminder_days_before: number;
  auto_pay: boolean;
  status: RecurringExpenseStatus;
  description: string | null;
  due_occurrences: RecurringOccurrence[];
  created_at: string;
  updated_at: string;
}
