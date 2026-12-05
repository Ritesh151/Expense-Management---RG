"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Pause,
  Pencil,
  Play,
  SkipForward,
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
import { recurringService } from "@/services/recurring-service";
import {
  AUTOMATION_MODE_LABELS,
  FREQUENCY_LABELS,
  type RecurringOccurrenceItem,
  type RecurringRuleItem,
} from "@/types/recurring";

export default function RecurringDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();
  const recurringId = params.id;

  const [rule, setRule] = React.useState<RecurringRuleItem | null>(null);
  const [history, setHistory] = React.useState<RecurringOccurrenceItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [cancelOpen, setCancelOpen] = React.useState(false);
  const [cancelling, setCancelling] = React.useState(false);

  const reload = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [r, h] = await Promise.all([
        recurringService.getRule(recurringId),
        recurringService.getRuleHistory(recurringId),
      ]);
      setRule(r);
      setHistory(h);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load schedule.");
    } finally {
      setLoading(false);
    }
  }, [recurringId]);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      recurringService.getRule(recurringId),
      recurringService.getRuleHistory(recurringId),
    ])
      .then(([r, h]) => {
        if (!cancelled) {
          setRule(r);
          setHistory(h);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load schedule.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [recurringId]);

  const handleConfirmCancel = async () => {
    if (!rule) return;
    setCancelling(true);
    try {
      await recurringService.cancelRule(rule.id);
      pushToast({ title: "Recurring schedule cancelled", variant: "success" });
      router.push("/recurring");
    } catch (err) {
      pushToast({
        title: "Cancel failed",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    } finally {
      setCancelling(false);
      setCancelOpen(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title={rule ? rule.title : "Schedule Details"}
              description={
                rule
                  ? `${FREQUENCY_LABELS[rule.frequency]} · ${AUTOMATION_MODE_LABELS[rule.automation_mode]}`
                  : "Loading recurring schedule..."
              }
              actions={
                <div className="flex flex-wrap gap-2">
                  <Link href="/recurring">
                    <Button variant="secondary">
                      <ArrowLeft className="mr-2 h-4 w-4" />
                      Back
                    </Button>
                  </Link>
                  {rule && (
                    <Link href={`/recurring/${rule.id}/edit`}>
                      <Button>
                        <Pencil className="mr-2 h-4 w-4" />
                        Edit Future
                      </Button>
                    </Link>
                  )}
                </div>
              }
            />

            {loading && !rule ? (
              <Skeleton className="h-72 rounded-xl" />
            ) : error ? (
              <ErrorState
                title="Unable to load schedule"
                message={error}
                onRetry={reload}
              />
            ) : rule ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={3}>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption text-text-secondary">Amount</p>
                    <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {formatMinorCurrency(
                        rule.amount_minor,
                        rule.currency,
                        rule.minor_unit_exponent,
                      )}
                    </p>
                    <p className="mt-1 text-caption text-text-muted">
                      {rule.category_name} · {rule.account_name}
                    </p>
                  </div>

                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs space-y-1.5 text-small">
                    <p className="text-caption text-text-secondary">Schedule</p>
                    <p className="text-text-primary">
                      Next: {formatCompactDate(rule.next_occurrence)}
                    </p>
                    <p className="text-text-secondary">Timezone: {rule.timezone}</p>
                    <p className="text-text-secondary">
                      Executed: {rule.generated_count} times
                    </p>
                  </div>

                  <div className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div className="flex items-center justify-between">
                      <span className="text-caption text-text-secondary">Controls</span>
                      <Badge variant={rule.status === "active" ? "income" : "warning"}>
                        {rule.status}
                      </Badge>
                    </div>
                    <div className="mt-4 flex flex-wrap gap-2">
                      {(rule.status === "active" || rule.status === "paused") && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={async () => {
                            if (rule.status === "active") {
                              await recurringService.pauseRule(rule.id);
                            } else {
                              await recurringService.resumeRule(rule.id);
                            }
                            await reload();
                          }}
                        >
                          {rule.status === "active" ? (
                            <>
                              <Pause className="mr-1.5 h-3.5 w-3.5" />
                              Pause
                            </>
                          ) : (
                            <>
                              <Play className="mr-1.5 h-3.5 w-3.5" />
                              Resume
                            </>
                          )}
                        </Button>
                      )}
                      {rule.status === "active" && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={async () => {
                            await recurringService.skipNext(rule.id);
                            await reload();
                          }}
                        >
                          <SkipForward className="mr-1.5 h-3.5 w-3.5" />
                          Skip Next
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() => setCancelOpen(true)}
                      >
                        <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                        Cancel
                      </Button>
                    </div>
                  </div>
                </ResponsiveGrid>

                <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                  <h2 className="text-body font-semibold text-text-primary">
                    Execution History ({history.length})
                  </h2>
                  {history.length === 0 ? (
                    <p className="py-8 text-center text-small text-text-secondary">
                      No occurrences executed yet.
                    </p>
                  ) : (
                    <div className="mt-4 divide-y divide-border-subtle">
                      {history.map((occ) => (
                        <div
                          key={occ.id}
                          className="flex flex-wrap items-center justify-between gap-3 py-3 text-small"
                        >
                          <div>
                            <p className="font-medium text-text-primary">
                              {formatCompactDate(occ.scheduled_for_utc)}
                            </p>
                            <p className="text-caption text-text-secondary">
                              Mode: {AUTOMATION_MODE_LABELS[occ.automation_mode]}
                              {occ.error_message ? ` · Error: ${occ.error_message}` : ""}
                            </p>
                          </div>
                          <div className="flex items-center gap-3">
                            {occ.transaction_id && (
                              <Link
                                href={`/transactions/${occ.transaction_id}`}
                                className="text-caption font-medium text-accent-primary hover:underline"
                              >
                                View Transaction
                              </Link>
                            )}
                            <Badge
                              variant={
                                occ.status === "posted"
                                  ? "income"
                                  : occ.status === "failed"
                                    ? "expense"
                                    : "warning"
                              }
                            >
                              {occ.status}
                            </Badge>
                          </div>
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
          open={cancelOpen}
          onClose={() => setCancelOpen(false)}
          onConfirm={handleConfirmCancel}
          title="Cancel Recurring Schedule?"
          description="Stops all future automated executions. Already posted historical transactions are preserved."
          confirmLabel="Cancel Schedule"
          variant="danger"
          isLoading={cancelling}
        />
      </AppShell>
    </ProtectedRoute>
  );
}
