"use client";

import * as React from "react";
import {
  ArrowDownLeft,
  ArrowUpDown,
  ArrowUpRight,
  PiggyBank,
  Wallet,
} from "lucide-react";
import { FinancialChartCard } from "@/components/charts/financial-chart-card";
import { BudgetProgress } from "@/components/dashboard/budget-progress";
import { DateFilterBar } from "@/components/dashboard/date-filter-bar";
import { EmptyState } from "@/components/dashboard/empty-state";
import { StatCard } from "@/components/dashboard/stat-card";
import { TransactionTable } from "@/components/dashboard/transaction-table";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { StaggerGroup, StaggerItem } from "@/components/motion/stagger-section";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  LazyCategoryDonutChart,
  LazyIncomeExpenseBarChart,
  LazySavingsLineChart,
  LazySpendingTrendAreaChart,
} from "@/features/dashboard/dashboard-charts";
import { useAuth } from "@/hooks/use-auth";
import { ApiClientError } from "@/lib/api-client";
import { formatMinorCurrency, minorToDisplayNumber } from "@/lib/format";
import { dashboardService } from "@/services/dashboard-service";
import type {
  BudgetOverviewResponseData,
  CashFlowResponseData,
  CategoryBreakdownResponseData,
  DashboardSummaryData,
  DatePeriodPreset,
  DemoTransaction,
  IncomeExpenseResponseData,
  PeriodComparison,
  RecentTransactionsResponseData,
  SpendingTrendResponseData,
} from "@/types/dashboard";

function formatDeltaLabel(comp: PeriodComparison, suffix = "vs prev period"): string {
  if (comp.delta_percent === null) {
    return comp.delta_minor === 0 ? `No change ${suffix}` : `New activity ${suffix}`;
  }
  const sign = comp.delta_percent > 0 ? "+" : "";
  return `${sign}${comp.delta_percent.toFixed(1)}% ${suffix}`;
}

function healthBadge(
  status: DashboardSummaryData["health_status"],
): { label: string; variant: BadgeVariant } {
  switch (status) {
    case "healthy":
      return { label: "Healthy Cash Flow", variant: "income" };
    case "balanced":
      return { label: "Balanced", variant: "info" };
    case "deficit":
      return { label: "Spending Exceeds Income", variant: "expense" };
    default:
      return { label: "No Activity", variant: "neutral" };
  }
}

