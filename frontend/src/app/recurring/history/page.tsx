"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatCompactDate, formatMinorCurrency } from "@/lib/format";
import { recurringService } from "@/services/recurring-service";
import {
  AUTOMATION_MODE_LABELS,
  type RecurringOccurrenceItem,
} from "@/types/recurring";

export default function RecurringHistoryPage() {
  const [items, setItems] = React.useState<RecurringOccurrenceItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    recurringService
      .getAllOccurrences()
      .then((res) => {
        if (!cancelled) {
          setItems(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load history.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Automation Execution History"
              description="Complete log of scheduled, due, pending, posted, skipped, and failed occurrences."
              actions={
                <Link href="/recurring">
                  <Button variant="secondary">
                    <ArrowLeft className="mr-2 h-4 w-4" />
                    Back
                  </Button>
                </Link>
              }
            />

            {loading ? (
              <Skeleton className="h-72 rounded-xl" />
            ) : error ? (
              <ErrorState
                title="Could not load execution history"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : items.length === 0 ? (
              <div className="rounded-xl border border-border-subtle bg-surface-card p-10 text-center text-small text-text-secondary">
                No recurring occurrences have been executed yet.
              </div>
            ) : (
              <div className="overflow-hidden rounded-xl border border-border-subtle bg-surface-card shadow-xs">
                <div className="divide-y divide-border-subtle">
                  {items.map((occ) => (
                    <div
                      key={occ.id}
                      className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5"
                    >
                      <div>
                        <Link
                          href={`/recurring/${occ.recurring_id}`}
                          className="text-small font-semibold text-text-primary hover:text-accent-primary"
                        >
                          {occ.title}
                        </Link>
                        <p className="text-caption text-text-secondary">
                          {formatCompactDate(occ.scheduled_for_utc)} ·{" "}
                          {AUTOMATION_MODE_LABELS[occ.automation_mode]}
                          {occ.error_message ? ` · Error: ${occ.error_message}` : ""}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="font-mono text-small font-semibold tabular-nums text-text-primary">
                          {formatMinorCurrency(
                            occ.amount_minor,
                            occ.currency,
                            occ.minor_unit_exponent,
                          )}
                        </span>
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
              </div>
            )}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
