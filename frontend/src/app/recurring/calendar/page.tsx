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
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatCompactDate, formatMinorCurrency } from "@/lib/format";
import { recurringService } from "@/services/recurring-service";
import type {
  RecurringCalendarResponse,
  RecurringForecastResponse,
} from "@/types/recurring";

export default function RecurringCalendarPage() {
  const [viewMode, setViewMode] = React.useState<"month" | "week">("month");
  const [startDate, setStartDate] = React.useState(() => {
    const now = new Date();
    return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1))
      .toISOString()
      .slice(0, 10);
  });
  const [endDate, setEndDate] = React.useState(() => {
    const now = new Date();
    return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 0))
      .toISOString()
      .slice(0, 10);
  });

  const [cal, setCal] = React.useState<RecurringCalendarResponse | null>(null);
  const [forecast, setForecast] = React.useState<RecurringForecastResponse | null>(
    null,
  );
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      recurringService.getCalendar(startDate, endDate),
      recurringService.getForecast(viewMode === "week" ? 7 : 30),
    ])
      .then(([c, f]) => {
        if (!cancelled) {
          setCal(c);
          setForecast(f);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load calendar.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [startDate, endDate, viewMode]);

  const applyViewMode = (mode: "month" | "week") => {
    setViewMode(mode);
    const now = new Date();
    if (mode === "week") {
      const s = now.toISOString().slice(0, 10);
      const e = new Date(now.getTime() + 6 * 86400000).toISOString().slice(0, 10);
      setStartDate(s);
      setEndDate(e);
    } else {
      const s = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1))
        .toISOString()
        .slice(0, 10);
      const e = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 0))
        .toISOString()
        .slice(0, 10);
      setStartDate(s);
      setEndDate(e);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Recurring Calendar &amp; Forecast"
              description="Projected schedules (estimates) alongside posted, due, pending, and failed occurrences."
              actions={
                <Link href="/recurring">
                  <Button variant="secondary">
                    <ArrowLeft className="mr-2 h-4 w-4" />
                    Back
                  </Button>
                </Link>
              }
            />

            <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant={viewMode === "month" ? "primary" : "secondary"}
                  onClick={() => applyViewMode("month")}
                >
                  Monthly View
                </Button>
                <Button
                  size="sm"
                  variant={viewMode === "week" ? "primary" : "secondary"}
                  onClick={() => applyViewMode("week")}
                >
                  Weekly View
                </Button>
              </div>
              <div className="flex flex-wrap gap-3">
                <Input
                  label="From"
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                />
                <Input
                  label="To"
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                />
              </div>
            </div>

            {forecast && (
              <ResponsiveGrid cols={3} className="mb-6">
                <div className="rounded-xl border border-border-subtle bg-surface-card p-4 shadow-xs">
                  <p className="text-caption text-text-secondary">
                    Est. Income ({forecast.horizon_days}d)
                  </p>
                  <p className="mt-1 font-mono text-xl font-semibold tabular-nums text-income">
                    +
                    {formatMinorCurrency(
                      forecast.expected_income_minor,
                      forecast.currency,
                      forecast.minor_unit_exponent,
                    )}
                  </p>
                </div>
                <div className="rounded-xl border border-border-subtle bg-surface-card p-4 shadow-xs">
                  <p className="text-caption text-text-secondary">
                    Est. Expenses ({forecast.horizon_days}d)
                  </p>
                  <p className="mt-1 font-mono text-xl font-semibold tabular-nums text-text-primary">
                    -
                    {formatMinorCurrency(
                      forecast.expected_expenses_minor,
                      forecast.currency,
                      forecast.minor_unit_exponent,
                    )}
                  </p>
                </div>
                <div className="rounded-xl border border-border-subtle bg-surface-card p-4 shadow-xs">
                  <p className="text-caption text-text-secondary">
                    Est. Net Cash Flow (Estimate)
                  </p>
                  <p className="mt-1 font-mono text-xl font-semibold tabular-nums text-text-primary">
                    {formatMinorCurrency(
                      forecast.expected_net_cash_flow_minor,
                      forecast.currency,
                      forecast.minor_unit_exponent,
                    )}
                  </p>
                </div>
              </ResponsiveGrid>
            )}

            {loading && !cal ? (
              <Skeleton className="h-72 rounded-xl" />
            ) : error ? (
              <ErrorState
                title="Could not load calendar"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : cal ? (
              <div className="overflow-hidden rounded-xl border border-border-subtle bg-surface-card shadow-xs">
                {cal.items.length === 0 ? (
                  <p className="py-10 text-center text-small text-text-secondary">
                    No scheduled or recorded occurrences in this date window.
                  </p>
                ) : (
                  <div className="divide-y divide-border-subtle">
                    {cal.items.map((item) => (
                      <div
                        key={item.id}
                        className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5"
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <Link
                              href={`/recurring/${item.recurring_id}`}
                              className="text-small font-semibold text-text-primary hover:text-accent-primary"
                            >
                              {item.title}
                            </Link>
                            <Badge variant={item.is_forecast ? "info" : "income"}>
                              {item.is_forecast ? "Forecast (Estimate)" : item.status}
                            </Badge>
                          </div>
                          <p className="text-caption text-text-secondary">
                            {formatCompactDate(item.scheduled_for_utc)} · {item.type}
                          </p>
                        </div>
                        <span
                          className={`font-mono text-small font-semibold tabular-nums ${
                            item.type === "income" ? "text-income" : "text-text-primary"
                          }`}
                        >
                          {item.type === "income" ? "+" : "-"}
                          {formatMinorCurrency(
                            item.amount_minor,
                            item.currency,
                            item.minor_unit_exponent,
                          )}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
