"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  History,
  Paperclip,
  Pencil,
  RotateCcw,
} from "lucide-react";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ConfirmationDialog } from "@/components/feedback/confirmation-dialog";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";
import { formatCompactDate, formatMinorCurrency } from "@/lib/format";
import {
  fetchTransactionDetail,
  reverseTransaction,
} from "@/services/transaction-service";
import type { TransactionDetailResponse } from "@/types/transactions";

export default function TransactionDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();
  const txId = params.id;

  const [detail, setDetail] = React.useState<TransactionDetailResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [reverseOpen, setReverseOpen] = React.useState(false);
  const [reversing, setReversing] = React.useState(false);

  const reload = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchTransactionDetail(txId);
      setDetail(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load transaction.");
    } finally {
      setLoading(false);
    }
  }, [txId]);

  React.useEffect(() => {
    let cancelled = false;
    fetchTransactionDetail(txId)
      .then((res) => {
        if (!cancelled) {
          setDetail(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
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

  const handleConfirmReverse = async () => {
    if (!detail) return;
    setReversing(true);
    try {
      await reverseTransaction(detail.transaction.id, "Reversed from transaction detail");
      pushToast({ title: "Transaction reversed", variant: "success" });
      setReverseOpen(false);
      await reload();
    } catch (err) {
      pushToast({
        title: "Reversal failed",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    } finally {
      setReversing(false);
    }
  };

  const tx = detail?.transaction;

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title={tx ? tx.title : "Transaction Details"}
              description={
                tx
                  ? `${tx.display_kind.toUpperCase()} · ${formatCompactDate(
                      tx.occurred_at,
                    )}`
                  : "Loading transaction record..."
              }
              actions={
                <div className="flex flex-wrap gap-2">
                  <Link href="/transactions">
                    <Button variant="secondary">
                      <ArrowLeft className="mr-2 h-4 w-4" />
                      Back
                    </Button>
                  </Link>
                  {tx && tx.status !== "reversed" && (
                    <Link href={`/transactions/${tx.id}/edit`}>
                      <Button>
                        <Pencil className="mr-2 h-4 w-4" />
                        Edit
                      </Button>
                    </Link>
                  )}
                  {tx && tx.status === "posted" && tx.type !== "transfer" && (
                    <Button variant="danger" onClick={() => setReverseOpen(true)}>
                      <RotateCcw className="mr-2 h-4 w-4" />
                      Reverse
                    </Button>
                  )}
                </div>
              }
            />

            {loading && !detail ? (
              <div className="space-y-4">
                <Skeleton className="h-40 rounded-xl" />
                <Skeleton className="h-56 rounded-xl" />
              </div>
            ) : error ? (
              <ErrorState
                title="Unable to load transaction"
                message={error}
                onRetry={reload}
              />
            ) : detail && tx ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={3}>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption text-text-secondary">Amount</p>
                    <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {formatMinorCurrency(
                        tx.amount_minor,
                        tx.currency,
                        tx.minor_unit_exponent,
                      )}
                    </p>
                    <div className="mt-2 flex gap-2">
                      <Badge variant="accent">{tx.display_kind}</Badge>
                      <Badge variant={tx.status === "reversed" ? "warning" : "income"}>
                        {tx.status}
                      </Badge>
                    </div>
                  </div>

                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs space-y-1.5 text-small">
                    <p className="text-caption text-text-secondary">Account &amp; Category</p>
                    <p className="font-medium text-text-primary">
                      Account: {tx.account_name}
                    </p>
                    {tx.counterparty_account_name && (
                      <p className="text-text-secondary">
                        Counterparty: {tx.counterparty_account_name}
                      </p>
                    )}
                    <p className="text-text-secondary">Category: {tx.category_name}</p>
                    {tx.payment_method && (
                      <p className="text-text-secondary">
                        Method: {tx.payment_method}
                      </p>
                    )}
                  </div>

                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs space-y-1.5 text-small">
                    <p className="text-caption text-text-secondary">Metadata</p>
                    <p className="text-text-secondary">
                      Merchant: {tx.merchant || "—"}
                    </p>
                    <p className="text-text-secondary">
                      Reference: {tx.reference_number || "—"}
                    </p>
                    <p className="text-caption text-text-muted">
                      Created: {formatCompactDate(tx.created_at)} · Updated:{" "}
                      {formatCompactDate(tx.updated_at)}
                    </p>
                  </div>
                </ResponsiveGrid>

                {(tx.description || tx.notes || tx.tags.length > 0) && (
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs space-y-3">
                    {tx.description && (
                      <div>
                        <p className="text-caption font-medium text-text-secondary">
                          Description
                        </p>
                        <p className="mt-1 text-small text-text-primary">
                          {tx.description}
                        </p>
                      </div>
                    )}
                    {tx.notes && (
                      <div>
                        <p className="text-caption font-medium text-text-secondary">
                          Notes
                        </p>
                        <p className="mt-1 text-small text-text-primary">{tx.notes}</p>
                      </div>
                    )}
                    {tx.tags.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {tx.tags.map((t) => (
                          <Badge key={t} variant="neutral">
                            #{t}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {detail.related_transaction && (
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption font-medium text-text-secondary">
                      Related Transaction
                    </p>
                    <div className="mt-2 flex items-center justify-between">
                      <span className="text-small font-medium text-text-primary">
                        {detail.related_transaction.title} (
                        {detail.related_transaction.account_name})
                      </span>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          router.push(`/transactions/${detail.related_transaction?.id}`)
                        }
                      >
                        View Related
                      </Button>
                    </div>
                  </div>
                )}

                <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-body font-semibold text-text-primary">
                      <Paperclip className="h-4 w-4 text-accent-primary" />
                      <span>Attachments ({tx.attachments_count})</span>
                    </div>
                    {tx.type === "expense" && (
                      <Link href={`/expenses/${tx.id}`}>
                        <Button size="sm" variant="secondary">
                          Manage Receipts
                        </Button>
                      </Link>
                    )}
                  </div>
                  {tx.attachments.length === 0 ? (
                    <p className="mt-3 text-small text-text-secondary">
                      No private attachments attached to this transaction.
                    </p>
                  ) : (
                    <div className="mt-3 divide-y divide-border-subtle">
                      {tx.attachments.map((att) => (
                        <div
                          key={att.id}
                          className="flex items-center justify-between py-2 text-small"
                        >
                          <span className="font-medium text-text-primary">
                            {att.filename}
                          </span>
                          <span className="text-caption text-text-muted">
                            {att.content_type} · {Math.round(att.size_bytes / 1024)} KB
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                  <div className="flex items-center gap-2 text-body font-semibold text-text-primary">
                    <History className="h-4 w-4 text-accent-primary" />
                    <span>Audit History</span>
                  </div>
                  {detail.audit_history.length === 0 ? (
                    <p className="mt-3 text-small text-text-secondary">
                      No edits or reversals recorded since creation.
                    </p>
                  ) : (
                    <div className="mt-3 divide-y divide-border-subtle">
                      {detail.audit_history.map((entry) => (
                        <div
                          key={entry.id}
                          className="flex flex-col gap-1 py-2.5 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <div>
                            <p className="text-small font-medium text-text-primary">
                              {entry.summary}
                            </p>
                            <p className="text-caption text-text-muted">{entry.action}</p>
                          </div>
                          <span className="text-caption text-text-secondary">
                            {formatCompactDate(entry.created_at)}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>

        <ConfirmationDialog
          open={reverseOpen}
          onClose={() => setReverseOpen(false)}
          onConfirm={handleConfirmReverse}
          title="Reverse Transaction?"
          description="This marks the transaction as reversed, records an audit entry, and excludes it from posted balances."
          confirmLabel="Reverse"
          variant="danger"
          isLoading={reversing}
        />
      </AppShell>
    </ProtectedRoute>
  );
}