export function DashboardView() {
  const { user } = useAuth();

  const [period, setPeriod] = React.useState<DatePeriodPreset>("this_month");
  const [customStart, setCustomStart] = React.useState<string>("");
  const [customEnd, setCustomEnd] = React.useState<string>("");
  const [sortOrder, setSortOrder] = React.useState<"asc" | "desc">("desc");
  const [refreshTick, setRefreshTick] = React.useState(0);

  const [summary, setSummary] = React.useState<DashboardSummaryData | null>(null);
  const [incomeExpenses, setIncomeExpenses] =
    React.useState<IncomeExpenseResponseData | null>(null);
  const [spendingTrends, setSpendingTrends] =
    React.useState<SpendingTrendResponseData | null>(null);
  const [categoryBreakdown, setCategoryBreakdown] =
    React.useState<CategoryBreakdownResponseData | null>(null);
  const [cashFlow, setCashFlow] = React.useState<CashFlowResponseData | null>(null);
  const [recentTransactions, setRecentTransactions] =
    React.useState<RecentTransactionsResponseData | null>(null);
  const [budgetOverview, setBudgetOverview] =
    React.useState<BudgetOverviewResponseData | null>(null);

  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const browserTimezone = React.useMemo(
    () => Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
    [],
  );

  React.useEffect(() => {
    if (period === "custom" && (!customStart || !customEnd)) {
      return;
    }

    let cancelled = false;
    const params = {
      period,
      start_date: customStart || undefined,
      end_date: customEnd || undefined,
      timezone: browserTimezone,
      sort_order: sortOrder,
      page: 1,
      page_size: 10,
    };

    Promise.all([
      dashboardService.getSummary(params),
      dashboardService.getIncomeExpenses(params),
      dashboardService.getSpendingTrends(params),
      dashboardService.getCategoryBreakdown(params),
      dashboardService.getCashFlow(params),
      dashboardService.getRecentTransactions(params),
      dashboardService.getBudgetOverview(params),
    ])
      .then(([sum, incExp, spend, cat, cf, recent, budgets]) => {
        if (cancelled) return;
        setSummary(sum);
        setIncomeExpenses(incExp);
        setSpendingTrends(spend);
        setCategoryBreakdown(cat);
        setCashFlow(cf);
        setRecentTransactions(recent);
        setBudgetOverview(budgets);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Failed to load dashboard financial data.",
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [period, customStart, customEnd, sortOrder, refreshTick, browserTimezone]);

  const handleRefresh = () => {
    setLoading(true);
    setRefreshTick((t) => t + 1);
  };

  const todayFormatted = React.useMemo(
    () =>
      new Intl.DateTimeFormat("en-US", {
        weekday: "long",
        month: "long",
        day: "numeric",
        year: "numeric",
      }).format(new Date()),
    [],
  );

  const exp = summary?.minor_unit_exponent ?? 2;
  const currency = summary?.currency ?? "USD";
  const firstName = user?.full_name.split(/\s+/)[0] ?? "there";
  const health = summary ? healthBadge(summary.health_status) : null;

  const incomeExpenseChartData = React.useMemo(
    () =>
      (incomeExpenses?.points ?? []).map((p) => ({
        month: p.label,
        income: minorToDisplayNumber(p.income_minor, incomeExpenses?.minor_unit_exponent ?? 2),
        expenses: minorToDisplayNumber(p.expense_minor, incomeExpenses?.minor_unit_exponent ?? 2),
        savings: minorToDisplayNumber(p.net_cash_flow_minor, incomeExpenses?.minor_unit_exponent ?? 2),
      })),
    [incomeExpenses],
  );

  const spendingTrendChartData = React.useMemo(
    () =>
      (spendingTrends?.points ?? []).map((p) => ({
        month: p.label,
        income: 0,
        expenses: minorToDisplayNumber(p.expense_minor, spendingTrends?.minor_unit_exponent ?? 2),
        savings: 0,
      })),
    [spendingTrends],
  );

  const cashFlowChartData = React.useMemo(
    () =>
      (cashFlow?.points ?? []).map((p) => ({
        month: p.label,
        income: minorToDisplayNumber(p.income_minor, cashFlow?.minor_unit_exponent ?? 2),
        expenses: minorToDisplayNumber(p.expense_minor, cashFlow?.minor_unit_exponent ?? 2),
        savings: minorToDisplayNumber(p.net_cash_flow_minor, cashFlow?.minor_unit_exponent ?? 2),
      })),
    [cashFlow],
  );

  const categoryChartData = React.useMemo(
    () =>
      (categoryBreakdown?.categories ?? []).map((c) => ({
        name: `${c.category_name} (${c.percentage.toFixed(1)}%)`,
        value: minorToDisplayNumber(c.amount_minor, categoryBreakdown?.minor_unit_exponent ?? 2),
        color: c.color,
      })),
    [categoryBreakdown],
  );

  const mappedTransactions: DemoTransaction[] = React.useMemo(
    () =>
      (recentTransactions?.items ?? []).map((tx) => ({
        id: tx.id,
        title: tx.title,
        accountName: tx.account_name,
        category: tx.category_name,
        categoryTone:
          tx.type === "income" ? "income" : tx.type === "expense" ? "expense" : "info",
        date: tx.occurred_at,
        amount: minorToDisplayNumber(tx.amount_minor, tx.minor_unit_exponent),
        type: tx.type,
      })),
    [recentTransactions],
  );

  return (
    <PageContainer>
      <PageTransition>
        <PageHeader
          title={`Welcome back, ${firstName}`}
          description={
            summary
              ? `${todayFormatted} · Period: ${summary.start_date} to ${summary.end_date} (${summary.timezone})`
              : todayFormatted
          }
          badge={health ? <Badge variant={health.variant}>{health.label}</Badge> : null}
        />

        <DateFilterBar
          period={period}
          startDate={customStart}
          endDate={customEnd}
          onPeriodChange={(next) => {
            if (next !== "custom") setLoading(true);
            setPeriod(next);
          }}
          onCustomRangeChange={(s, e) => {
            setCustomStart(s);
            setCustomEnd(e);
            if (s && e) setLoading(true);
          }}
          onRefresh={handleRefresh}
          isRefreshing={loading}
        />

        {error ? (
          <ErrorState message={error} onRetry={handleRefresh} />
        ) : loading && !summary ? (
          <div className="flex flex-col gap-6">
            <ResponsiveGrid cols={4}>
              <Skeleton variant="card" />
              <Skeleton variant="card" />
              <Skeleton variant="card" />
              <Skeleton variant="card" />
            </ResponsiveGrid>
            <Skeleton variant="card" className="h-72" />
          </div>
        ) : summary ? (
          <>
            {/* 4 Financial Summary Cards */}
            <section aria-label="Financial summary" className="mb-6">
              <StaggerGroup>
                <ResponsiveGrid cols={4}>
                  <StaggerItem>
                    <StatCard
                      label="Total Balance"
                      value={minorToDisplayNumber(summary.total_balance.current_minor, exp)}
                      currency={currency}
                      deltaLabel={formatDeltaLabel(summary.total_balance, "vs period start")}
                      trend={summary.total_balance.trend}
                      tone="accent"
                      icon={<Wallet className="h-5 w-5" aria-hidden="true" />}
                    />
                  </StaggerItem>
                  <StaggerItem>
                    <StatCard
                      label="Total Income"
                      value={minorToDisplayNumber(summary.total_income.current_minor, exp)}
                      currency={currency}
                      deltaLabel={formatDeltaLabel(summary.total_income)}
                      trend={summary.total_income.trend}
                      tone="income"
                      icon={<ArrowDownLeft className="h-5 w-5" aria-hidden="true" />}
                    />
                  </StaggerItem>
                  <StaggerItem>
                    <StatCard
                      label="Total Expenses"
                      value={minorToDisplayNumber(summary.total_expenses.current_minor, exp)}
                      currency={currency}
                      deltaLabel={formatDeltaLabel(summary.total_expenses)}
                      trend={summary.total_expenses.trend}
                      tone="expense"
                      icon={<ArrowUpRight className="h-5 w-5" aria-hidden="true" />}
                    />
                  </StaggerItem>
                  <StaggerItem>
                    <StatCard
                      label="Net Savings"
                      value={minorToDisplayNumber(summary.net_savings.current_minor, exp)}
                      currency={currency}
                      deltaLabel={`${summary.savings_rate_percent.toFixed(1)}% savings rate`}
                      trend={summary.net_savings.trend}
                      tone="accent"
                      icon={<PiggyBank className="h-5 w-5" aria-hidden="true" />}
                    />
                  </StaggerItem>
                </ResponsiveGrid>
              </StaggerGroup>
            </section>

            {/* Primary Charts: Income vs Expenses & Category Breakdown */}
            <section aria-label="Primary analytics" className="mb-6">
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="lg:col-span-7">
                  <FinancialChartCard
                    title="Income vs Expenses"
                    subtitle="Monthly comparison for selected period"
                    srSummary={`Income vs expenses across ${incomeExpenseChartData.length} periods.`}
                  >
                    {incomeExpenseChartData.length > 0 ? (
                      <LazyIncomeExpenseBarChart data={incomeExpenseChartData} />
                    ) : (
                      <EmptyState
                        title="No income or expense data"
                        description="Record posted income or expenses to view monthly comparisons."
                      />
                    )}
                  </FinancialChartCard>
                </div>

                <div className="lg:col-span-5">
                  <FinancialChartCard
                    title="Category Breakdown"
                    subtitle={
                      categoryBreakdown
                        ? `Total spent: ${formatMinorCurrency(categoryBreakdown.total_expense_minor, currency, exp)}`
                        : undefined
                    }
                    srSummary={`Expense breakdown across ${categoryChartData.length} categories.`}
                  >
                    {categoryChartData.length > 0 ? (
                      <LazyCategoryDonutChart data={categoryChartData} />
                    ) : (
                      <EmptyState
                        title="No category expenses"
                        description="Expenses in this period will be grouped by category here."
                      />
                    )}
                  </FinancialChartCard>
                </div>
              </div>
            </section>

            {/* Secondary Charts: Spending Trend & Cash Flow */}
            <section aria-label="Trend analytics" className="mb-6">
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="lg:col-span-6">
                  <FinancialChartCard
                    title="Spending Trend"
                    subtitle={`Granularity: ${spendingTrends?.granularity ?? "day"}`}
                    srSummary={`Spending trend across ${spendingTrendChartData.length} intervals.`}
                  >
                    {spendingTrendChartData.length > 0 ? (
                      <LazySpendingTrendAreaChart data={spendingTrendChartData} />
                    ) : (
                      <EmptyState
                        title="No spending trend yet"
                        description="No posted expenses recorded in the selected date range."
                      />
                    )}
                  </FinancialChartCard>
                </div>

                <div className="lg:col-span-6">
                  <FinancialChartCard
                    title="Net Cash Flow"
                    subtitle="Income minus expenses over time"
                    srSummary={`Net cash flow across ${cashFlowChartData.length} intervals.`}
                  >
                    {cashFlowChartData.length > 0 ? (
                      <LazySavingsLineChart data={cashFlowChartData} height={260} />
                    ) : (
                      <EmptyState
                        title="No cash flow activity"
                        description="Cash flow will appear once transactions are posted."
                      />
                    )}
                  </FinancialChartCard>
                </div>
              </div>
            </section>

            {/* Recent Transactions & Budget Overview */}
            <section aria-label="Ledger and budgets">
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] sm:p-6 lg:col-span-7">
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="text-h3 text-text-primary">
                        Recent Transactions
                      </h2>
                      <p className="mt-0.5 text-caption text-text-secondary">
                        Showing {mappedTransactions.length} of{" "}
                        {recentTransactions?.total_items ?? 0} in period
                      </p>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={<ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />}
                      onClick={() =>
                        setSortOrder((prev) => (prev === "desc" ? "asc" : "desc"))
                      }
                    >
                      {sortOrder === "desc" ? "Newest first" : "Oldest first"}
                    </Button>
                  </div>
                  <TransactionTable transactions={mappedTransactions} />
                </div>

                <div className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] sm:p-6 lg:col-span-5">
                  <div className="mb-4 flex items-center justify-between gap-2">
                    <div>
                      <h2 className="text-h3 text-text-primary">
                        Budget Overview
                      </h2>
                      <p className="mt-0.5 text-caption text-text-secondary">
                        Target month: {budgetOverview?.month ?? "—"}
                      </p>
                    </div>
                  </div>

                  {budgetOverview && budgetOverview.items.length > 0 ? (
                    <div className="flex flex-col gap-3">
                      {budgetOverview.items.map((b) => (
                        <BudgetProgress
                          key={b.budget_id}
                          category={b.category_name}
                          spent={minorToDisplayNumber(b.spent_minor, budgetOverview.minor_unit_exponent)}
                          limit={minorToDisplayNumber(b.limit_minor, budgetOverview.minor_unit_exponent)}
                          currency={budgetOverview.currency}
                        />
                      ))}
                    </div>
                  ) : (
                    <EmptyState
                      title="No budgets configured"
                      description="No budgets exist for this period yet. Budget management will be available in upcoming modules."
                    />
                  )}
                </div>
              </div>
            </section>
          </>
        ) : null}
      </PageTransition>
    </PageContainer>
  );
}
