"use client";

import * as React from "react";
import { parseDecimalToMinorUnits } from "@/components/features/income/income-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type {
  ExpenseCategory,
  ExpensePaymentMethod,
  ExpenseRecord,
} from "@/types/expense";
import type { IncomeAccountOption } from "@/types/income";

export const EXPENSE_PAYMENT_METHODS: {
  label: string;
  value: ExpensePaymentMethod;
}[] = [
  { label: "Debit Card", value: "debit_card" },
  { label: "Credit Card", value: "credit_card" },
  { label: "UPI", value: "upi" },
  { label: "Cash", value: "cash" },
  { label: "Bank Transfer", value: "bank_transfer" },
  { label: "Net Banking", value: "net_banking" },
  { label: "Wallet", value: "wallet" },
  { label: "Other", value: "other" },
];

export interface ExpenseFormValues {
  title: string;
  amount_minor: number;
  category_id: string;
  account_id: string;
  payment_method: ExpensePaymentMethod;
  occurred_at: string;
  merchant: string | null;
  description: string | null;
  notes: string | null;
  reference_number: string | null;
  tags: string[];
}

export function ExpenseForm({
  categories,
  accounts,
  initialRecord,
  submitLabel = "Save Expense",
  onSubmit,
  onCancel,
}: {
  categories: ExpenseCategory[];
  accounts: IncomeAccountOption[];
  initialRecord?: ExpenseRecord;
  submitLabel?: string;
  onSubmit: (values: ExpenseFormValues) => Promise<void>;
  onCancel: () => void;
}) {
  const defaultAccount = accounts[0];
  const defaultCategory = categories[0];

  const [title, setTitle] = React.useState(initialRecord?.title ?? "");
  const [amountInput, setAmountInput] = React.useState(() => {
    if (!initialRecord) return "";
    const exp = initialRecord.minor_unit_exponent;
    return (initialRecord.amount_minor / 10 ** exp).toFixed(exp);
  });
  const [categoryId, setCategoryId] = React.useState(
    initialRecord?.category_id ?? defaultCategory?.id ?? "",
  );
  const [accountId, setAccountId] = React.useState(
    initialRecord?.account_id ?? defaultAccount?.id ?? "",
  );
  const [paymentMethod, setPaymentMethod] = React.useState<ExpensePaymentMethod>(
    initialRecord?.payment_method ?? "debit_card",
  );
  const [dateValue, setDateValue] = React.useState(() =>
    initialRecord
      ? initialRecord.occurred_at.slice(0, 10)
      : new Date().toISOString().slice(0, 10),
  );
  const [merchant, setMerchant] = React.useState(initialRecord?.merchant ?? "");
  const [referenceNumber, setReferenceNumber] = React.useState(
    initialRecord?.reference_number ?? "",
  );
  const [tagsInput, setTagsInput] = React.useState(
    initialRecord?.tags.join(", ") ?? "",
  );
  const [description, setDescription] = React.useState(
    initialRecord?.description ?? "",
  );
  const [notes, setNotes] = React.useState(initialRecord?.notes ?? "");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const selectedAccount =
    accounts.find((a) => a.id === accountId) ?? defaultAccount;
  const exponent = selectedAccount?.minor_unit_exponent ?? 2;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!title.trim()) {
      setError("Expense title is required.");
      return;
    }
    const minor = parseDecimalToMinorUnits(amountInput, exponent);
    if (minor === null) {
      setError(
        `Enter a valid positive amount with up to ${exponent} decimal places.`,
      );
      return;
    }
    if (!categoryId) {
      setError("Please select an expense category.");
      return;
    }
    if (!accountId) {
      setError("Please select an account.");
      return;
    }
    if (!dateValue) {
      setError("Please select a valid expense date.");
      return;
    }

    const tags = tagsInput
      .split(",")
      .map((t) => t.trim().toLowerCase())
      .filter(Boolean)
      .slice(0, 10);

    setSubmitting(true);
    try {
      await onSubmit({
        title: title.trim(),
        amount_minor: minor,
        category_id: categoryId,
        account_id: accountId,
        payment_method: paymentMethod,
        occurred_at: new Date(`${dateValue}T12:00:00.000Z`).toISOString(),
        merchant: merchant.trim() || null,
        description: description.trim() || null,
        notes: notes.trim() || null,
        reference_number: referenceNumber.trim() || null,
        tags,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save expense.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-5" noValidate>
      {error ? (
        <div
          role="alert"
          className="rounded-[var(--radius-sm)] border border-expense/30 bg-expense-bg px-3.5 py-2.5 text-small text-expense"
        >
          {error}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          label="Expense title"
          placeholder="e.g., Weekly Groceries"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          required
        />
        <Input
          label={`Amount (${selectedAccount?.currency ?? "USD"})`}
          placeholder="0.00"
          inputMode="decimal"
          value={amountInput}
          onChange={(e) => setAmountInput(e.target.value)}
          required
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Select
          label="Category"
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          options={categories
            .filter((c) => c.is_active)
            .map((c) => ({ label: c.name, value: c.id }))}
        />
        <Select
          label="Account"
          value={accountId}
          onChange={(e) => setAccountId(e.target.value)}
          options={accounts.map((a) => ({
            label: `${a.name} (${a.currency})`,
            value: a.id,
          }))}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Select
          label="Payment method"
          value={paymentMethod}
          onChange={(e) =>
            setPaymentMethod(e.target.value as ExpensePaymentMethod)
          }
          options={EXPENSE_PAYMENT_METHODS}
        />
        <Input
          label="Expense date"
          type="date"
          value={dateValue}
          onChange={(e) => setDateValue(e.target.value)}
          required
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          label="Merchant / Payee (optional)"
          placeholder="e.g., Whole Foods"
          value={merchant}
          onChange={(e) => setMerchant(e.target.value)}
        />
        <Input
          label="Reference number (optional)"
          placeholder="e.g., RCPT-9081"
          value={referenceNumber}
          onChange={(e) => setReferenceNumber(e.target.value)}
        />
      </div>

      <Input
        label="Tags (optional, comma-separated)"
        placeholder="e.g., groceries, household"
        value={tagsInput}
        onChange={(e) => setTagsInput(e.target.value)}
      />

      <Input
        label="Description (optional)"
        placeholder="Short summary of this expense"
        value={description}
        onChange={(e) => setDescription(e.target.value)}
      />

      <Textarea
        label="Notes (optional)"
        placeholder="Additional details or memo"
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
      />

      <div className="flex items-center justify-end gap-3 border-t border-border-default pt-4">
        <Button variant="secondary" onClick={onCancel} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" isLoading={submitting}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}
