"use client";

import * as React from "react";
import {
  ArrowDownLeft,
  ArrowUpRight,
  PiggyBank,
  Plus,
  Wallet,
} from "lucide-react";
import { FinancialChartCard } from "@/components/charts/financial-chart-card";
import { BudgetProgress } from "@/components/dashboard/budget-progress";
import { StatCard } from "@/components/dashboard/stat-card";
import { TransactionTable } from "@/components/dashboard/transaction-table";
import { Modal } from "@/components/feedback/modal";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { StaggerGroup, StaggerItem } from "@/components/motion/stagger-section";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  LazyCategoryDonutChart,
  LazyIncomeExpenseBarChart,
  LazySpendingTrendAreaChart,
} from "@/features/dashboard/dashboard-charts";
import {
  DEMO_BUDGETS,
  DEMO_CASH_FLOW,
  DEMO_CATEGORY_DISTRIBUTION,
  DEMO_SUMMARY_STATS,
  DEMO_TRANSACTIONS,
} from "@/features/dashboard/demo-data";
import { useToast } from "@/hooks/use-toast";

export function DashboardPreview() {
  const [previewModalOpen, setPreviewModalOpen] = React.useState(false);
  const { pushToast } = useToast();

  const currentDateLabel = React.useMemo(
    () =>
      new Intl.DateTimeFormat("en-US", {
        weekday: "long",
        month: "long",
        day: "numeric",
        year: "numeric",
      }).format(new Date("2026-12-05T10:00:00Z")),
    [],
  );

  return (
    <PageContainer>
      <PageTransition>
        {/* Welcome Section */}
        <PageHeader
          title="Good morning, Alex"
          description={`${currentDateLabel} · Monthly cash flow is positive with a 42.8% savings rate.`}
          badge={<Badge variant="accent">Demonstration Preview</Badge>}
          actions={
            <Button
              leftIcon={<Plus className="h-4 w-4" aria-hidden="true" />}
              onClick={() => setPreviewModalOpen(true)}
            >
              Add Transaction
            </Button>
          }
        />

        {/* Summary KPI Cards */}
        <section aria-label="Financial summary" className="mb-6">
          <StaggerGroup>
            <ResponsiveGrid cols={4}>
              <StaggerItem>
                <StatCard
                  label="Total Balance"
                  value={DEMO_SUMMARY_STATS.totalBalance}
                  deltaLabel="+4.2% vs last month"
                  trend="up"
                  tone="accent"
                  isDemo
                  icon={<Wallet className="h-5 w-5" aria-hidden="true" />}
                />
              </StaggerItem>
              <StaggerItem>
                <StatCard
                  label="Total Income"
                  value={DEMO_SUMMARY_STATS.monthlyIncome}
                  deltaLabel="+3.8% vs last month"
                  trend="up"
                  tone="income"
                  isDemo
                  icon={<ArrowDownLeft className="h-5 w-5" aria-hidden="true" />}
                />
              </StaggerItem>
              <StaggerItem>
                <StatCard
                  label="Total Expenses"
                  value={DEMO_SUMMARY_STATS.monthlyExpenses}
                  deltaLabel="+3.7% vs last month"
                  trend="down"
                  tone="expense"
                  isDemo
                  icon={<ArrowUpRight className="h-5 w-5" aria-hidden="true" />}
                />
              </StaggerItem>
              <StaggerItem>
                <StatCard
                  label="Savings"
                  value={DEMO_SUMMARY_STATS.monthlySavings}
                  deltaLabel="42.8% savings rate"
                  trend="up"
                  tone="accent"
                  isDemo
                  icon={<PiggyBank className="h-5 w-5" aria-hidden="true" />}
                />
              </StaggerItem>
            </ResponsiveGrid>
          </StaggerGroup>
        </section>

        {/* Analytics Charts Row */}
        <section aria-label="Financial analytics" className="mb-6">
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <FinancialChartCard
                title="Income vs Expenses"
                subtitle="Six-month cash flow comparison (Jul – Dec)"
                srSummary="Bar chart comparing monthly income and expenses from July to December. December income is $6,850 and expenses are $3,920.60."
                isDemo
              >
                <LazyIncomeExpenseBarChart data={DEMO_CASH_FLOW} />
              </FinancialChartCard>
            </div>

            <div className="lg:col-span-5">
              <FinancialChartCard
                title="Category Distribution"
                subtitle="December expense breakdown"
                srSummary="Donut chart showing December expense categories: Housing $1,650, Groceries $780, Utilities $580.60, Dining $490, and Transport $420."
                isDemo
              >
                <LazyCategoryDonutChart data={DEMO_CATEGORY_DISTRIBUTION} />
              </FinancialChartCard>
            </div>
          </div>
        </section>

        {/* Spending Trend + Budgets Row */}
        <section aria-label="Spending trend and budgets" className="mb-6">
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <FinancialChartCard
                title="Monthly Spending Trend"
                subtitle="Trajectory of total monthly expenses"
                srSummary="Area chart illustrating monthly expenses trending steadily around $3,700 to $4,120 over the last six months."
                isDemo
              >
                <LazySpendingTrendAreaChart data={DEMO_CASH_FLOW} />
              </FinancialChartCard>
            </div>

            <section
              aria-label="Budget utilization"
              className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] sm:p-6 lg:col-span-5"
            >
              <div className="mb-4 flex items-center justify-between gap-2">
                <div>
                  <h2 className="text-h3 text-text-primary">
                    Budget Utilization
                  </h2>
                  <p className="mt-0.5 text-caption text-text-secondary">
                    December spending limits
                  </p>
                </div>
                <Badge variant="neutral">Demo Data</Badge>
              </div>
              <div className="flex flex-col gap-3">
                {DEMO_BUDGETS.map((budget) => (
                  <BudgetProgress
                    key={budget.id}
                    category={budget.category}
                    spent={budget.spent}
                    limit={budget.limit}
                  />
                ))}
              </div>
            </section>
          </div>
        </section>

        {/* Recent Transactions */}
        <section
          aria-label="Recent transactions"
          className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] sm:p-6"
        >
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-h3 text-text-primary">Recent Transactions</h2>
              <p className="mt-0.5 text-caption text-text-secondary">
                Latest demonstration ledger activity
              </p>
            </div>
            <Badge variant="neutral">Demo Data</Badge>
          </div>
          <TransactionTable transactions={DEMO_TRANSACTIONS} />
        </section>

        {/* UI Preview Modal (no backend persistence) */}
        <Modal
          open={previewModalOpen}
          onClose={() => setPreviewModalOpen(false)}
          title="Add Transaction (UI Preview)"
          description="Demonstrates accessible modal, form controls, and toast feedback without database persistence."
          footer={
            <>
              <Button
                variant="secondary"
                onClick={() => setPreviewModalOpen(false)}
              >
                Cancel
              </Button>
              <Button
                onClick={() => {
                  setPreviewModalOpen(false);
                  pushToast({
                    title: "Preview Action Triggered",
                    description:
                      "Transaction form submission will connect to FastAPI in Phase 4+.",
                    variant: "success",
                  });
                }}
              >
                Preview Save
              </Button>
            </>
          }
        >
          <div className="flex flex-col gap-4">
            <Input
              label="Description"
              placeholder="e.g., Trader Joe's Groceries"
            />
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Input label="Amount" type="number" placeholder="0.00" />
              <Select
                label="Type"
                options={[
                  { label: "Expense", value: "expense" },
                  { label: "Income", value: "income" },
                ]}
              />
            </div>
          </div>
        </Modal>
      </PageTransition>
    </PageContainer>
  );
}
