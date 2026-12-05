"use client";

import * as React from "react";
import { AnalyticsControls } from "@/components/features/analytics/analytics-controls";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { formatMinorCurrency } from "@/lib/format";
import { analyticsService } from "@/services/analytics-service";
import type {
  AnalyticsDatePreset,
  CategoriesAnalyticsResponse,
} from "@/types/analytics";

export default function CategoryAnalyticsPage() {
  const [preset, setPreset] = React.useState<AnalyticsDatePreset>("this_month");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [currency, setCurrency] = React.useState("");
  const [data, setData] = React.useState<CategoriesAnalyticsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (preset === "custom" && (!startDate || !endDate)) return;
    let cancelled = false;
    analyticsService
      .getCategories({
        preset,
        start_date: preset === "custom" ? startDate : undefined,
        end_date: preset === "custom" ? endDate : undefined,
        currency: currency || undefined,
      })
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load category analytics.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [preset, startDate, endDate, currency]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Category Analytics"
              description="Income and expense category totals, transaction counts, averages, and prior-period changes."
            />
            <AnalyticsControls
              preset={preset}
              onPresetChange={setPreset}
              startDate={startDate}
              endDate={endDate}
              onStartDateChange={setStartDate}
              onEndDateChange={setEndDate}
              currency={currency}
              onCurrencyChange={setCurrency}
              currenciesPresent={data?.period.currencies_present}
            />

            {loading && !data ? (
              <Skeleton className="h-80 rounded-xl" />
            ) : error ? (
              <ErrorState
                title="Could not load category analytics"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : data ? (
              <ResponsiveGrid cols={2}>
                {(
                  [
                    { title: "Expense Categories", items: data.expense_categories },
                    { title: "Income Categories", items: data.income_categories },
                  ] as const
                ).map((section) => (
                  <div
                    key={section.title}
                    className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs"
                  >
                    <h2 className="text-body font-semibold text-text-primary">
                      {section.title}
                    </h2>
                    {section.items.length === 0 ? (
                      <p className="py-8 text-center text-small text-text-secondary">
                        No records in this period.
                      </p>
                    ) : (
                      <div className="mt-4 divide-y divide-border-subtle">
                        {section.items.map((cat) => (
                          <div
                            key={cat.category_id ?? cat.category_name}
                            className="flex items-center justify-between gap-3 py-3"
                          >
                            <div className="flex items-center gap-2.5">
                              <span
                                className="h-3 w-3 rounded-full"
                                style={{ backgroundColor: cat.color }}
                              />
                              <div>
                                <div className="flex items-center gap-2">
                                  <span className="text-small font-medium text-text-primary">
                                    {cat.category_name}
                                  </span>
                                  {cat.is_archived && (
                                    <Badge variant="warning">Archived</Badge>
                                  )}
                                </div>
                                <p className="text-caption text-text-secondary">
                                  {cat.transaction_count} tx · Avg{" "}
                                  {formatMinorCurrency(
                                    cat.average_amount_minor,
                                    data.period.currency,
                                    data.period.minor_unit_exponent,
                                  )}{" "}
                                  · {cat.percent_of_total.toFixed(1)}%
                                </p>
                              </div>
                            </div>
                            <div className="text-right font-mono tabular-nums">
                              <p className="text-small font-semibold text-text-primary">
                                {formatMinorCurrency(
                                  cat.amount_minor,
                                  data.period.currency,
                                  data.period.minor_unit_exponent,
                                )}
                              </p>
                              <p className="text-caption text-text-muted">
                                {cat.change_pct != null
                                  ? `${cat.change_pct >= 0 ? "+" : ""}${cat.change_pct.toFixed(1)}%`
                                  : "No prior"}
                              </p>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </ResponsiveGrid>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
