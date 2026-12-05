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
  AutomationMode,
  RecurringFrequencyType,
  RecurringRuleCreatePayload,
  RecurringRuleItem,
  RecurringRuleUpdatePayload,
  RecurringTxType,
} from "@/types/recurring";

const FREQUENCY_OPTIONS: { label: string; value: RecurringFrequencyType }[] = [
  { label: "Daily", value: "daily" },
  { label: "Weekly", value: "weekly" },
  { label: "Biweekly", value: "biweekly" },
  { label: "Monthly", value: "monthly" },
  { label: "Quarterly", value: "quarterly" },
  { label: "Half-yearly", value: "half_yearly" },
  { label: "Yearly", value: "yearly" },
  { label: "Custom Interval (days)", value: "custom" },
];

const AUTOMATION_OPTIONS: { label: string; value: AutomationMode }[] = [
  { label: "Reminder Only (Notify when due)", value: "reminder_only" },
  { label: "Scheduled Draft (Pending review)", value: "scheduled_draft" },
  { label: "Automatic Posting (Post to ledger)", value: "auto_post" },
];

const CURRENCY_OPTIONS = [
  { label: "USD ($)", value: "USD" },
  { label: "INR (₹)", value: "INR" },
  { label: "EUR (€)", value: "EUR" },
  { label: "GBP (£)", value: "GBP" },
  { label: "JPY (¥)", value: "JPY" },
];

function formatMinor(minor: number, exp: number): string {
  if (exp === 0) return String(minor);
  const div = 10 ** exp;
  return `${Math.floor(minor / div)}.${String(minor % div).padStart(exp, "0")}`;
}

interface RecurringFormProps {
  mode: "create" | "edit";
  initialRule?: RecurringRuleItem;
  categories: ManagedCategoryItem[];
  accounts: AccountItem[];
  submitting: boolean;
  errorMessage?: string | null;
  onSubmit: (
    payload: RecurringRuleCreatePayload | RecurringRuleUpdatePayload,
  ) => Promise<void>;
  onCancel: () => void;
}

