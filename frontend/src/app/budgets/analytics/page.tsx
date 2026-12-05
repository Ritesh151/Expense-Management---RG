"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft, Lightbulb, Plus } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { FinancialChartCard } from "@/components/charts/financial-chart-card";
import { EmptyState } from "@/components/dashboard/empty-state";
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
import { formatMinorCurrency, minorToDisplayNumber } from "@/lib/format";
import { fetchBudgetAnalytics } from "@/services/budget-service";
import type { BudgetAnalyticsResponse } from "@/types/budgets";

export default function BudgetAnalyticsPage() {
  const [analytics, setAnalytics] = React.useState<BudgetAnalyticsResponse | null>(
    null,
  );
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const reloadAnalytics = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchBudgetAnalytics();
      setAnalytics(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load budget analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    let cancelled = false;
    fetchBudgetAnalytics()
      .then((data) => {
        if (!cancelled) {
          setAnalytics(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load budget analytics.",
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
  }, []);

  const monthlyChartData = React.useMemo(() => {
    if (!analytics) return [];
    return analytics.monthly_performance.map((pt) => ({
      month: pt.month,
      Budgeted: minorToDisplayNumber(
        pt.budgeted_minor,
        analytics.minor_unit_exponent,
      ),
      Spent: minorToDisplayNumber(pt.spent_minor, analytics.minor_unit_exponent),
      Utilization: pt.utilization_pct,
    }));
  }, [analytics]);

  const categoryChartData = React.useMemo(() => {
    if (!analytics) return [];
    return analytics.category_spending.map((c) => ({
      name: c.category_name,
      value: minorToDisplayNumber(c.spent_minor, analytics.minor_unit_exponent),
      color: c.color,
    }));
  }, [analytics]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Budget Analytics &amp; Insights"
              description="Historical budget vs. actual expenses, category distribution, and data-driven observations."
              actions={
                <div className="flex flex-wrap gap-2">
                  <Link href="/budgets">
                    <Button variant="secondary">
                      <ArrowLeft className="mr-2 h-4 w-4" />
                      Back to Budgets
                    </Button>
                  </Link>
                  <Link href="/budgets/create">
                    <Button>
                      <Plus className="mr-2 h-4 w-4" />
                      Create Budget
                    </Button>
                  </Link>
                </div>
              }
            />

            {loading ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={2}>
                  <Skeleton className="h-80 rounded-xl" />
                  <Skeleton className="h-80 rounded-xl" />
                </ResponsiveGrid>
                <Skeleton className="h-48 rounded-xl" />
              </div>
            ) : error ? (
              <ErrorState
                title="Unable to load budget analytics"
                message={error}
                onRetry={reloadAnalytics}
              />
            ) : analytics &&
              analytics.monthly_performance.length === 0 &&
              analytics.category_spending.length === 0 ? (
              <EmptyState
                title="No budget analytics available yet"
                description="Create at least one budget to view budget vs. actual performance and category utilization."
                action={
                  <Link href="/budgets/create">
                    <Button>Create Budget</Button>
                  </Link>
                }
              />
            ) : analytics ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={2}>
                  <FinancialChartCard
                    title="Budget vs. Actual Spending"
                    subtitle={`Monthly allocated vs. net eligible spending (${analytics.currency})`}
                    srSummary={`Monthly budget versus actual spending chart in ${analytics.currency} across ${monthlyChartData.length} periods.`}
                  >
                    <div className="h-72 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={monthlyChartData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#EAE8E1" />
                          <XAxis
                            dataKey="month"
                            tick={{ fill: "#777970", fontSize: 12 }}
                          />
                          <YAxis tick={{ fill: "#777970", fontSize: 12 }} />
                          <Tooltip />
                          <Legend />
                          <Bar
                            dataKey="Budgeted"
                            fill="#577A62"
                            radius={[6, 6, 0, 0]}
                          />
                          <Bar
                            dataKey="Spent"
                            fill="#B45309"
                            radius={[6, 6, 0, 0]}
                          />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </FinancialChartCard>

                  <FinancialChartCard
                    title="Monthly Utilization Trend (%)"
                    subtitle="Percentage of monthly budget utilized across periods"
                    srSummary={`Monthly budget utilization percentage trend across ${monthlyChartData.length} periods.`}
                  >
                    <div className="h-72 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={monthlyChartData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#EAE8E1" />
                          <XAxis
                            dataKey="month"
                            tick={{ fill: "#777970", fontSize: 12 }}
                          />
                          <YAxis tick={{ fill: "#777970", fontSize: 12 }} />
                          <Tooltip />
                          <Legend />
                          <Line
                            type="monotone"
                            dataKey="Utilization"
                            stroke="#577A62"
                            strokeWidth={2.5}
                            dot={{ r: 4 }}
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </FinancialChartCard>
                </ResponsiveGrid>

                {categoryChartData.length > 0 && (
                  <ResponsiveGrid cols={2}>
                    <FinancialChartCard
                      title="Category Budget Distribution"
                      subtitle="Spending share across category-wise budgets"
                      srSummary={`Category budget spending distribution across ${categoryChartData.length} categories.`}
                    >
                      <div className="h-72 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <PieChart>
                            <Pie
                              data={categoryChartData}
                              dataKey="value"
                              nameKey="name"
                              cx="50%"
                              cy="50%"
                              innerRadius={56}
                              outerRadius={96}
                              paddingAngle={2}
                            >
                              {categoryChartData.map((entry, idx) => (
                                <Cell
                                  key={`${entry.name}-${idx}`}
                                  fill={entry.color || "#577A62"}
                                />
                              ))}
                            </Pie>
                            <Tooltip />
                            <Legend />
                          </PieChart>
                        </ResponsiveContainer>
                      </div>
                    </FinancialChartCard>

                    <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                      <h3 className="text-body font-semibold text-text-primary">
                        Category Utilization Breakdown
                      </h3>
                      <div className="mt-4 divide-y divide-border-subtle">
                        {analytics.category_spending.map((cat) => (
                          <div
                            key={cat.category_id ?? cat.category_name}
                            className="flex items-center justify-between gap-3 py-3"
                          >
                            <div className="flex items-center gap-2.5">
                              <span
                                className="h-2.5 w-2.5 rounded-full"
                                style={{ backgroundColor: cat.color }}
                              />
                              <div>
                                <p className="text-small font-medium text-text-primary">
                                  {cat.category_name}
                                </p>
                                <p className="text-caption text-text-secondary font-mono tabular-nums">
                                  {formatMinorCurrency(
                                    cat.spent_minor,
                                    analytics.currency,
                                    analytics.minor_unit_exponent,
                                  )}{" "}
                                  /{" "}
                                  {formatMinorCurrency(
                                    cat.budgeted_minor,
                                    analytics.currency,
                                    analytics.minor_unit_exponent,
                                  )}
                                </p>
                              </div>
                            </div>
                            <Badge variant={cat.is_overspent ? "expense" : "income"}>
                              {cat.utilization_pct.toFixed(1)}%
                            </Badge>
                          </div>
                        ))}
                      </div>
                    </div>
                  </ResponsiveGrid>
                )}

                <section className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                  <div className="flex items-center gap-2 text-body font-semibold text-text-primary">
                    <Lightbulb className="h-4 w-4 text-accent-primary" />
                    <span>Data-Driven Observations</span>
                  </div>
                  <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
                    {analytics.recommendations.map((rec, idx) => (
                      <div
                        key={`${rec.kind}-${idx}`}
                        className="rounded-lg border border-border-subtle bg-surface-subtle p-4"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <h4 className="text-small font-semibold text-text-primary">
                            {rec.title}
                          </h4>
                          <Badge
                            variant={
                              rec.kind === "overspending"
                                ? "expense"
                                : rec.kind === "spending_increase"
                                  ? "warning"
                                  : rec.kind === "under_budget"
                                    ? "income"
                                    : "neutral"
                            }
                          >
                            {rec.kind.replace("_", " ")}
                          </Badge>
                        </div>
                        <p className="mt-1.5 text-small text-text-secondary">
                          {rec.detail}
                        </p>
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
