"use client";

import * as React from "react";
import { Modal } from "@/components/feedback/modal";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { parseDecimalToMinorUnits } from "@/components/features/income/income-form";
import { createTransfer } from "@/services/account-service";
import { formatMinorCurrency } from "@/lib/format";
import type { AccountItem, TransferItem } from "@/types/accounts";

interface TransferModalProps {
  open: boolean;
  onClose: () => void;
  accounts: AccountItem[];
  defaultSourceId?: string;
  onSuccess: (transfer: TransferItem) => void;
}

export function TransferModal({
  open,
  onClose,
  accounts,
  defaultSourceId,
  onSuccess,
}: TransferModalProps) {
  const activeAccounts = React.useMemo(
    () => accounts.filter((acct) => !acct.is_archived),
    [accounts],
  );

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Transfer Between Accounts"
      description="Atomically debit the source account and credit the destination account."
    >
      {open ? (
        <TransferModalForm
          key={`${defaultSourceId ?? "none"}-${activeAccounts.length}`}
          activeAccounts={activeAccounts}
          defaultSourceId={defaultSourceId}
          onClose={onClose}
          onSuccess={onSuccess}
        />
      ) : null}
    </Modal>
  );
}

interface TransferModalFormProps {
  activeAccounts: AccountItem[];
  defaultSourceId?: string;
  onClose: () => void;
  onSuccess: (transfer: TransferItem) => void;
}

function TransferModalForm({
  activeAccounts,
  defaultSourceId,
  onClose,
  onSuccess,
}: TransferModalFormProps) {
  const initialSource = defaultSourceId || activeAccounts[0]?.id || "";
  const initialDest =
    activeAccounts.find((a) => a.id !== initialSource)?.id ??
    activeAccounts[1]?.id ??
    "";

  const [sourceId, setSourceId] = React.useState(initialSource);
  const [destId, setDestId] = React.useState(initialDest);
  const [amount, setAmount] = React.useState("");
  const [exchangeRate, setExchangeRate] = React.useState("1");
  const [occurredAt, setOccurredAt] = React.useState(() =>
    new Date().toISOString().slice(0, 16),
  );
  const [description, setDescription] = React.useState("");
  const [referenceNumber, setReferenceNumber] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [idempotencyKey] = React.useState(() =>
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `txf-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
  );

  const sourceAccount = activeAccounts.find((a) => a.id === sourceId);
  const destAccount = activeAccounts.find((a) => a.id === destId);
  const isCrossCurrency =
    Boolean(sourceAccount && destAccount) &&
    sourceAccount?.currency !== destAccount?.currency;

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (!sourceAccount || !destAccount) {
      setError("Please select both source and destination accounts.");
      return;
    }
    if (sourceAccount.id === destAccount.id) {
      setError("Source and destination accounts must be different.");
      return;
    }

    const amountMinor = parseDecimalToMinorUnits(
      amount,
      sourceAccount.minor_unit_exponent,
    );
    if (amountMinor == null) {
      setError(
        `Enter a valid positive amount with up to ${sourceAccount.minor_unit_exponent} decimal places.`,
      );
      return;
    }

    if (isCrossCurrency) {
      const rateNum = Number(exchangeRate.trim());
      if (!exchangeRate.trim() || Number.isNaN(rateNum) || rateNum <= 0) {
        setError("Enter a valid positive exchange rate for cross-currency transfers.");
        return;
      }
    }

    setSubmitting(true);
    try {
      const transfer = await createTransfer({
        source_account_id: sourceAccount.id,
        destination_account_id: destAccount.id,
        amount_minor: amountMinor,
        exchange_rate: isCrossCurrency ? exchangeRate.trim() : null,
        occurred_at: new Date(occurredAt).toISOString(),
        description: description.trim() || null,
        reference_number: referenceNumber.trim() || null,
        idempotency_key: idempotencyKey,
      });
      onSuccess(transfer);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to complete transfer.");
    } finally {
      setSubmitting(false);
    }
  };

  const accountOptions = activeAccounts.map((acct) => ({
    value: acct.id,
    label: `${acct.name} (${formatMinorCurrency(
      acct.current_balance_minor,
      acct.currency,
      acct.minor_unit_exponent,
    )})`,
  }));

  return (
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div
            role="alert"
            className="rounded-lg border border-danger-border bg-danger-soft px-3 py-2 text-small text-danger-text"
          >
            {error}
          </div>
        )}

        <Select
          label="From Account"
          value={sourceId}
          onChange={(e) => setSourceId(e.target.value)}
          options={accountOptions}
          required
        />

        <Select
          label="To Account"
          value={destId}
          onChange={(e) => setDestId(e.target.value)}
          options={accountOptions}
          required
        />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Input
            label={`Amount (${sourceAccount?.currency ?? "USD"})`}
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="0.00"
            required
          />
          <Input
            label="Date & Time"
            type="datetime-local"
            value={occurredAt}
            onChange={(e) => setOccurredAt(e.target.value)}
            required
          />
        </div>

        {isCrossCurrency && (
          <Input
            label={`Exchange Rate (1 ${sourceAccount?.currency} = ? ${destAccount?.currency})`}
            value={exchangeRate}
            onChange={(e) => setExchangeRate(e.target.value)}
            placeholder="e.g. 83.25"
            required
          />
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Input
            label="Description (Optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="e.g. Credit card bill payment"
            maxLength={240}
          />
          <Input
            label="Reference # (Optional)"
            value={referenceNumber}
            onChange={(e) => setReferenceNumber(e.target.value)}
            placeholder="e.g. TXF-9041"
            maxLength={80}
          />
        </div>

        <div className="flex items-center justify-end gap-3 pt-2">
          <Button type="button" variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" disabled={submitting || activeAccounts.length < 2}>
            {submitting ? "Transferring..." : "Complete Transfer"}
          </Button>
        </div>
      </form>
  );
}