export function RecurringForm({
  mode,
  initialRule,
  categories,
  accounts,
  submitting,
  errorMessage,
  onSubmit,
  onCancel,
}: RecurringFormProps) {
  const initialCurrency = initialRule?.currency ?? "USD";
  const initialExp =
    initialRule?.minor_unit_exponent ?? (initialCurrency === "JPY" ? 0 : 2);

  const [title, setTitle] = React.useState(initialRule?.title ?? "");
  const [txType, setTxType] = React.useState<RecurringTxType>(
    initialRule?.type ?? "expense",
  );
  const [currency, setCurrency] = React.useState(initialCurrency);
  const [amount, setAmount] = React.useState(
    initialRule ? formatMinor(initialRule.amount_minor, initialExp) : "",
  );
  const [categoryId, setCategoryId] = React.useState(initialRule?.category_id ?? "");
  const [accountId, setAccountId] = React.useState(initialRule?.account_id ?? "");
  const [frequency, setFrequency] = React.useState<RecurringFrequencyType>(
    initialRule?.frequency ?? "monthly",
  );
  const [interval, setInterval] = React.useState(String(initialRule?.interval ?? 1));
  const [customIntervalDays, setCustomIntervalDays] = React.useState(
    String(initialRule?.custom_interval_days ?? 30),
  );
  const [startDate, setStartDate] = React.useState(
    initialRule?.start_date ?? new Date().toISOString().slice(0, 10),
  );
  const [endDate, setEndDate] = React.useState(initialRule?.end_date ?? "");
  const [timezone, setTimezone] = React.useState(initialRule?.timezone ?? "UTC");
  const [automationMode, setAutomationMode] = React.useState<AutomationMode>(
    initialRule?.automation_mode ?? "reminder_only",
  );
  const [reminderDaysBefore, setReminderDaysBefore] = React.useState(
    String(initialRule?.reminder_days_before ?? 1),
  );
  const [remindersEnabled, setRemindersEnabled] = React.useState(
    initialRule?.reminders_enabled ?? true,
  );
  const [merchant, setMerchant] = React.useState(initialRule?.merchant ?? "");
  const [notes, setNotes] = React.useState(initialRule?.notes ?? "");
  const [validationError, setValidationError] = React.useState<string | null>(null);

  const exponent = currency.toUpperCase() === "JPY" ? 0 : 2;
  const matchingCategories = categories.filter(
    (c) => c.type === txType && c.is_active,
  );

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setValidationError(null);

    if (!title.trim()) {
      setValidationError("Title is required.");
      return;
    }
    const amountMinor = parseDecimalToMinorUnits(amount, exponent);
    if (amountMinor == null) {
      setValidationError("Enter a valid positive amount.");
      return;
    }
    if (!categoryId || !accountId) {
      setValidationError("Category and account are required.");
      return;
    }
    if (endDate && endDate < startDate) {
      setValidationError("End date must not precede start date.");
      return;
    }

    if (mode === "create") {
      await onSubmit({
        title: title.trim(),
        type: txType,
        amount_minor: amountMinor,
        currency,
        category_id: categoryId,
        account_id: accountId,
        merchant: merchant.trim() || null,
        notes: notes.trim() || null,
        frequency,
        interval: Math.max(1, Number.parseInt(interval, 10) || 1),
        custom_interval_days: Math.max(
          1,
          Number.parseInt(customIntervalDays, 10) || 30,
        ),
        weekdays: [],
        start_date: startDate,
        end_date: endDate || null,
        timezone: timezone.trim() || "UTC",
        automation_mode: automationMode,
        reminder_days_before: Math.max(
          0,
          Number.parseInt(reminderDaysBefore, 10) || 0,
        ),
        reminders_enabled: remindersEnabled,
      });
      return;
    }

    await onSubmit({
      title: title.trim(),
      amount_minor: amountMinor,
      category_id: categoryId,
      account_id: accountId,
      merchant: merchant.trim() || null,
      notes: notes.trim() || null,
      frequency,
      interval: Math.max(1, Number.parseInt(interval, 10) || 1),
      custom_interval_days: Math.max(
        1,
        Number.parseInt(customIntervalDays, 10) || 30,
      ),
      end_date: endDate || null,
      timezone: timezone.trim() || "UTC",
      automation_mode: automationMode,
      reminder_days_before: Math.max(
        0,
        Number.parseInt(reminderDaysBefore, 10) || 0,
      ),
      reminders_enabled: remindersEnabled,
    });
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
          label="Title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Apartment Rent or Monthly Salary"
          required
          maxLength={120}
        />

        <Select
          label="Transaction Type"
          value={txType}
          onChange={(e) => {
            setTxType(e.target.value as RecurringTxType);
            setCategoryId("");
          }}
          options={[
            { label: "Expense", value: "expense" },
            { label: "Income", value: "income" },
          ]}
          disabled={mode === "edit"}
        />

        <Input
          label={`Amount (${currency})`}
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          placeholder={exponent === 0 ? "5000" : "120.00"}
          required
        />

        <Select
          label="Currency"
          value={currency}
          onChange={(e) => setCurrency(e.target.value)}
          options={CURRENCY_OPTIONS}
          disabled={mode === "edit"}
        />

        <Select
          label="Category"
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          options={[
            { label: "Select category...", value: "" },
            ...matchingCategories.map((c) => ({ label: c.name, value: c.id })),
          ]}
          required
        />

        <Select
          label="Account"
          value={accountId}
          onChange={(e) => setAccountId(e.target.value)}
          options={[
            { label: "Select account...", value: "" },
            ...accounts.map((a) => ({
              label: `${a.name} (${a.currency})`,
              value: a.id,
            })),
          ]}
          required
        />

        <Select
          label="Frequency"
          value={frequency}
          onChange={(e) => setFrequency(e.target.value as RecurringFrequencyType)}
          options={FREQUENCY_OPTIONS}
        />

        {frequency === "custom" ? (
          <Input
            label="Custom Interval (Days)"
            type="number"
            min={1}
            max={3650}
            value={customIntervalDays}
            onChange={(e) => setCustomIntervalDays(e.target.value)}
          />
        ) : (
          <Input
            label="Repeat Every (Interval)"
            type="number"
            min={1}
            max={365}
            value={interval}
            onChange={(e) => setInterval(e.target.value)}
          />
        )}

        <Input
          label="Start Date"
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          disabled={mode === "edit"}
          required
        />

        <Input
          label="End Date (Optional)"
          type="date"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
        />

        <Select
          label="Automation Mode"
          value={automationMode}
          onChange={(e) => setAutomationMode(e.target.value as AutomationMode)}
          options={AUTOMATION_OPTIONS}
          helperText="Auto-posting creates posted ledger entries; scheduled drafts remain pending review."
        />

        <Input
          label="Timezone (IANA)"
          value={timezone}
          onChange={(e) => setTimezone(e.target.value)}
          placeholder="UTC or Asia/Kolkata"
        />

        <Input
          label="Merchant (Optional)"
          value={merchant}
          onChange={(e) => setMerchant(e.target.value)}
          maxLength={80}
        />

        <Input
          label="Reminder Lead Time (Days)"
          type="number"
          min={0}
          max={30}
          value={reminderDaysBefore}
          onChange={(e) => setReminderDaysBefore(e.target.value)}
        />
      </div>

      <Checkbox
        label="Enable due-date and automation reminders"
        checked={remindersEnabled}
        onChange={(e) => setRemindersEnabled(e.target.checked)}
      />

      <Textarea
        label="Notes (Optional)"
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        maxLength={400}
        rows={2}
      />

      <div className="flex justify-end gap-3 border-t border-border-subtle pt-4">
        <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" disabled={submitting}>
          {submitting
            ? mode === "create"
              ? "Creating..."
              : "Saving..."
            : mode === "create"
              ? "Create Schedule"
              : "Save Changes"}
        </Button>
      </div>
    </form>
  );
}
