"use client";

import * as React from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type {
  AccountCreatePayload,
  AccountItem,
  AccountType,
  AccountUpdatePayload,
} from "@/types/accounts";

const ACCOUNT_TYPE_OPTIONS: { label: string; value: AccountType }[] = [
  { label: "Bank Account", value: "bank" },
  { label: "Savings Account", value: "savings" },
  { label: "Current Account", value: "current" },
  { label: "Cash", value: "cash" },
  { label: "Credit Card", value: "credit_card" },
  { label: "Digital Wallet", value: "digital_wallet" },
  { label: "Investment Account", value: "investment" },
  { label: "Other Account", value: "other" },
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

const COLOR_SWATCHES = [
  "#577A62",
  "#2F5D50",
  "#3B6E8C",
  "#8A6B3E",
  "#7B4F6D",
  "#4A5568",
];

function getExponentForCurrency(currency: string): number {
  return currency.toUpperCase() === "JPY" ? 0 : 2;
}

function formatMinorInput(minor: number, exponent: number): string {
  if (exponent === 0) return String(minor);
  const sign = minor < 0 ? "-" : "";
  const abs = Math.abs(minor);
  const divisor = 10 ** exponent;
  const whole = Math.floor(abs / divisor);
  const frac = String(abs % divisor).padStart(exponent, "0");
  return `${sign}${whole}.${frac}`;
}

export function parseSignedDecimalToMinorUnits(
  raw: string,
  exponent: number,
): number | null {
  const trimmed = raw.trim();
  if (!/^-?\d+(\.\d+)?$/.test(trimmed)) return null;
  const negative = trimmed.startsWith("-");
  const unsigned = negative ? trimmed.slice(1) : trimmed;
  const [wholePart = "0", fracPart = ""] = unsigned.split(".");
  if (fracPart.length > exponent) return null;
  const paddedFrac = fracPart.padEnd(exponent, "0");
  const parsed = Number.parseInt(`${wholePart}${paddedFrac}`, 10);
  if (!Number.isSafeInteger(parsed)) return null;
  return negative ? -parsed : parsed;
}

interface AccountFormProps {
  mode: "create" | "edit";
  initialAccount?: AccountItem;
  submitting: boolean;
  errorMessage?: string | null;
  onSubmit: (payload: AccountCreatePayload | AccountUpdatePayload) => Promise<void>;
  onCancel: () => void;
}

export function AccountForm({
  mode,
  initialAccount,
  submitting,
  errorMessage,
  onSubmit,
  onCancel,
}: AccountFormProps) {
  const initialCurrency = initialAccount?.currency ?? "USD";
  const initialExp =
    initialAccount?.minor_unit_exponent ?? getExponentForCurrency(initialCurrency);

  const [name, setName] = React.useState(initialAccount?.name ?? "");
  const [accountType, setAccountType] = React.useState<AccountType>(
    initialAccount?.account_type ?? "bank",
  );
  const [institutionName, setInstitutionName] = React.useState(
    initialAccount?.institution_name ?? "",
  );
  const [accountNumberOrNickname, setAccountNumberOrNickname] = React.useState("");
  const [currency, setCurrency] = React.useState(initialCurrency);
  const [openingBalance, setOpeningBalance] = React.useState(
    initialAccount
      ? formatMinorInput(initialAccount.opening_balance_minor, initialExp)
      : "0.00",
  );
  const [creditLimit, setCreditLimit] = React.useState(
    initialAccount?.credit_limit_minor != null
      ? formatMinorInput(initialAccount.credit_limit_minor, initialExp)
      : "",
  );
  const [billingCycleDay, setBillingCycleDay] = React.useState(
    initialAccount?.billing_cycle_day != null
      ? String(initialAccount.billing_cycle_day)
      : "",
  );
  const [dueDay, setDueDay] = React.useState(
    initialAccount?.due_day != null ? String(initialAccount.due_day) : "",
  );
  const [color, setColor] = React.useState(initialAccount?.color ?? "#577A62");
  const [description, setDescription] = React.useState(
    initialAccount?.description ?? "",
  );
  const [isDefault, setIsDefault] = React.useState(
    initialAccount?.is_default ?? false,
  );
  const [includeInNetWorth, setIncludeInNetWorth] = React.useState(
    initialAccount?.include_in_net_worth ?? true,
  );
  const [validationError, setValidationError] = React.useState<string | null>(null);

  const exponent = getExponentForCurrency(currency);
  const isCreditCard = accountType === "credit_card";

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setValidationError(null);

    const trimmedName = name.trim();
    if (!trimmedName) {
      setValidationError("Account name is required.");
      return;
    }

    let parsedLimit: number | null = null;
    if (isCreditCard) {
      const limitMinor = parseSignedDecimalToMinorUnits(creditLimit, exponent);
      if (limitMinor == null || limitMinor <= 0) {
        setValidationError("A positive credit limit is required for credit card accounts.");
        return;
      }
      parsedLimit = limitMinor;
    }

    const parsedBillingDay = billingCycleDay.trim()
      ? Number.parseInt(billingCycleDay.trim(), 10)
      : null;
    if (
      parsedBillingDay != null &&
      (!Number.isInteger(parsedBillingDay) || parsedBillingDay < 1 || parsedBillingDay > 31)
    ) {
      setValidationError("Billing cycle day must be between 1 and 31.");
      return;
    }

    const parsedDueDay = dueDay.trim() ? Number.parseInt(dueDay.trim(), 10) : null;
    if (
      parsedDueDay != null &&
      (!Number.isInteger(parsedDueDay) || parsedDueDay < 1 || parsedDueDay > 31)
    ) {
      setValidationError("Due day must be between 1 and 31.");
      return;
    }

    if (mode === "create") {
      const parsedOpening = parseSignedDecimalToMinorUnits(openingBalance, exponent);
      if (parsedOpening == null) {
        setValidationError(
          `Opening balance must be a valid amount with up to ${exponent} decimal places.`,
        );
        return;
      }

      const payload: AccountCreatePayload = {
        name: trimmedName,
        account_type: accountType,
        institution_name: institutionName.trim() || null,
        account_number_or_nickname: accountNumberOrNickname.trim() || null,
        currency,
        opening_balance_minor: parsedOpening,
        credit_limit_minor: isCreditCard ? parsedLimit : null,
        billing_cycle_day: isCreditCard ? parsedBillingDay : null,
        due_day: isCreditCard ? parsedDueDay : null,
        description: description.trim() || null,
        color,
        is_default: isDefault,
        include_in_net_worth: includeInNetWorth,
      };
      await onSubmit(payload);
      return;
    }

    const updatePayload: AccountUpdatePayload = {
      name: trimmedName,
      institution_name: institutionName.trim() || null,
      ...(accountNumberOrNickname.trim()
        ? { account_number_or_nickname: accountNumberOrNickname.trim() }
        : {}),
      ...(isCreditCard
        ? {
            credit_limit_minor: parsedLimit,
            billing_cycle_day: parsedBillingDay,
            due_day: parsedDueDay,
          }
        : {}),
      description: description.trim() || null,
      color,
      is_default: isDefault,
      include_in_net_worth: includeInNetWorth,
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
          label="Account Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Primary Checking"
          required
          maxLength={60}
        />

        <Select
          label="Account Type"
          value={accountType}
          onChange={(e) => setAccountType(e.target.value as AccountType)}
          options={ACCOUNT_TYPE_OPTIONS}
          disabled={mode === "edit"}
          helperText={
            mode === "edit"
              ? "Account type cannot be changed after creation."
              : undefined
          }
        />

        <Input
          label="Institution / Provider"
          value={institutionName}
          onChange={(e) => setInstitutionName(e.target.value)}
          placeholder="e.g. HDFC Bank, Chase, PayPal"
          maxLength={80}
        />

        <Input
          label="Last 4 Digits or Nickname (Optional)"
          value={accountNumberOrNickname}
          onChange={(e) => setAccountNumberOrNickname(e.target.value)}
          placeholder={
            initialAccount?.masked_identifier
              ? `Current: ${initialAccount.masked_identifier}`
              : "e.g. 4821 (stored masked as ****4821)"
          }
          maxLength={32}
          helperText="Only the last 4 characters are retained and masked. Never enter PINs or CVVs."
        />

        <Select
          label="Currency"
          value={currency}
          onChange={(e) => setCurrency(e.target.value)}
          options={CURRENCY_OPTIONS}
          disabled={mode === "edit"}
        />

        <Input
          label={isCreditCard ? "Opening Balance / Initial Charge" : "Opening Balance"}
          value={openingBalance}
          onChange={(e) => setOpeningBalance(e.target.value)}
          placeholder={exponent === 0 ? "0" : "0.00"}
          disabled={mode === "edit"}
          helperText={
            mode === "edit"
              ? "Adjust balances via transactions or transfers."
              : isCreditCard
                ? "Enter 0.00 for a clean card, or a negative amount for an existing balance."
                : "Starting balance when adding this account."
          }
        />
      </div>

      {isCreditCard && (
        <div className="rounded-xl border border-border-subtle bg-surface-muted p-4 space-y-4">
          <div>
            <h3 className="text-small font-semibold text-text-primary">
              Credit Card Billing &amp; Limit
            </h3>
            <p className="text-caption text-text-secondary">
              Tracks outstanding liability and available credit automatically.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <Input
              label="Credit Limit"
              value={creditLimit}
              onChange={(e) => setCreditLimit(e.target.value)}
              placeholder={exponent === 0 ? "50000" : "5000.00"}
              required
            />
            <Input
              label="Billing Cycle Day (1-31)"
              type="number"
              min={1}
              max={31}
              value={billingCycleDay}
              onChange={(e) => setBillingCycleDay(e.target.value)}
              placeholder="e.g. 15"
            />
            <Input
              label="Payment Due Day (1-31)"
              type="number"
              min={1}
              max={31}
              value={dueDay}
              onChange={(e) => setDueDay(e.target.value)}
              placeholder="e.g. 5"
            />
          </div>
        </div>
      )}

      <div className="space-y-2">
        <span className="text-small font-medium text-text-primary">Accent Color</span>
        <div className="flex flex-wrap items-center gap-2.5">
          {COLOR_SWATCHES.map((swatch) => {
            const active = color.toUpperCase() === swatch.toUpperCase();
            return (
              <button
                key={swatch}
                type="button"
                onClick={() => setColor(swatch)}
                aria-label={`Select color ${swatch}`}
                className={`h-8 w-8 rounded-full border-2 transition-transform ${
                  active ? "scale-110 border-text-primary" : "border-transparent"
                }`}
                style={{ backgroundColor: swatch }}
              />
            );
          })}
        </div>
      </div>

      <Textarea
        label="Notes (Optional)"
        value={description}
        onChange={(e) => setDescription(e.target.value)}
        placeholder="Purpose, branch details, or reminders..."
        maxLength={240}
        rows={2}
      />

      <div className="flex flex-col gap-3 rounded-xl border border-border-subtle bg-surface-subtle p-4 sm:flex-row sm:items-center sm:justify-between">
        <Checkbox
          label="Set as default account"
          checked={isDefault}
          onChange={(e) => setIsDefault(e.target.checked)}
        />
        <Checkbox
          label="Include in Net Worth calculations"
          checked={includeInNetWorth}
          onChange={(e) => setIncludeInNetWorth(e.target.checked)}
        />
      </div>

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
              ? "Create Account"
              : "Save Changes"}
        </Button>
      </div>
    </form>
  );
}
