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
import { minorToDisplayNumber } from "@/lib/format";
import { analyticsService } from "@/services/analytics-service";
import type {
  AnalyticsDatePreset,
  CashFlowAnalyticsResponse,
  SavingsAnalyticsResponse,
} from "@/types/analytics";

export default function CashFlowAnalyticsPage() {
  const [preset, setPreset] = React.useState<AnalyticsDatePreset>("last_6_months");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [currency, setCurrency] = React.useState("");

  const [cashFlow, setCashFlow] =
    React.useState<CashFlowAnalyticsResponse | null>(null);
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
      analyticsService.getCashFlow(params),
      analyticsService.getSavings(params),
    ])
      .then(([cf, sav]) => {
        if (!cancelled) {
          setCashFlow(cf);
          setSavings(sav);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load cash flow.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [preset, startDate, endDate, currency]);

  const monthlyData = React.useMemo(() => {
    if (!cashFlow) return [];
    const exp = cashFlow.period.minor_unit_exponent;
    return cashFlow.monthly_series.map((s) => ({
      bucket: s.bucket,
      Inflows: minorToDisplayNumber(s.income_minor, exp),
      Outflows: minorToDisplayNumber(s.expense_minor, exp),
      Net: minorToDisplayNumber(s.net_minor, exp),
    }));
  }, [cashFlow]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Cash Flow &amp; Savings Analytics"
              description="Net cash inflows vs. outflows (excluding inter-account transfers) and accounting savings rate."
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
              currenciesPresent={cashFlow?.period.currencies_present}
            />

            {loading && !cashFlow ? (
              <Skeleton className="h-80 rounded-xl" />
            ) : error ? (
              <ErrorState
                title="Could not load cash flow"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : cashFlow ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={3}>
                  <StatCard
                    label="Cash Inflows"
                    value={minorToDisplayNumber(
                      cashFlow.cash_inflows_minor,
                      cashFlow.period.minor_unit_exponent,
                    )}
                    currency={cashFlow.period.currency}
                    tone="income"
                  />
                  <StatCard
                    label="Cash Outflows"
                    value={minorToDisplayNumber(
                      cashFlow.cash_outflows_minor,
                      cashFlow.period.minor_unit_exponent,
                    )}
                    currency={cashFlow.period.currency}
                    tone="expense"
                  />
                  <StatCard
                    label="Net Cash Flow"
                    value={minorToDisplayNumber(
                      cashFlow.net_cash_flow_minor,
                      cashFlow.period.minor_unit_exponent,
                    )}
                    currency={cashFlow.period.currency}
                    tone={cashFlow.net_cash_flow_minor >= 0 ? "income" : "expense"}
                    deltaLabel={
                      savings?.savings_rate_pct != null
                        ? `Savings rate: ${savings.savings_rate_pct.toFixed(1)}%`
                        : "Zero income in period"
                    }
                  />
                </ResponsiveGrid>

                <FinancialChartCard
                  title="Monthly Cash Flow Trend"
                  subtitle={savings?.note}
                  srSummary="Line chart of monthly inflows, outflows, and net cash flow."
                >
                  <div className="h-80 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={monthlyData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#EAE8E1" />
                        <XAxis dataKey="bucket" tick={{ fill: "#777970", fontSize: 12 }} />
                        <YAxis tick={{ fill: "#777970", fontSize: 12 }} />
                        <Tooltip />
                        <Legend />
                        <Line type="monotone" dataKey="Inflows" stroke="#2F5D50" strokeWidth={2} />
                        <Line type="monotone" dataKey="Outflows" stroke="#B45309" strokeWidth={2} />
                        <Line type="monotone" dataKey="Net" stroke="#577A62" strokeWidth={2.5} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </FinancialChartCard>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
