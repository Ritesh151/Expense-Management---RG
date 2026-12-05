export type RecurringTxType = "income" | "expense";

export type RecurringFrequencyType =
  | "daily"
  | "weekly"
  | "biweekly"
  | "monthly"
  | "quarterly"
  | "half_yearly"
  | "yearly"
  | "custom";

export type AutomationMode = "reminder_only" | "scheduled_draft" | "auto_post";

export type RecurringRuleStatus = "active" | "paused" | "cancelled" | "ended";

export type OccurrenceStatus =
  | "scheduled"
  | "due"
  | "pending"
  | "posted"
  | "skipped"
  | "failed"
  | "cancelled";

export interface RecurringRuleItem {
  id: string;
  title: string;
  type: RecurringTxType;
  amount_minor: number;
  currency: string;
  minor_unit_exponent: number;
  category_id: string;
  category_name: string;
  category_color: string;
  account_id: string;
  account_name: string;
  payment_method: string | null;
  merchant: string | null;
  description: string | null;
  notes: string | null;
  frequency: RecurringFrequencyType;
  interval: number;
  custom_interval_days: number;
  weekdays: number[];
  day_of_month: number | null;
  month_of_year: number | null;
  start_date: string;
  end_date: string | null;
  next_occurrence: string;
  timezone: string;
  max_occurrences: number | null;
  generated_count: number;
  automation_mode: AutomationMode;
  reminder_days_before: number;
  reminders_enabled: boolean;
  status: RecurringRuleStatus;
  last_executed_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface RecurringOccurrenceItem {
  id: string;
  recurring_id: string;
  title: string;
  type: RecurringTxType;
  amount_minor: number;
  currency: string;
  minor_unit_exponent: number;
  scheduled_for_utc: string;
  status: OccurrenceStatus;
  automation_mode: AutomationMode;
  transaction_id: string | null;
  retry_count: number;
  error_message: string | null;
  is_forecast: boolean;
  created_at: string;
  updated_at: string;
}

export interface RecurringDashboardSummary {
  currency: string;
  minor_unit_exponent: number;
  active_count: number;
  paused_count: number;
  due_count: number;
  failed_count: number;
  upcoming_income_minor: number;
  upcoming_expenses_minor: number;
  rules: RecurringRuleItem[];
  recent_occurrences: RecurringOccurrenceItem[];
}

export interface RecurringForecastResponse {
  currency: string;
  minor_unit_exponent: number;
  horizon_days: number;
  expected_income_minor: number;
  expected_expenses_minor: number;
  expected_net_cash_flow_minor: number;
  is_estimate: boolean;
  disclaimer: string;
  upcoming_items: RecurringOccurrenceItem[];
}

export interface RecurringCalendarResponse {
  start_date: string;
  end_date: string;
  items: RecurringOccurrenceItem[];
}

export interface RecurringRuleCreatePayload {
  title: string;
  type: RecurringTxType;
  amount_minor: number;
  currency: string;
  category_id: string;
  account_id: string;
  payment_method?: string | null;
  merchant?: string | null;
  description?: string | null;
  notes?: string | null;
  frequency: RecurringFrequencyType;
  interval: number;
  custom_interval_days: number;
  weekdays: number[];
  day_of_month?: number | null;
  month_of_year?: number | null;
  start_date: string;
  end_date?: string | null;
  timezone: string;
  max_occurrences?: number | null;
  automation_mode: AutomationMode;
  reminder_days_before: number;
  reminders_enabled: boolean;
}

export type RecurringRuleUpdatePayload = Partial<
  Omit<RecurringRuleCreatePayload, "type" | "currency" | "start_date">
> & {
  next_occurrence_date?: string | null;
};

export const FREQUENCY_LABELS: Record<RecurringFrequencyType, string> = {
  daily: "Daily",
  weekly: "Weekly",
  biweekly: "Biweekly",
  monthly: "Monthly",
  quarterly: "Quarterly",
  half_yearly: "Half-yearly",
  yearly: "Yearly",
  custom: "Custom Interval",
};

export const AUTOMATION_MODE_LABELS: Record<AutomationMode, string> = {
  reminder_only: "Reminder Only",
  scheduled_draft: "Scheduled Draft",
  auto_post: "Automatic Posting",
};
