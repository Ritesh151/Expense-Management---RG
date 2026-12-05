"use client";

import * as React from "react";
import { parseDecimalToMinorUnits } from "@/components/features/income/income-form";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type { AccountItem, ManagedCategoryItem } from "@/types/accounts";
import type {
  BudgetCreatePayload,
  BudgetFrequency,
  BudgetItem,
  BudgetType,
  BudgetUpdatePayload,
  RolloverPolicy,
} from "@/types/budgets";

const BUDGET_TYPE_OPTIONS: { label: string; value: BudgetType }[] = [
  { label: "Monthly Budget", value: "monthly" },
  { label: "Weekly Budget", value: "weekly" },
  { label: "Yearly Budget", value: "yearly" },
  { label: "Category-wise Budget", value: "category" },
  { label: "Overall Spending Budget", value: "overall" },
  { label: "Custom Date Range", value: "custom" },
];

const FREQUENCY_OPTIONS: { label: string; value: BudgetFrequency }[] = [
  { label: "Monthly", value: "monthly" },
  { label: "Weekly", value: "weekly" },
  { label: "Yearly", value: "yearly" },
  { label: "Custom", value: "custom" },
  { label: "One-time", value: "one_time" },
];

const ROLLOVER_OPTIONS: { label: string; value: RolloverPolicy }[] = [
  { label: "No Rollover (Reset each period)", value: "none" },
  { label: "Carry Unused Balance Forward", value: "carry_unused" },
  { label: "Carry All (Unused or Overspent)", value: "carry_all" },
];

const CURRENCY_OPTIONS = [
  { label: "USD ($)", value: "USD" },
  { label: "INR (₹)", value: "INR" },
  { label: "EUR (€)", value: "EUR" },
  { label: "GBP (£)", value: "GBP" },
  { label: "CAD ($)", value: "CAD" },
  { label: "AUD ($)", value: "AUD" },
  { label: "JPY (¥)", value: "JPY" },
];

function getDefaultMonthDates(): { start: string; end: string } {
  const now = new Date();
  const y = now.getFullYear();
  const m = now.getMonth();
  const start = new Date(Date.UTC(y, m, 1)).toISOString().slice(0, 10);
  const end = new Date(Date.UTC(y, m + 1, 0)).toISOString().slice(0, 10);
  return { start, end };
}

function formatMinorInput(minor: number, exponent: number): string {
  if (exponent === 0) return String(minor);
  const div = 10 ** exponent;
  const whole = Math.floor(minor / div);
  const frac = String(minor % div).padStart(exponent, "0");
  return `${whole}.${frac}`;
}

interface BudgetFormProps {
  mode: "create" | "edit";
  initialBudget?: BudgetItem;
  categories: ManagedCategoryItem[];
  accounts: AccountItem[];
  defaultCurrency?: string;
  defaultThresholds?: number[];
  defaultRolloverPolicy?: RolloverPolicy;
  submitting: boolean;
  errorMessage?: string | null;
  onSubmit: (payload: BudgetCreatePayload | BudgetUpdatePayload) => Promise<void>;
  onCancel: () => void;
}

