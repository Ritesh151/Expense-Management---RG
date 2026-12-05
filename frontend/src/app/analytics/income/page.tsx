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
import { formatMinorCurrency, minorToDisplayNumber } from "@/lib/format";
import { analyticsService } from "@/services/analytics-service";
import type {
  AnalyticsDatePreset,
  IncomeAnalyticsResponse,
} from "@/types/analytics";

export default function IncomeAnalyticsPage() {
  const [preset, setPreset] = React.useState<AnalyticsDatePreset>("last_6_months");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [currency, setCurrency] = React.useState("");
  const [data, setData] = React.useState<IncomeAnalyticsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (preset === "custom" && (!startDate || !endDate)) return;
    let cancelled = false;
    analyticsService
      .getIncome({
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
            err instanceof Error ? err.message : "Failed to load income analytics.",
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
      Income: minorToDisplayNumber(s.income_minor, exp),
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
              title="Income Analytics"
              description="Income trends, source distribution, and account inflows."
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
                title="Could not load income analytics"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : data ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={3}>
                  <StatCard
                    label="Total Income"
                    value={minorToDisplayNumber(
                      data.total_income_minor,
                      data.period.minor_unit_exponent,
                    )}
                    currency={data.period.currency}
                    tone="income"
                  />
                  <StatCard
                    label="Average Period Income"
                    value={minorToDisplayNumber(
                      data.average_income_minor,
                      data.period.minor_unit_exponent,
                    )}
                    currency={data.period.currency}
                    tone="accent"
                  />
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <p className="text-caption text-text-secondary">
                      Highest Income Period
                    </p>
                    <p className="mt-2 font-mono text-xl font-semibold tabular-nums text-text-primary">
                      {data.highest_period
                        ? `${data.highest_period.bucket} (${formatMinorCurrency(
                            data.highest_period.income_minor,
                            data.period.currency,
                            data.period.minor_unit_exponent,
                          )})`
                        : "No income recorded"}
                    </p>
                  </div>
                </ResponsiveGrid>

                <ResponsiveGrid cols={2}>
                  <FinancialChartCard
                    title="Monthly Income Trend"
                    subtitle={`${data.period.start_date} – ${data.period.end_date}`}
                    srSummary="Monthly income bar chart."
                  >
                    <div className="h-72 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={seriesData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#EAE8E1" />
                          <XAxis dataKey="bucket" tick={{ fill: "#777970", fontSize: 12 }} />
                          <YAxis tick={{ fill: "#777970", fontSize: 12 }} />
                          <Tooltip />
                          <Bar dataKey="Income" fill="#2F5D50" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </FinancialChartCard>

                  <FinancialChartCard
                    title="Income Source Distribution"
                    subtitle="Breakdown by income category"
                    srSummary="Income by category donut chart."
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
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
