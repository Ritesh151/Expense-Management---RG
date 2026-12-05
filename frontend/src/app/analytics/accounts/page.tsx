"use client";

import * as React from "react";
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
  AccountsAnalyticsResponse,
  AnalyticsDatePreset,
} from "@/types/analytics";

export default function AccountAnalyticsPage() {
  const [preset, setPreset] = React.useState<AnalyticsDatePreset>("this_month");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [currency, setCurrency] = React.useState("");
  const [data, setData] = React.useState<AccountsAnalyticsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (preset === "custom" && (!startDate || !endDate)) return;
    let cancelled = false;
    analyticsService
      .getAccounts({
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
            err instanceof Error ? err.message : "Failed to load account analytics.",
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

  const chartData = React.useMemo(() => {
    if (!data) return [];
    return data.accounts.map((a) => ({
      name: a.account_name,
      Credits: minorToDisplayNumber(a.credits_minor, a.minor_unit_exponent),
      Debits: minorToDisplayNumber(a.debits_minor, a.minor_unit_exponent),
    }));
  }, [data]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Account Analytics"
              description="Per-account credits, debits, net cash flow, and separate asset vs. liability balances."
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
                title="Could not load account analytics"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : data ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={3}>
                  <StatCard
                    label="Total Assets"
                    value={minorToDisplayNumber(
                      data.total_assets_minor,
                      data.period.minor_unit_exponent,
                    )}
                    currency={data.period.currency}
                    tone="income"
                  />
                  <StatCard
                    label="Credit Card Liabilities"
                    value={minorToDisplayNumber(
                      data.total_liabilities_minor,
                      data.period.minor_unit_exponent,
                    )}
                    currency={data.period.currency}
                    tone="expense"
                  />
                  <StatCard
                    label="Net Worth"
                    value={minorToDisplayNumber(
                      data.net_worth_minor,
                      data.period.minor_unit_exponent,
                    )}
                    currency={data.period.currency}
                    tone="accent"
                  />
                </ResponsiveGrid>

                <FinancialChartCard
                  title="Account Credits vs. Debits"
                  subtitle={`${data.period.start_date} – ${data.period.end_date}`}
                  srSummary="Bar chart comparing credits and debits across accounts."
                >
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#EAE8E1" />
                        <XAxis dataKey="name" tick={{ fill: "#777970", fontSize: 12 }} />
                        <YAxis tick={{ fill: "#777970", fontSize: 12 }} />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="Credits" fill="#2F5D50" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="Debits" fill="#B45309" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </FinancialChartCard>

                <div className="overflow-hidden rounded-xl border border-border-subtle bg-surface-card shadow-xs">
                  <div className="divide-y divide-border-subtle">
                    {data.accounts.map((acct) => (
                      <div
                        key={acct.account_id}
                        className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-small font-semibold text-text-primary">
                              {acct.account_name}
                            </span>
                            <Badge variant={acct.is_liability ? "warning" : "neutral"}>
                              {acct.is_liability ? "Liability" : acct.account_type}
                            </Badge>
                          </div>
                          <p className="text-caption text-text-secondary">
                            {acct.transaction_count} transactions in period · Credits:{" "}
                            {formatMinorCurrency(
                              acct.credits_minor,
                              acct.currency,
                              acct.minor_unit_exponent,
                            )}{" "}
                            · Debits:{" "}
                            {formatMinorCurrency(
                              acct.debits_minor,
                              acct.currency,
                              acct.minor_unit_exponent,
                            )}
                          </p>
                        </div>
                        <div className="text-right font-mono tabular-nums">
                          <p className="text-small font-semibold text-text-primary">
                            {formatMinorCurrency(
                              acct.is_liability
                                ? acct.outstanding_liability_minor
                                : acct.current_balance_minor,
                              acct.currency,
                              acct.minor_unit_exponent,
                            )}
                          </p>
                          <p className="text-caption text-text-muted">
                            {acct.is_liability ? "Outstanding" : "Current balance"}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
