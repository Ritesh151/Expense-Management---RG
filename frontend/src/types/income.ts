export type PaymentMethod =
  | "bank_transfer"
  | "direct_deposit"
  | "cash"
  | "check"
  | "card"
  | "digital_wallet"
  | "other";

export type RecurringFrequency =
  | "daily"
  | "weekly"
  | "monthly"
  | "quarterly"
  | "yearly"
  | "custom";

export interface IncomeCategory {
  id: string;
  name: string;
  description: string | null;
  icon: string;
  color: string;
  is_active: boolean;
  is_system: boolean;
  created_at: string;
}

export interface IncomeAccountOption {
  id: string;
  name: string;
  account_type: string;
  currency: string;
  minor_unit_exponent: number;
}

export interface IncomeRecord {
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
  payment_method: PaymentMethod;
  occurred_at: string;
  description: string | null;
  notes: string | null;
  reference_number: string | null;
  attachment_name: string | null;
  status: "posted" | "pending" | "reversed";
  is_refund: boolean;
  recurring_source_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface IncomeListResponse {
  items: IncomeRecord[];
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface IncomeSummaryData {
  currency: string;
  minor_unit_exponent: number;
  total_income_minor: number;
  refunds_minor: number;
  current_month_income_minor: number;
  previous_month_income_minor: number;
  average_monthly_income_minor: number;
  highest_income_source: string | null;
  highest_income_source_minor: number;
  income_growth_percent: number | null;
}

export interface IncomeAnalyticsData {
  currency: string;
  minor_unit_exponent: number;
  monthly_series: { bucket: string; label: string; amount_minor: number }[];
  yearly_series: { bucket: string; label: string; amount_minor: number }[];
  category_distribution: {
    category_id: string | null;
    category_name: string;
    color: string;
    amount_minor: number;
    percentage: number;
  }[];
}

export interface RecurringIncomeRecord {
  id: string;
  title: string;
  amount_minor: number;
  currency: string;
  minor_unit_exponent: number;
  category_id: string;
  category_name: string;
  account_id: string;
  account_name: string;
  payment_method: PaymentMethod;
  frequency: RecurringFrequency;
  custom_interval_days: number;
  start_date: string;
  next_occurrence: string;
  end_date: string | null;
  is_active: boolean;
  description: string | null;
  created_at: string;
  updated_at: string;
}