export function BudgetForm({
  mode,
  initialBudget,
  categories,
  accounts,
  defaultCurrency = "USD",
  defaultThresholds = [50, 75, 90, 100],
  defaultRolloverPolicy = "none",
  submitting,
  errorMessage,
  onSubmit,
  onCancel,
}: BudgetFormProps) {
  const defaults = React.useMemo(() => getDefaultMonthDates(), []);
  const initialCurrency = initialBudget?.currency ?? defaultCurrency;
  const initialExp =
    initialBudget?.minor_unit_exponent ?? (initialCurrency === "JPY" ? 0 : 2);

  const [name, setName] = React.useState(initialBudget?.name ?? "");
  const [budgetType, setBudgetType] = React.useState<BudgetType>(
    initialBudget?.budget_type ?? "monthly",
  );
  const [frequency, setFrequency] = React.useState<BudgetFrequency>(
    initialBudget?.frequency ?? "monthly",
  );
  const [currency, setCurrency] = React.useState(initialCurrency);
  const [amount, setAmount] = React.useState(
    initialBudget ? formatMinorInput(initialBudget.amount_minor, initialExp) : "",
  );
  const [startDate, setStartDate] = React.useState(
    initialBudget?.start_date ?? defaults.start,
  );
  const [endDate, setEndDate] = React.useState(
    initialBudget?.end_date ?? defaults.end,
  );
  const [selectedCategoryIds, setSelectedCategoryIds] = React.useState<string[]>(
    initialBudget?.category_ids ?? [],
  );
  const [selectedAccountIds, setSelectedAccountIds] = React.useState<string[]>(
    initialBudget?.account_ids ?? [],
  );
  const [thresholdsInput, setThresholdsInput] = React.useState(
    (initialBudget?.alert_thresholds ?? defaultThresholds).join(", "),
  );
  const [notificationsEnabled, setNotificationsEnabled] = React.useState(
    initialBudget?.notifications_enabled ?? true,
  );
  const [rolloverPolicy, setRolloverPolicy] = React.useState<RolloverPolicy>(
    initialBudget?.rollover_policy ?? defaultRolloverPolicy,
  );
  const [notes, setNotes] = React.useState(initialBudget?.notes ?? "");
  const [validationError, setValidationError] = React.useState<string | null>(null);

  const exponent = currency.toUpperCase() === "JPY" ? 0 : 2;
  const activeExpenseCategories = React.useMemo(
    () => categories.filter((c) => c.type === "expense" && c.is_active),
    [categories],
  );
  const activeAccounts = React.useMemo(
    () => accounts.filter((a) => !a.is_archived),
    [accounts],
  );

  const toggleId = (list: string[], id: string, setter: (v: string[]) => void) => {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setValidationError(null);

    if (!name.trim()) {
      setValidationError("Budget name is required.");
      return;
    }

    const amountMinor = parseDecimalToMinorUnits(amount, exponent);
    if (amountMinor == null) {
      setValidationError(
        `Enter a valid positive budget amount (up to ${exponent} decimal places).`,
      );
      return;
    }

    if (!startDate || !endDate || endDate < startDate) {
      setValidationError("End date must not precede start date.");
      return;
    }

    if (budgetType === "category" && selectedCategoryIds.length === 0) {
      setValidationError("Select at least one category for a category-wise budget.");
      return;
    }

    const parsedThresholds = thresholdsInput
      .split(",")
      .map((s) => Number.parseInt(s.trim(), 10))
      .filter((n) => Number.isInteger(n) && n >= 1 && n <= 500);
    const uniqueThresholds = Array.from(new Set(parsedThresholds)).sort((a, b) => a - b);
    if (uniqueThresholds.length === 0) {
      setValidationError("Enter at least one alert threshold between 1 and 500.");
      return;
    }

    if (mode === "create") {
      const payload: BudgetCreatePayload = {
        name: name.trim(),
        budget_type: budgetType,
        amount_minor: amountMinor,
        currency,
        start_date: startDate,
        end_date: endDate,
        frequency,
        category_ids: selectedCategoryIds,
        account_ids: selectedAccountIds,
        alert_thresholds: uniqueThresholds,
        notifications_enabled: notificationsEnabled,
        rollover_policy: rolloverPolicy,
        notes: notes.trim() || null,
      };
      await onSubmit(payload);
      return;
    }

    const updatePayload: BudgetUpdatePayload = {
      name: name.trim(),
      budget_type: budgetType,
      amount_minor: amountMinor,
      start_date: startDate,
      end_date: endDate,
      frequency,
      category_ids: selectedCategoryIds,
      account_ids: selectedAccountIds,
      alert_thresholds: uniqueThresholds,
      notifications_enabled: notificationsEnabled,
      rollover_policy: rolloverPolicy,
      notes: notes.trim() || null,
    };
    await onSubmit(updatePayload);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {(validationError || errorMessage) && (
        <div
          role="alert"
          className="rounded-lg border border-danger-border bg-danger-soft px-4 py-3 text-small text-danger-text"
        >
          {validationError ?? errorMessage}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Input
          label="Budget Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Monthly Groceries & Dining"
          required
          maxLength={80}
        />

        <Select
          label="Budget Type"
          value={budgetType}
          onChange={(e) => setBudgetType(e.target.value as BudgetType)}
          options={BUDGET_TYPE_OPTIONS}
        />

        <Input
          label={`Budget Amount (${currency})`}
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          placeholder={exponent === 0 ? "10000" : "500.00"}
          required
        />

        <Select
          label="Currency"
          value={currency}
          onChange={(e) => setCurrency(e.target.value)}
          options={CURRENCY_OPTIONS}
          disabled={mode === "edit"}
        />

        <Input
          label="Start Date"
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          required
        />

        <Input
          label="End Date"
          type="date"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
          required
        />

        <Select
          label="Frequency"
          value={frequency}
          onChange={(e) => setFrequency(e.target.value as BudgetFrequency)}
          options={FREQUENCY_OPTIONS}
        />

        <Select
          label="Rollover Policy"
          value={rolloverPolicy}
          onChange={(e) => setRolloverPolicy(e.target.value as RolloverPolicy)}
          options={ROLLOVER_OPTIONS}
        />
      </div>

      <div className="space-y-2">
        <span className="text-small font-medium text-text-primary">
          Expense Categories {budgetType === "category" ? "(Required)" : "(Optional — leave empty for all)"}
        </span>
        <div className="flex flex-wrap gap-2 rounded-xl border border-border-subtle bg-surface-subtle p-3">
          {activeExpenseCategories.length === 0 ? (
            <span className="text-caption text-text-muted">
              No active expense categories found.
            </span>
          ) : (
            activeExpenseCategories.map((cat) => {
              const selected = selectedCategoryIds.includes(cat.id);
              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() =>
                    toggleId(selectedCategoryIds, cat.id, setSelectedCategoryIds)
                  }
                  className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-caption font-medium transition-colors ${
                    selected
                      ? "border-accent-primary bg-accent-soft-green text-accent-primary"
                      : "border-border-subtle bg-surface-card text-text-secondary hover:border-border-strong"
                  }`}
                >
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: cat.color }}
                  />
                  {cat.name}
                </button>
              );
            })
          )}
        </div>
      </div>

      {activeAccounts.length > 0 && (
        <div className="space-y-2">
          <span className="text-small font-medium text-text-primary">
            Filter by Accounts (Optional — leave empty for all accounts)
          </span>
          <div className="flex flex-wrap gap-2 rounded-xl border border-border-subtle bg-surface-subtle p-3">
            {activeAccounts.map((acct) => {
              const selected = selectedAccountIds.includes(acct.id);
              return (
                <button
                  key={acct.id}
                  type="button"
                  onClick={() =>
                    toggleId(selectedAccountIds, acct.id, setSelectedAccountIds)
                  }
                  className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-caption font-medium transition-colors ${
                    selected
                      ? "border-accent-primary bg-accent-soft-green text-accent-primary"
                      : "border-border-subtle bg-surface-card text-text-secondary hover:border-border-strong"
                  }`}
                >
                  {acct.name} ({acct.currency})
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Input
          label="Alert Thresholds (%)"
          value={thresholdsInput}
          onChange={(e) => setThresholdsInput(e.target.value)}
          placeholder="50, 75, 90, 100"
          helperText="Comma-separated utilization percentages that trigger alerts."
        />

        <div className="flex items-center pt-6">
          <Checkbox
            label="Enable in-app budget threshold alerts"
            checked={notificationsEnabled}
            onChange={(e) => setNotificationsEnabled(e.target.checked)}
          />
        </div>
      </div>

      <Textarea
        label="Notes (Optional)"
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        placeholder="Savings goals or spending guidelines for this budget..."
        maxLength={400}
        rows={2}
      />

      <div className="flex items-center justify-end gap-3 border-t border-border-subtle pt-4">
        <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" disabled={submitting}>
          {submitting
            ? mode === "create"
              ? "Creating..."
              : "Saving..."
            : mode === "create"
              ? "Create Budget"
              : "Save Changes"}
        </Button>
      </div>
    </form>
  );
}
