"use client";

import * as React from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type {
  IncomeAccountOption,
  IncomeCategory,
  IncomeRecord,
  PaymentMethod,
} from "@/types/income";

export function parseDecimalToMinorUnits(raw: string, exponent: number): number | null {
  const trimmed = raw.trim();
  if (!/^\d+(\.\d+)?$/.test(trimmed)) return null;
  const [wholePart = "0", fracPart = ""] = trimmed.split(".");
  if (fracPart.length > exponent) return null;
  const paddedFrac = fracPart.padEnd(exponent, "0");
  const combined = `${wholePart}${paddedFrac}`;
  const parsed = Number.parseInt(combined, 10);
  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : null;
}

const PAYMENT_METHODS: { label: string; value: PaymentMethod }[] = [
  { label: "Bank Transfer", value: "bank_transfer" },
  { label: "Direct Deposit", value: "direct_deposit" },
  { label: "Cash", value: "cash" },
  { label: "Check", value: "check" },
  { label: "Card", value: "card" },
  { label: "Digital Wallet", value: "digital_wallet" },
  { label: "Other", value: "other" },
];

export interface IncomeFormValues {
  title: string;
  amount_minor: number;
  category_id: string;
  account_id: string;
  payment_method: PaymentMethod;
  occurred_at: string;
  description: string | null;
  notes: string | null;
  reference_number: string | null;
  attachment_name: string | null;
}

export function IncomeForm({
  categories,
  accounts,
  initialRecord,
  submitLabel = "Save Income",
  onSubmit,
  onCancel,
}: {
  categories: IncomeCategory[];
  accounts: IncomeAccountOption[];
  initialRecord?: IncomeRecord;
  submitLabel?: string;
  onSubmit: (values: IncomeFormValues) => Promise<void>;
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
  const [paymentMethod, setPaymentMethod] = React.useState<PaymentMethod>(
    initialRecord?.payment_method ?? "bank_transfer",
  );
  const [dateValue, setDateValue] = React.useState(() => {
    if (initialRecord) {
      return initialRecord.occurred_at.slice(0, 10);
    }
    return new Date().toISOString().slice(0, 10);
  });
  const [description, setDescription] = React.useState(
    initialRecord?.description ?? "",
  );
  const [notes, setNotes] = React.useState(initialRecord?.notes ?? "");
  const [referenceNumber, setReferenceNumber] = React.useState(
    initialRecord?.reference_number ?? "",
  );
  const [attachmentName, setAttachmentName] = React.useState(
    initialRecord?.attachment_name ?? "",
  );
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const selectedAccount = accounts.find((a) => a.id === accountId) ?? defaultAccount;
  const exponent = selectedAccount?.minor_unit_exponent ?? 2;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!title.trim()) {
      setError("Income title is required.");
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
      setError("Please select an income category.");
      return;
    }
    if (!accountId) {
      setError("Please select an account.");
      return;
    }
    if (!dateValue) {
      setError("Please select a valid income date.");
      return;
    }

    setSubmitting(true);
    try {
      await onSubmit({
        title: title.trim(),
        amount_minor: minor,
        category_id: categoryId,
        account_id: accountId,
        payment_method: paymentMethod,
        occurred_at: new Date(`${dateValue}T12:00:00.000Z`).toISOString(),
        description: description.trim() || null,
        notes: notes.trim() || null,
        reference_number: referenceNumber.trim() || null,
        attachment_name: attachmentName.trim() || null,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save income.");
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
          label="Income title"
          placeholder="e.g., Monthly Salary"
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
          onChange={(e) => setPaymentMethod(e.target.value as PaymentMethod)}
          options={PAYMENT_METHODS}
        />
        <Input
          label="Income date"
          type="date"
          value={dateValue}
          onChange={(e) => setDateValue(e.target.value)}
          required
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          label="Reference number (optional)"
          placeholder="e.g., INV-2026-104"
          value={referenceNumber}
          onChange={(e) => setReferenceNumber(e.target.value)}
        />
        <Input
          label="Attachment reference (optional)"
          placeholder="e.g., payslip_dec.pdf"
          value={attachmentName}
          onChange={(e) => setAttachmentName(e.target.value)}
        />
      </div>

      <Input
        label="Description (optional)"
        placeholder="Short summary of this income"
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

