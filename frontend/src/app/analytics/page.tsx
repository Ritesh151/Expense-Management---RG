"use client";

import * as React from "react";
import {
  Landmark,
  Lightbulb,
  PiggyBank,
  ShieldCheck,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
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
import { Badge } from "@/components/ui/badge";
import { formatMinorCurrency, minorToDisplayNumber } from "@/lib/format";
import { analyticsService } from "@/services/analytics-service";
import type {
  AnalyticsDatePreset,
  InsightsAnalyticsResponse,
  OverviewAnalyticsResponse,
  PeriodComparisonResponse,
  SavingsAnalyticsResponse,
} from "@/types/analytics";

export default function AnalyticsOverviewPage() {
  const [preset, setPreset] = React.useState<AnalyticsDatePreset>("this_month");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [currency, setCurrency] = React.useState("");

  const [overview, setOverview] = React.useState<OverviewAnalyticsResponse | null>(
    null,
  );
  const [comparison, setComparison] =
    React.useState<PeriodComparisonResponse | null>(null);
  const [insights, setInsights] = React.useState<InsightsAnalyticsResponse | null>(
    null,
  );
  const [savings, setSavings] = React.useState<SavingsAnalyticsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (preset === "custom" && (!startDate || !endDate)) return;
    let cancelled = false;
    const params = {
      preset,
      start_date: preset === "custom" ? startDate : undefined,
      end_date: preset === "custom" ? endDate : undefined,
      currency: currency || undefined,
    };
    Promise.all([
      analyticsService.getOverview(params),
      analyticsService.getComparison(params),
      analyticsService.getInsights(params),
      analyticsService.getSavings(params),
    ])
      .then(([ov, cmp, ins, sav]) => {
        if (!cancelled) {
          setOverview(ov);
          setComparison(cmp);
          setInsights(ins);
          setSavings(sav);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load analytics.");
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
  }, [preset, startDate, endDate, currency]);

  const chartData = React.useMemo(() => {
    if (!savings) return [];
    const exp = savings.period.minor_unit_exponent;
    return savings.series.map((s) => ({
      bucket: s.bucket,
      Income: minorToDisplayNumber(s.income_minor, exp),
      Expenses: minorToDisplayNumber(s.expense_minor, exp),
      Savings: minorToDisplayNumber(s.net_minor, exp),
    }));
  }, [savings]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Financial Analytics"
              description="Authoritative income, expense, net worth, savings rate, and period-over-period comparisons."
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
              currenciesPresent={overview?.period.currencies_present}
            />

            {loading && !overview ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={4}>
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                </ResponsiveGrid>
                <Skeleton className="h-80 rounded-xl" />
              </div>
            ) : error ? (
              <ErrorState
                title="Unable to load analytics"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : overview ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={4}>
                  <StatCard
                    label="Total Income"
                    value={minorToDisplayNumber(
                      overview.total_income_minor,
                      overview.period.minor_unit_exponent,
                    )}
                    currency={overview.period.currency}
                    tone="income"
                    icon={<TrendingUp className="h-4 w-4" />}
                    deltaLabel={
                      overview.income_change_pct != null
                        ? `${overview.income_change_pct >= 0 ? "+" : ""}${overview.income_change_pct.toFixed(1)}% vs prior`
                        : "No prior income"
                    }
                  />
                  <StatCard
                    label="Total Expenses"
                    value={minorToDisplayNumber(
                      overview.total_expenses_minor,
                      overview.period.minor_unit_exponent,
                    )}
                    currency={overview.period.currency}
                    tone="expense"
                    icon={<TrendingDown className="h-4 w-4" />}
                    deltaLabel={
                      overview.expense_change_pct != null
                        ? `${overview.expense_change_pct >= 0 ? "+" : ""}${overview.expense_change_pct.toFixed(1)}% vs prior`
                        : "No prior expenses"
                    }
                  />
                  <StatCard
                    label="Net Savings"
                    value={minorToDisplayNumber(
                      overview.net_savings_minor,
                      overview.period.minor_unit_exponent,
                    )}
                    currency={overview.period.currency}
                    tone={overview.net_savings_minor >= 0 ? "income" : "expense"}
                    icon={<PiggyBank className="h-4 w-4" />}
                    deltaLabel={
                      overview.savings_rate_pct != null
                        ? `Savings rate: ${overview.savings_rate_pct.toFixed(1)}%`
                        : "Zero income in period"
                    }
                  />
                  <StatCard
                    label="Net Worth"
                    value={minorToDisplayNumber(
                      overview.net_worth_minor,
                      overview.period.minor_unit_exponent,
                    )}
                    currency={overview.period.currency}
                    tone="accent"
                    icon={<ShieldCheck className="h-4 w-4" />}
                    deltaLabel={`Assets ${formatMinorCurrency(
                      overview.total_assets_minor,
                      overview.period.currency,
                      overview.period.minor_unit_exponent,
                    )}`}
                  />
                </ResponsiveGrid>

                <ResponsiveGrid cols={3}>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div className="flex items-center justify-between text-caption text-text-secondary">
                      <span>Avg Monthly Income</span>
                      <Landmark className="h-4 w-4 text-accent-primary" />
                    </div>
                    <p className="mt-2 font-mono text-xl font-semibold tabular-nums text-text-primary">
                      {formatMinorCurrency(
                        overview.avg_monthly_income_minor,
                        overview.period.currency,
                        overview.period.minor_unit_exponent,
                      )}
                    </p>
                  </div>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption text-text-secondary">
                      Avg Monthly Expenses
                    </p>
                    <p className="mt-2 font-mono text-xl font-semibold tabular-nums text-text-primary">
                      {formatMinorCurrency(
                        overview.avg_monthly_expenses_minor,
                        overview.period.currency,
                        overview.period.minor_unit_exponent,
                      )}
                    </p>
                  </div>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption text-text-secondary">
                      Total Liabilities
                    </p>
                    <p className="mt-2 font-mono text-xl font-semibold tabular-nums text-danger-text">
                      {formatMinorCurrency(
                        overview.total_liabilities_minor,
                        overview.period.currency,
                        overview.period.minor_unit_exponent,
                      )}
                    </p>
                  </div>
                </ResponsiveGrid>

                <FinancialChartCard
                  title="Income, Expenses &amp; Net Savings"
                  subtitle={`${overview.period.start_date} to ${overview.period.end_date} (${overview.period.currency})`}
                  srSummary="Bar chart comparing income, expenses, and net savings across months."
                >
                  {chartData.length === 0 ? (
                    <p className="py-12 text-center text-small text-text-secondary">
                      No posted transactions in the selected period.
                    </p>
                  ) : (
                    <div className="h-72 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={chartData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#EAE8E1" />
                          <XAxis
                            dataKey="bucket"
                            tick={{ fill: "#777970", fontSize: 12 }}
                          />
                          <YAxis tick={{ fill: "#777970", fontSize: 12 }} />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="Income" fill="#2F5D50" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="Expenses" fill="#B45309" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="Savings" fill="#577A62" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </FinancialChartCard>

                <ResponsiveGrid cols={2}>
                  {comparison && (
                    <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                      <h2 className="text-body font-semibold text-text-primary">
                        Period Comparison ({comparison.period_a_label} vs{" "}
                        {comparison.period_b_label})
                      </h2>
                      <div className="mt-4 divide-y divide-border-subtle">
                        {comparison.metrics.map((m) => (
                          <div
                            key={m.label}
                            className="flex items-center justify-between py-3 text-small"
                          >
                            <span className="font-medium text-text-primary">
                              {m.label}
                            </span>
                            <div className="flex items-center gap-3 font-mono tabular-nums">
                              <span>
                                {formatMinorCurrency(
                                  m.period_a_minor,
                                  comparison.currency,
                                  comparison.minor_unit_exponent,
                                )}
                              </span>
                              <Badge
                                variant={
                                  m.direction === "up"
                                    ? "income"
                                    : m.direction === "down"
                                      ? "warning"
                                      : "neutral"
                                }
                              >
                                {m.percent_diff != null
                                  ? `${m.percent_diff >= 0 ? "+" : ""}${m.percent_diff.toFixed(1)}%`
                                  : "N/A"}
                              </Badge>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {insights && (
                    <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                      <div className="flex items-center gap-2 text-body font-semibold text-text-primary">
                        <Lightbulb className="h-4 w-4 text-accent-primary" />
                        <span>Factual Financial Insights</span>
                      </div>
                      <div className="mt-4 space-y-3">
                        {insights.insights.map((ins, i) => (
                          <div
                            key={`${ins.kind}-${i}`}
                            className="rounded-lg border border-border-subtle bg-surface-subtle p-3.5"
                          >
                            <p className="text-small font-semibold text-text-primary">
                              {ins.title}
                            </p>
                            <p className="mt-1 text-caption text-text-secondary">
                              {ins.detail}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </ResponsiveGrid>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
