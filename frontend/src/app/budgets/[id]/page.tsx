"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Archive,
  ArrowLeft,
  Bell,
  Copy,
  Pencil,
  Trash2,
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
  deleteOrArchiveBudget,
  duplicateBudget,
  fetchBudgetSummary,
  updateBudget,
} from "@/services/budget-service";
import { BUDGET_TYPE_LABELS, type BudgetSummaryResponse } from "@/types/budgets";

export default function BudgetDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();
  const budgetId = params.id;

  const [summary, setSummary] = React.useState<BudgetSummaryResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = React.useState(false);
  const [deleting, setDeleting] = React.useState(false);
  const [duplicating, setDuplicating] = React.useState(false);

  const reloadSummary = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchBudgetSummary(budgetId);
      setSummary(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load budget.");
    } finally {
      setLoading(false);
    }
  }, [budgetId]);

  React.useEffect(() => {
    let cancelled = false;
    fetchBudgetSummary(budgetId)
      .then((res) => {
        if (!cancelled) {
          setSummary(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load budget.");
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
  }, [budgetId]);

  const handleToggleArchive = async () => {
    if (!summary) return;
    const targetStatus =
      summary.budget.status === "archived" ? "active" : "archived";
    try {
      await updateBudget(summary.budget.id, { status: targetStatus });
      pushToast({
        title:
          targetStatus === "archived" ? "Budget archived" : "Budget restored",
        variant: "success",
      });
      await reloadSummary();
    } catch (err) {
      pushToast({
        title: "Update failed",
        description: err instanceof Error ? err.message : "Could not update status.",
        variant: "error",
      });
    }
  };

  const handleDuplicate = async () => {
    if (!summary) return;
    setDuplicating(true);
    try {
      const created = await duplicateBudget(summary.budget.id, {
        apply_rollover: summary.budget.rollover_policy !== "none",
      });
      pushToast({
        title: "Budget duplicated",
        description: `${created.name} created for next period.`,
        variant: "success",
      });
      router.push(`/budgets/${created.id}`);
    } catch (err) {
      pushToast({
        title: "Duplicate failed",
        description: err instanceof Error ? err.message : "Could not duplicate.",
        variant: "error",
      });
    } finally {
      setDuplicating(false);
    }
  };

  const handleDeleteOrArchive = async () => {
    if (!summary) return;
    setDeleting(true);
    try {
      const msg = await deleteOrArchiveBudget(summary.budget.id);
      pushToast({ title: "Budget updated", description: msg, variant: "success" });
      router.push("/budgets");
    } catch (err) {
      pushToast({
        title: "Action failed",
        description: err instanceof Error ? err.message : "Could not delete budget.",
        variant: "error",
      });
    } finally {
      setDeleting(false);
      setDeleteOpen(false);
    }
  };

  const budget = summary?.budget;

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title={budget ? budget.name : "Budget Details"}
              description={
                budget
                  ? `${BUDGET_TYPE_LABELS[budget.budget_type]} · ${formatCompactDate(
                      budget.start_date,
                    )} – ${formatCompactDate(budget.end_date)} (${budget.timezone})`
                  : "Loading budget tracking summary..."
              }
              actions={
                <div className="flex flex-wrap items-center gap-2">
                  <Link href="/budgets">
                    <Button variant="secondary">
                      <ArrowLeft className="mr-2 h-4 w-4" />
                      Back
                    </Button>
                  </Link>
                  {budget && (
                    <>
                      <Button
                        variant="secondary"
                        onClick={handleDuplicate}
                        disabled={duplicating}
                      >
                        <Copy className="mr-2 h-4 w-4" />
                        Duplicate
                      </Button>
                      <Link href={`/budgets/${budget.id}/edit`}>
                        <Button>
                          <Pencil className="mr-2 h-4 w-4" />
                          Edit
                        </Button>
                      </Link>
                    </>
                  )}
                </div>
              }
            />

            {loading && !summary ? (
              <div className="space-y-4">
                <Skeleton className="h-36 rounded-xl" />
                <Skeleton className="h-64 rounded-xl" />
              </div>
            ) : error ? (
              <ErrorState
                title="Unable to load budget"
                message={error}
                onRetry={reloadSummary}
              />
            ) : summary && budget ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={3}>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption text-text-secondary">Effective Limit</p>
                    <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {formatMinorCurrency(
                        budget.effective_limit_minor,
                        budget.currency,
                        budget.minor_unit_exponent,
                      )}
                    </p>
                    {budget.rollover_amount_minor !== 0 && (
                      <p className="mt-1 text-caption text-text-muted">
                        Includes rollover:{" "}
                        {formatMinorCurrency(
                          budget.rollover_amount_minor,
                          budget.currency,
                          budget.minor_unit_exponent,
                        )}
                      </p>
                    )}
                  </div>

                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption text-text-secondary">
                      Net Eligible Spending
                    </p>
                    <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {formatMinorCurrency(
                        budget.spent_minor,
                        budget.currency,
                        budget.minor_unit_exponent,
                      )}
                    </p>
                    <p className="mt-1 text-caption text-text-muted">
                      Utilization: {budget.utilization_pct.toFixed(1)}%
                    </p>
                  </div>

                  <div className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div>
                      <p className="text-caption text-text-secondary">
                        {budget.remaining_minor < 0 ? "Overspent By" : "Remaining"}
                      </p>
                      <p
                        className={`mt-2 font-mono text-2xl font-semibold tabular-nums ${
                          budget.remaining_minor < 0
                            ? "text-danger-text"
                            : "text-text-primary"
                        }`}
                      >
                        {formatMinorCurrency(
                          Math.abs(budget.remaining_minor),
                          budget.currency,
                          budget.minor_unit_exponent,
                        )}
                      </p>
                    </div>
                    <div className="mt-4 flex flex-wrap gap-2">
                      <Button variant="secondary" size="sm" onClick={handleToggleArchive}>
                        <Archive className="mr-1.5 h-3.5 w-3.5" />
                        {budget.status === "archived" ? "Restore" : "Archive"}
                      </Button>
                      <Button
                        variant="danger"
                        size="sm"
                        onClick={() => setDeleteOpen(true)}
                      >
                        <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                        Delete
                      </Button>
                    </div>
                  </div>
                </ResponsiveGrid>

                {summary.alerts.length > 0 && (
                  <section className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div className="flex items-center gap-2 text-body font-semibold text-text-primary">
                      <Bell className="h-4 w-4 text-accent-primary" />
                      <span>Alert History</span>
                    </div>
                    <div className="mt-3 divide-y divide-border-subtle">
                      {summary.alerts.map((alert) => (
                        <div
                          key={alert.id}
                          className="flex flex-wrap items-center justify-between gap-2 py-2.5"
                        >
                          <div className="flex items-center gap-2">
                            <Badge
                              variant={
                                alert.alert_type === "exceeded" ? "expense" : "warning"
                              }
                            >
                              {alert.threshold_pct > 0
                                ? `${alert.threshold_pct}%`
                                : "Completed"}
                            </Badge>
                            <span className="text-small text-text-primary">
                              {alert.message}
                            </span>
                          </div>
                          <span className="text-caption text-text-muted">
                            {formatCompactDate(alert.created_at)} · {alert.delivery_status}
                          </span>
                        </div>
                      ))}
                    </div>
                  </section>
                )}

                <section className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                  <h2 className="text-h3 font-semibold text-text-primary">
                    Eligible Posted Transactions ({summary.eligible_transactions.length})
                  </h2>
                  <p className="mt-0.5 text-caption text-text-secondary">
                    Transfers, pending/scheduled entries, and excluded items are
                    automatically omitted. Refunds reduce net spending.
                  </p>

                  {summary.eligible_transactions.length === 0 ? (
                    <p className="py-8 text-center text-small text-text-secondary">
                      No eligible posted transactions fall within this budget window yet.
                    </p>
                  ) : (
                    <div className="mt-4 divide-y divide-border-subtle">
                      {summary.eligible_transactions.map((tx) => (
                        <div
                          key={tx.id}
                          className="flex items-center justify-between gap-4 py-3"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="text-small font-medium text-text-primary">
                                {tx.title}
                              </span>
                              {tx.is_refund && <Badge variant="income">Refund</Badge>}
                            </div>
                            <p className="text-caption text-text-secondary">
                              {formatCompactDate(tx.occurred_at)} · {tx.category_name} ·{" "}
                              {tx.account_name}
                            </p>
                          </div>
                          <span
                            className={`font-mono text-small font-semibold tabular-nums ${
                              tx.is_refund ? "text-income" : "text-text-primary"
                            }`}
                          >
                            {tx.is_refund ? "-" : ""}
                            {formatMinorCurrency(
                              tx.amount_minor,
                              tx.currency,
                              tx.minor_unit_exponent,
                            )}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>

        <ConfirmationDialog
          open={deleteOpen}
          onClose={() => setDeleteOpen(false)}
          onConfirm={handleDeleteOrArchive}
          title="Delete or Archive Budget?"
          description="Budgets with spending or alert history are archived to preserve your audit trail. Unused budgets are deleted."
          confirmLabel="Continue"
          variant="danger"
          isLoading={deleting}
        />
      </AppShell>
    </ProtectedRoute>
  );
}
