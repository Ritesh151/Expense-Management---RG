"use client";

import * as React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { FinancialChartCard } from "@/components/charts/financial-chart-card";
import { StatCard } from "@/components/dashboard/stat-card";
import { AnalyticsControls } from "@/components/features/analytics/analytics-controls";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { formatCompactDate, formatMinorCurrency, minorToDisplayNumber } from "@/lib/format";
import { analyticsService } from "@/services/analytics-service";
import type {
  AnalyticsDatePreset,
  ExpenseAnalyticsResponse,
} from "@/types/analytics";

export default function ExpenseAnalyticsPage() {
  const [preset, setPreset] = React.useState<AnalyticsDatePreset>("last_6_months");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [currency, setCurrency] = React.useState("");
  const [data, setData] = React.useState<ExpenseAnalyticsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (preset === "custom" && (!startDate || !endDate)) return;
    let cancelled = false;
    analyticsService
      .getExpenses({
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
            err instanceof Error ? err.message : "Failed to load expense analytics.",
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

  const seriesData = React.useMemo(() => {
    if (!data) return [];
    const exp = data.period.minor_unit_exponent;
    return data.series.map((s) => ({
      bucket: s.bucket,
      Expenses: minorToDisplayNumber(s.expense_minor, exp),
    }));
  }, [data]);

  const catData = React.useMemo(() => {
    if (!data) return [];
    const exp = data.period.minor_unit_exponent;
    return data.by_category.map((c) => ({
      name: c.category_name,
      value: minorToDisplayNumber(c.amount_minor, exp),
      color: c.color,
    }));
  }, [data]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Expense Analytics"
              description="Category spending, payment methods, top merchants, and largest expenses."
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
                title="Could not load expense analytics"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : data ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={3}>
                  <StatCard
                    label="Total Net Expenses"
                    value={minorToDisplayNumber(
                      data.total_expenses_minor,
                      data.period.minor_unit_exponent,
                    )}
                    currency={data.period.currency}
                    tone="expense"
                  />
                  <StatCard
                    label="Average Daily Spending"
                    value={minorToDisplayNumber(
                      data.average_daily_minor,
                      data.period.minor_unit_exponent,
                    )}
                    currency={data.period.currency}
                    tone="accent"
                  />
                  <StatCard
                    label="Average Monthly Spending"
                    value={minorToDisplayNumber(
                      data.average_monthly_minor,
                      data.period.minor_unit_exponent,
                    )}
                    currency={data.period.currency}
                    tone="default"
                  />
                </ResponsiveGrid>

                <ResponsiveGrid cols={2}>
                  <FinancialChartCard
                    title="Monthly Spending"
                    subtitle={`${data.period.start_date} – ${data.period.end_date}`}
                    srSummary="Monthly expense bar chart."
                  >
                    <div className="h-72 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={seriesData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#EAE8E1" />
                          <XAxis dataKey="bucket" tick={{ fill: "#777970", fontSize: 12 }} />
                          <YAxis tick={{ fill: "#777970", fontSize: 12 }} />
                          <Tooltip />
                          <Bar dataKey="Expenses" fill="#B45309" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </FinancialChartCard>

                  <FinancialChartCard
                    title="Category Distribution"
                    subtitle="Highest-spending expense categories"
                    srSummary="Expense category distribution donut chart."
                  >
                    <div className="h-72 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={catData}
                            dataKey="value"
                            nameKey="name"
                            cx="50%"
                            cy="50%"
                            innerRadius={56}
                            outerRadius={92}
                          >
                            {catData.map((entry, idx) => (
                              <Cell key={`${entry.name}-${idx}`} fill={entry.color} />
                            ))}
                          </Pie>
                          <Tooltip />
                          <Legend />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                  </FinancialChartCard>
                </ResponsiveGrid>

                <ResponsiveGrid cols={2}>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <h2 className="text-body font-semibold text-text-primary">
                      Top Merchants &amp; Payment Methods
                    </h2>
                    <div className="mt-4 space-y-4">
                      <div>
                        <p className="text-caption font-medium text-text-secondary">
                          Payment Methods
                        </p>
                        <div className="mt-2 divide-y divide-border-subtle">
                          {data.by_payment_method.map((pm) => (
                            <div
                              key={pm.method}
                              className="flex justify-between py-2 text-small"
                            >
                              <span className="capitalize text-text-primary">
                                {pm.method.replace("_", " ")}
                              </span>
                              <span className="font-mono tabular-nums text-text-secondary">
                                {formatMinorCurrency(
                                  pm.amount_minor,
                                  data.period.currency,
                                  data.period.minor_unit_exponent,
                                )}{" "}
                                ({pm.percent_of_total.toFixed(1)}%)
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>

                      {data.by_merchant.length > 0 && (
                        <div>
                          <p className="text-caption font-medium text-text-secondary">
                            Top Merchants
                          </p>
                          <div className="mt-2 divide-y divide-border-subtle">
                            {data.by_merchant.map((m) => (
                              <div
                                key={m.merchant}
                                className="flex justify-between py-2 text-small"
                              >
                                <span className="text-text-primary">{m.merchant}</span>
                                <span className="font-mono tabular-nums text-text-secondary">
                                  {formatMinorCurrency(
                                    m.amount_minor,
                                    data.period.currency,
                                    data.period.minor_unit_exponent,
                                  )}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <h2 className="text-body font-semibold text-text-primary">
                      Largest Expenses
                    </h2>
                    <div className="mt-4 divide-y divide-border-subtle">
                      {data.largest_expenses.map((row) => (
                        <div
                          key={row.id}
                          className="flex items-center justify-between py-2.5 text-small"
                        >
                          <div>
                            <p className="font-medium text-text-primary">{row.title}</p>
                            <p className="text-caption text-text-secondary">
                              {formatCompactDate(row.occurred_at)} · {row.category_name}
                            </p>
                          </div>
                          <span className="font-mono font-semibold tabular-nums text-text-primary">
                            {formatMinorCurrency(
                              row.amount_minor,
                              data.period.currency,
                              data.period.minor_unit_exponent,
                            )}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </ResponsiveGrid>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
