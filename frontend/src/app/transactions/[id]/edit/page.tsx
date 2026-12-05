"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { parseDecimalToMinorUnits } from "@/components/features/income/income-form";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/hooks/use-toast";
import { fetchAccounts } from "@/services/account-service";
import { fetchManagedCategories } from "@/services/category-service";
import {
  fetchTransactionDetail,
  updateTransaction,
} from "@/services/transaction-service";
import type { AccountItem, ManagedCategoryItem } from "@/types/accounts";
import type { TransactionRecord } from "@/types/transactions";

function formatMinor(minor: number, exp: number): string {
  if (exp === 0) return String(minor);
  const div = 10 ** exp;
  return `${Math.floor(minor / div)}.${String(minor % div).padStart(exp, "0")}`;
}

export default function EditTransactionPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();
  const txId = params.id;

  const [tx, setTx] = React.useState<TransactionRecord | null>(null);
  const [categories, setCategories] = React.useState<ManagedCategoryItem[]>([]);
  const [accounts, setAccounts] = React.useState<AccountItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  const [title, setTitle] = React.useState("");
  const [amount, setAmount] = React.useState("");
  const [occurredAt, setOccurredAt] = React.useState("");
  const [categoryId, setCategoryId] = React.useState("");
  const [accountId, setAccountId] = React.useState("");
  const [merchant, setMerchant] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [tagsInput, setTagsInput] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchTransactionDetail(txId),
      fetchManagedCategories(undefined, false),
      fetchAccounts(false),
    ])
      .then(([detail, cats, accts]) => {
        if (!cancelled) {
          const t = detail.transaction;
          setTx(t);
          setCategories(cats);
          setAccounts(accts);
          setTitle(t.title);
          setAmount(formatMinor(t.amount_minor, t.minor_unit_exponent));
          setOccurredAt(t.occurred_at.slice(0, 16));
          setCategoryId(t.category_id ?? "");
          setAccountId(t.account_id ?? "");
          setMerchant(t.merchant ?? "");
          setNotes(t.notes ?? "");
          setTagsInput(t.tags.join(", "));
          setLoadError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(
            err instanceof Error ? err.message : "Failed to load transaction.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [txId]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!tx) return;
    setSubmitError(null);

    const payload: Record<string, unknown> = {
      title: title.trim(),
      merchant: merchant.trim() || null,
      notes: notes.trim() || null,
      tags: tagsInput
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    };

    if (tx.type !== "transfer") {
      const amountMinor = parseDecimalToMinorUnits(amount, tx.minor_unit_exponent);
      if (amountMinor == null) {
        setSubmitError("Enter a valid positive amount.");
        return;
      }
      payload.amount_minor = amountMinor;
      if (categoryId) payload.category_id = categoryId;
      if (accountId) payload.account_id = accountId;
      if (occurredAt) payload.occurred_at = new Date(occurredAt).toISOString();
    }

    setSubmitting(true);
    try {
      await updateTransaction(tx.id, payload);
      pushToast({ title: "Transaction updated", variant: "success" });
      router.push(`/transactions/${tx.id}`);
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Failed to update transaction.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  const matchingCategories = categories.filter(
    (c) => !tx || tx.type === "transfer" || c.type === tx.type,
  );

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title={tx ? `Edit ${tx.title}` : "Edit Transaction"}
              description="All changes are validated and recorded in the transaction audit trail."
              actions={
                <Link href={`/transactions/${txId}`}>
                  <Button variant="secondary">
                    <ArrowLeft className="mr-2 h-4 w-4" />
                    Back
                  </Button>
                </Link>
              }
            />

            {loading ? (
              <Skeleton className="h-80 rounded-xl" />
            ) : loadError ? (
              <ErrorState
                title="Could not load transaction"
                message={loadError}
                onRetry={() => window.location.reload()}
              />
            ) : tx ? (
              <form
                onSubmit={handleSubmit}
                className="space-y-5 rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs"
              >
                {submitError && (
                  <div
                    role="alert"
                    className="rounded-lg border border-danger-border bg-danger-soft px-4 py-3 text-small text-danger-text"
                  >
                    {submitError}
                  </div>
                )}

                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <Input
                    label="Title"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    required
                    maxLength={120}
                  />
                  <Input
                    label={`Amount (${tx.currency})`}
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    disabled={tx.type === "transfer"}
                  />
                  <Input
                    label="Occurred At"
                    type="datetime-local"
                    value={occurredAt}
                    onChange={(e) => setOccurredAt(e.target.value)}
                    disabled={tx.type === "transfer"}
                  />
                  <Input
                    label="Merchant"
                    value={merchant}
                    onChange={(e) => setMerchant(e.target.value)}
                    maxLength={80}
                  />
                  {tx.type !== "transfer" && (
                    <>
                      <Select
                        label="Category"
                        value={categoryId}
                        onChange={(e) => setCategoryId(e.target.value)}
                        options={matchingCategories.map((c) => ({
                          label: c.name,
                          value: c.id,
                        }))}
                      />
                      <Select
                        label="Account"
                        value={accountId}
                        onChange={(e) => setAccountId(e.target.value)}
                        options={accounts.map((a) => ({
                          label: a.name,
                          value: a.id,
                        }))}
                      />
                    </>
                  )}
                </div>

                <Input
                  label="Tags (comma-separated)"
                  value={tagsInput}
                  onChange={(e) => setTagsInput(e.target.value)}
                  placeholder="e.g. groceries, recurring"
                />

                <Textarea
                  label="Notes"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  maxLength={600}
                  rows={3}
                />

                <div className="flex justify-end gap-3 border-t border-border-subtle pt-4">
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => router.push(`/transactions/${tx.id}`)}
                    disabled={submitting}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" disabled={submitting}>
                    {submitting ? "Saving..." : "Save Changes"}
                  </Button>
                </div>
              </form>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
