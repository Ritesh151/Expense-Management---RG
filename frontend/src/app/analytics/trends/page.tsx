"use client";

import * as React from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { FinancialChartCard } from "@/components/charts/financial-chart-card";
import { AnalyticsControls } from "@/components/features/analytics/analytics-controls";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Select } from "@/components/ui/select";
import { minorToDisplayNumber } from "@/lib/format";
import { analyticsService } from "@/services/analytics-service";
import type {
  AnalyticsDatePreset,
  TrendGranularity,
  TrendsAnalyticsResponse,
} from "@/types/analytics";

export default function SpendingTrendsPage() {
  const [preset, setPreset] = React.useState<AnalyticsDatePreset>("last_6_months");
  const [granularity, setGranularity] = React.useState<TrendGranularity>("monthly");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [currency, setCurrency] = React.useState("");
  const [data, setData] = React.useState<TrendsAnalyticsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (preset === "custom" && (!startDate || !endDate)) return;
    let cancelled = false;
    analyticsService
      .getTrends({
        preset,
        granularity,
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
          setError(err instanceof Error ? err.message : "Failed to load trends.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [preset, granularity, startDate, endDate, currency]);

  const chartData = React.useMemo(() => {
    if (!data) return [];
    const exp = data.period.minor_unit_exponent;
    return data.series.map((s) => ({
      bucket: s.bucket,
      Income: minorToDisplayNumber(s.income_minor, exp),
      Expenses: minorToDisplayNumber(s.expense_minor, exp),
    }));
  }, [data]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Spending Trends"
              description="Daily, weekly, monthly, quarterly, and yearly spending trajectories."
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

            <div className="mb-6 max-w-xs">
              <Select
                label="Granularity"
                value={granularity}
                onChange={(e) => setGranularity(e.target.value as TrendGranularity)}
                options={[
                  { label: "Daily", value: "daily" },
                  { label: "Weekly", value: "weekly" },
                  { label: "Monthly", value: "monthly" },
                  { label: "Quarterly", value: "quarterly" },
                  { label: "Yearly", value: "yearly" },
                ]}
              />
            </div>

            {loading && !data ? (
              <Skeleton className="h-80 rounded-xl" />
            ) : error ? (
              <ErrorState
                title="Could not load spending trends"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : data ? (
              <div className="space-y-6">
                <FinancialChartCard
                  title={`Income & Spending (${granularity})`}
                  subtitle={`${data.period.start_date} – ${data.period.end_date}`}
                  srSummary="Trend line chart for income and expenses."
                >
                  <div className="h-80 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#EAE8E1" />
                        <XAxis dataKey="bucket" tick={{ fill: "#777970", fontSize: 12 }} />
                        <YAxis tick={{ fill: "#777970", fontSize: 12 }} />
                        <Tooltip />
                        <Legend />
                        <Line type="monotone" dataKey="Income" stroke="#2F5D50" strokeWidth={2} />
                        <Line type="monotone" dataKey="Expenses" stroke="#B45309" strokeWidth={2.5} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </FinancialChartCard>

                {data.signals.length > 0 && (
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs space-y-3">
                    <h2 className="text-body font-semibold text-text-primary">
                      Analytical Trend Signals
                    </h2>
                    {data.signals.map((sig, i) => (
                      <div
                        key={`${sig.direction}-${i}`}
                        className="flex items-start justify-between gap-3 rounded-lg border border-border-subtle bg-surface-subtle p-3.5"
                      >
                        <div>
                          <p className="text-small font-semibold text-text-primary">
                            {sig.title}
                          </p>
                          <p className="mt-1 text-caption text-text-secondary">
                            {sig.detail}
                          </p>
                        </div>
                        <Badge
                          variant={
                            sig.direction === "unusual_spike"
                              ? "warning"
                              : sig.direction === "decreasing"
                                ? "income"
                                : "neutral"
                          }
                        >
                          {sig.direction.replace("_", " ")}
                        </Badge>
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
