"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Calendar,
  CalendarClock,
  Eye,
  History,
  Pause,
  Pencil,
  Play,
  Plus,
  SkipForward,
} from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { StatCard } from "@/components/dashboard/stat-card";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { IconButton } from "@/components/ui/icon-button";
import { useToast } from "@/hooks/use-toast";
import {
  formatCompactDate,
  formatMinorCurrency,
  minorToDisplayNumber,
} from "@/lib/format";
import { recurringService } from "@/services/recurring-service";
import {
  AUTOMATION_MODE_LABELS,
  FREQUENCY_LABELS,
  type RecurringDashboardSummary,
  type RecurringRuleItem,
} from "@/types/recurring";

export default function RecurringDashboardPage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [data, setData] = React.useState<RecurringDashboardSummary | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const reload = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await recurringService.getDashboard();
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load recurring schedules.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    let cancelled = false;
    recurringService
      .getDashboard()
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Failed to load recurring schedules.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleTogglePause = async (rule: RecurringRuleItem) => {
    try {
      if (rule.status === "active") {
        await recurringService.pauseRule(rule.id);
        pushToast({ title: "Schedule paused", variant: "success" });
      } else {
        await recurringService.resumeRule(rule.id);
        pushToast({ title: "Schedule resumed", variant: "success" });
      }
      await reload();
    } catch (err) {
      pushToast({
        title: "Action failed",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    }
  };

  const handleSkipNext = async (rule: RecurringRuleItem) => {
    try {
      await recurringService.skipNext(rule.id);
      pushToast({ title: "Next occurrence skipped", variant: "success" });
      await reload();
    } catch (err) {
      pushToast({
        title: "Skip failed",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Recurring &amp; Automation"
              description="Manage recurring income and expenses, automation modes, calendar projections, and execution history."
              actions={
                <div className="flex flex-wrap gap-2">
                  <Link href="/recurring/calendar">
                    <Button variant="secondary">
                      <Calendar className="mr-2 h-4 w-4" />
                      Calendar
                    </Button>
                  </Link>
                  <Link href="/recurring/history">
                    <Button variant="secondary">
                      <History className="mr-2 h-4 w-4" />
                      History
                    </Button>
                  </Link>
                  <Link href="/recurring/create">
                    <Button>
                      <Plus className="mr-2 h-4 w-4" />
                      New Schedule
                    </Button>
                  </Link>
                </div>
              }
            />

            {loading && !data ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={4}>
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                </ResponsiveGrid>
                <Skeleton className="h-64 rounded-xl" />
              </div>
            ) : error ? (
              <ErrorState
                title="Could not load recurring schedules"
                message={error}
                onRetry={reload}
              />
            ) : data ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={4}>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div className="flex items-center justify-between text-caption text-text-secondary">
                      <span>Active Schedules</span>
                      <CalendarClock className="h-4 w-4 text-accent-primary" />
                    </div>
                    <p className="mt-3 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {data.active_count}
                    </p>
                    <p className="mt-1 text-caption text-text-muted">
                      {data.paused_count} paused
                    </p>
                  </div>

                  <StatCard
                    label="Est. 30d Income (Forecast)"
                    value={minorToDisplayNumber(
                      data.upcoming_income_minor,
                      data.minor_unit_exponent,
                    )}
                    currency={data.currency}
                    tone="income"
                    deltaLabel="Estimate · Not confirmed balance"
                  />

                  <StatCard
                    label="Est. 30d Expenses (Forecast)"
                    value={minorToDisplayNumber(
                      data.upcoming_expenses_minor,
                      data.minor_unit_exponent,
                    )}
                    currency={data.currency}
                    tone="expense"
                    deltaLabel="Estimate · Excludes posted"
                  />

                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption text-text-secondary">
                      Due &amp; Failed Queue
                    </p>
                    <p className="mt-3 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {data.due_count} due
                    </p>
                    <p className="mt-1 text-caption text-danger-text">
                      {data.failed_count} failed automations
                    </p>
                  </div>
                </ResponsiveGrid>

                {data.rules.length === 0 ? (
                  <EmptyState
                    title="No recurring schedules yet"
                    description="Set up recurring bills, subscriptions, or salary schedules with reminder, draft, or auto-post automation."
                    action={
                      <Link href="/recurring/create">
                        <Button>New Schedule</Button>
                      </Link>
                    }
                  />
                ) : (
                  <ResponsiveGrid cols={3}>
                    {data.rules.map((rule) => (
                      <div
                        key={rule.id}
                        className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs"
                      >
                        <div>
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h3 className="text-body font-semibold text-text-primary">
                                {rule.title}
                              </h3>
                              <p className="text-caption text-text-secondary">
                                {FREQUENCY_LABELS[rule.frequency]} ·{" "}
                                {rule.category_name} · {rule.account_name}
                              </p>
                            </div>
                            <Badge
                              variant={
                                rule.status === "active"
                                  ? "income"
                                  : rule.status === "paused"
                                    ? "warning"
                                    : "neutral"
                              }
                            >
                              {rule.status}
                            </Badge>
                          </div>

                          <p
                            className={`mt-4 font-mono text-xl font-semibold tabular-nums ${
                              rule.type === "income"
                                ? "text-income"
                                : "text-text-primary"
                            }`}
                          >
                            {rule.type === "income" ? "+" : "-"}
                            {formatMinorCurrency(
                              rule.amount_minor,
                              rule.currency,
                              rule.minor_unit_exponent,
                            )}
                          </p>

                          <div className="mt-2 space-y-1 text-caption text-text-secondary">
                            <p>Next: {formatCompactDate(rule.next_occurrence)}</p>
                            <p>Mode: {AUTOMATION_MODE_LABELS[rule.automation_mode]}</p>
                          </div>
                        </div>

                        <div className="mt-4 flex items-center justify-between border-t border-border-subtle pt-3">
                          <div className="flex items-center gap-1">
                            <IconButton
                              aria-label={`View ${rule.title}`}
                              onClick={() => router.push(`/recurring/${rule.id}`)}
                            >
                              <Eye className="h-4 w-4" />
                            </IconButton>
                            <IconButton
                              aria-label={`Edit ${rule.title}`}
                              onClick={() => router.push(`/recurring/${rule.id}/edit`)}
                            >
                              <Pencil className="h-4 w-4" />
                            </IconButton>
                            {(rule.status === "active" || rule.status === "paused") && (
                              <IconButton
                                aria-label={
                                  rule.status === "active"
                                    ? `Pause ${rule.title}`
                                    : `Resume ${rule.title}`
                                }
                                onClick={() => handleTogglePause(rule)}
                              >
                                {rule.status === "active" ? (
                                  <Pause className="h-4 w-4" />
                                ) : (
                                  <Play className="h-4 w-4" />
                                )}
                              </IconButton>
                            )}
                            {rule.status === "active" && (
                              <IconButton
                                aria-label={`Skip next for ${rule.title}`}
                                onClick={() => handleSkipNext(rule)}
                              >
                                <SkipForward className="h-4 w-4" />
                              </IconButton>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </ResponsiveGrid>
                )}
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
