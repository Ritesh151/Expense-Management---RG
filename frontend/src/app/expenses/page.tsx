"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowUpDown,
  ArrowUpRight,
  Award,
  CalendarClock,
  Eye,
  Pencil,
  Plus,
  Search,
  Tags,
  Trash2,
  TrendingDown,
} from "lucide-react";
import { FinancialChartCard } from "@/components/charts/financial-chart-card";
import { CategoryBadge } from "@/components/dashboard/category-badge";
import { CurrencyDisplay } from "@/components/dashboard/currency-display";
import { EmptyState } from "@/components/dashboard/empty-state";
import { StatCard } from "@/components/dashboard/stat-card";
import { EXPENSE_PAYMENT_METHODS } from "@/components/features/expenses/expense-form";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ConfirmationDialog } from "@/components/feedback/confirmation-dialog";
import { ErrorState } from "@/components/feedback/error-state";
import { Modal } from "@/components/feedback/modal";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { IconButton } from "@/components/ui/icon-button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  LazyCategoryDonutChart,
  LazySpendingTrendAreaChart,
} from "@/features/dashboard/dashboard-charts";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import {
  formatCompactDate,
  formatMinorCurrency,
  minorToDisplayNumber,
} from "@/lib/format";
import { expenseService } from "@/services/expense-service";
import type {
  ExpenseAnalyticsData,
  ExpenseCategory,
  ExpenseListResponse,
  ExpenseRecord,
  ExpenseSummaryData,
} from "@/types/expense";
import type { IncomeAccountOption } from "@/types/income";

export default function ExpensesPage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [summary, setSummary] = React.useState<ExpenseSummaryData | null>(null);
  const [analytics, setAnalytics] = React.useState<ExpenseAnalyticsData | null>(null);
  const [listData, setListData] = React.useState<ExpenseListResponse | null>(null);
  const [categories, setCategories] = React.useState<ExpenseCategory[]>([]);
  const [accounts, setAccounts] = React.useState<IncomeAccountOption[]>([]);

  const [searchQ, setSearchQ] = React.useState("");
  const [filterCategory, setFilterCategory] = React.useState("");
  const [filterAccount, setFilterAccount] = React.useState("");
  const [filterMethod, setFilterMethod] = React.useState("");
  const [filterTag, setFilterTag] = React.useState("");
  const [sortOrder, setSortOrder] = React.useState<"asc" | "desc">("desc");
  const [page, setPage] = React.useState(1);
  const [refreshTick, setRefreshTick] = React.useState(0);

  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = React.useState<ExpenseRecord | null>(null);
  const [deleting, setDeleting] = React.useState(false);

  const [categoryModalOpen, setCategoryModalOpen] = React.useState(false);
  const [newCategoryName, setNewCategoryName] = React.useState("");
  const [creatingCat, setCreatingCat] = React.useState(false);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      expenseService.getSummary(),
      expenseService.getAnalytics(),
      expenseService.list({
        q: searchQ || undefined,
        category_id: filterCategory || undefined,
        account_id: filterAccount || undefined,
        payment_method: filterMethod || undefined,
        tag: filterTag || undefined,
        sort_order: sortOrder,
        page,
        page_size: 10,
      }),
      expenseService.listCategories(),
      expenseService.listAccounts(),
    ])
      .then(([sum, ana, list, cats, accts]) => {
        if (cancelled) return;
        setSummary(sum);
        setAnalytics(ana);
        setListData(list);
        setCategories(cats.categories);
        setAccounts(accts.accounts);
        setError(null);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Unable to load expense data.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [searchQ, filterCategory, filterAccount, filterMethod, filterTag, sortOrder, page, refreshTick]);

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await expenseService.remove(deleteTarget.id);
      pushToast({
        title: "Expense deleted",
        description: `"${deleteTarget.title}" was reversed and archived.`,
        variant: "success",
      });
      setDeleteTarget(null);
      setRefreshTick((t) => t + 1);
    } catch (err) {
      pushToast({
        title: "Delete failed",
        description:
          err instanceof ApiClientError ? err.message : "Could not delete expense.",
        variant: "error",
      });
    } finally {
      setDeleting(false);
    }
  };

  const handleCreateCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCategoryName.trim()) return;
    setCreatingCat(true);
    try {
      await expenseService.createCategory({ name: newCategoryName.trim() });
      setNewCategoryName("");
      setCategoryModalOpen(false);
      pushToast({
        title: "Category created",
        description: "Your custom expense category is ready.",
        variant: "success",
      });
      setRefreshTick((t) => t + 1);
    } catch (err) {
      pushToast({
        title: "Category error",
        description:
          err instanceof ApiClientError ? err.message : "Could not create category.",
        variant: "error",
      });
    } finally {
      setCreatingCat(false);
    }
  };

  const exp = summary?.minor_unit_exponent ?? 2;
  const currency = summary?.currency ?? "USD";

  const monthlyTrendData = React.useMemo(
    () =>
      (analytics?.monthly_series ?? []).map((p) => ({
        month: p.label,
        income: 0,
        expenses: minorToDisplayNumber(p.amount_minor, analytics?.minor_unit_exponent ?? 2),
        savings: 0,
      })),
    [analytics],
  );

  const categoryChartData = React.useMemo(
    () =>
      (analytics?.category_spending ?? []).map((c) => ({
        name: `${c.label} (${c.percentage.toFixed(1)}%)`,
        value: minorToDisplayNumber(c.amount_minor, analytics?.minor_unit_exponent ?? 2),
        color: c.color,
      })),
    [analytics],
  );

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Expense Management"
              description="Track daily expenses, receipts, payment methods, and recurring bills"
              actions={
                <>
                  <Button
                    variant="secondary"
                    leftIcon={<Tags className="h-4 w-4" aria-hidden="true" />}
                    onClick={() => setCategoryModalOpen(true)}
                  >
                    New Category
                  </Button>
                  <Link href="/expenses/recurring">
                    <Button
                      variant="secondary"
                      leftIcon={<CalendarClock className="h-4 w-4" aria-hidden="true" />}
                    >
                      Recurring
                    </Button>
                  </Link>
                  <Link href="/expenses/new">
                    <Button
                      leftIcon={<Plus className="h-4 w-4" aria-hidden="true" />}
                    >
                      Add Expense
                    </Button>
                  </Link>
                </>
              }
            />

            {loading && !summary ? (
              <div className="flex flex-col gap-6">
                <ResponsiveGrid cols={4}>
                  <Skeleton variant="card" />
                  <Skeleton variant="card" />
                  <Skeleton variant="card" />
                  <Skeleton variant="card" />
                </ResponsiveGrid>
                <Skeleton variant="card" className="h-64" />
              </div>
            ) : error ? (
              <ErrorState
                message={error}
                onRetry={() => setRefreshTick((t) => t + 1)}
              />
            ) : summary ? (
              <>
                <ResponsiveGrid cols={4} className="mb-6">
                  <StatCard
                    label="Total Expenses"
                    value={minorToDisplayNumber(summary.total_expenses_minor, exp)}
                    currency={currency}
                    deltaLabel={`Today: ${formatMinorCurrency(summary.today_expenses_minor, currency, exp)}`}
                    tone="expense"
                    icon={<ArrowUpRight className="h-5 w-5" aria-hidden="true" />}
                  />
                  <StatCard
                    label="This Month"
                    value={minorToDisplayNumber(summary.current_month_expenses_minor, exp)}
                    currency={currency}
                    deltaLabel={
                      summary.month_over_month_percent !== null
                        ? `${summary.month_over_month_percent >= 0 ? "+" : ""}${summary.month_over_month_percent.toFixed(1)}% vs last month`
                        : "Current month"
                    }
                    trend={
                      summary.month_over_month_percent === null
                        ? "neutral"
                        : summary.month_over_month_percent <= 0
                          ? "up"
                          : "down"
                    }
                    tone="expense"
                    icon={<TrendingDown className="h-5 w-5" aria-hidden="true" />}
                  />
                  <StatCard
                    label="Avg Daily Spend"
                    value={minorToDisplayNumber(summary.average_daily_spending_minor, exp)}
                    currency={currency}
                    deltaLabel={`Prev month: ${formatMinorCurrency(summary.previous_month_expenses_minor, currency, exp)}`}
                    tone="accent"
                  />
                  <StatCard
                    label="Top Category"
                    value={minorToDisplayNumber(summary.highest_spending_category_minor, exp)}
                    currency={currency}
                    deltaLabel={summary.highest_spending_category ?? "No expenses yet"}
                    tone="accent"
                    icon={<Award className="h-5 w-5" aria-hidden="true" />}
                  />
                </ResponsiveGrid>

                {/* Analytics Charts */}
                <div className="mb-6 grid grid-cols-1 gap-5 lg:grid-cols-12">
                  <div className="lg:col-span-7">
                    <FinancialChartCard
                      title="Monthly Expense Trend"
                      subtitle="Net spending across months"
                      srSummary={`Monthly expenses across ${monthlyTrendData.length} months.`}
                    >
                      {monthlyTrendData.length > 0 ? (
                        <LazySpendingTrendAreaChart data={monthlyTrendData} />
                      ) : (
                        <EmptyState
                          title="No expense trend data"
                          description="Log your first expense to see monthly spending patterns."
                        />
                      )}
                    </FinancialChartCard>
                  </div>
                  <div className="lg:col-span-5">
                    <FinancialChartCard
                      title="Category Spending"
                      subtitle="Distribution by expense category"
                      srSummary={`Expense breakdown across ${categoryChartData.length} categories.`}
                    >
                      {categoryChartData.length > 0 ? (
                        <LazyCategoryDonutChart data={categoryChartData} />
                      ) : (
                        <EmptyState
                          title="No category breakdown"
                          description="Category distribution will appear as expenses are recorded."
                        />
                      )}
                    </FinancialChartCard>
                  </div>
                </div>

                {/* History & Advanced Filters */}
                <section className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] sm:p-6">
                  <div className="mb-4 flex flex-col gap-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h2 className="text-h3 text-text-primary">Expense History</h2>
                        <p className="text-caption text-text-secondary">
                          {listData?.total_items ?? 0} record(s) found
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

                    <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
                      <Input
                        type="search"
                        placeholder="Search title or merchant..."
                        value={searchQ}
                        onChange={(e) => {
                          setPage(1);
                          setSearchQ(e.target.value);
                        }}
                        leftElement={<Search className="h-4 w-4" aria-hidden="true" />}
                      />
                      <Select
                        aria-label="Filter by category"
                        value={filterCategory}
                        onChange={(e) => {
                          setPage(1);
                          setFilterCategory(e.target.value);
                        }}
                        options={[
                          { label: "All Categories", value: "" },
                          ...categories.map((c) => ({ label: c.name, value: c.id })),
                        ]}
                      />
                      <Select
                        aria-label="Filter by account"
                        value={filterAccount}
                        onChange={(e) => {
                          setPage(1);
                          setFilterAccount(e.target.value);
                        }}
                        options={[
                          { label: "All Accounts", value: "" },
                          ...accounts.map((a) => ({ label: a.name, value: a.id })),
                        ]}
                      />
                      <Select
                        aria-label="Filter by payment method"
                        value={filterMethod}
                        onChange={(e) => {
                          setPage(1);
                          setFilterMethod(e.target.value);
                        }}
                        options={[
                          { label: "All Methods", value: "" },
                          ...EXPENSE_PAYMENT_METHODS,
                        ]}
                      />
                      <Input
                        placeholder="Filter by tag..."
                        value={filterTag}
                        onChange={(e) => {
                          setPage(1);
                          setFilterTag(e.target.value);
                        }}
                      />
                    </div>
                  </div>

                  {!listData || listData.items.length === 0 ? (
                    <EmptyState
                      title="No expense records"
                      description="Record daily expenses, bills, or receipts to track your spending."
                      action={
                        <Link href="/expenses/new">
                          <Button>Add Expense</Button>
                        </Link>
                      }
                    />
                  ) : (
                    <>
                      <div className="overflow-x-auto rounded-[var(--radius-md)] border border-border-default">
                        <table className="w-full border-collapse text-left">
                          <thead>
                            <tr className="border-b border-border-default bg-bg-ivory text-caption text-text-secondary">
                              <th className="px-4 py-3 font-medium">Title</th>
                              <th className="px-4 py-3 font-medium">Category</th>
                              <th className="px-4 py-3 font-medium">Merchant</th>
                              <th className="px-4 py-3 font-medium">Account</th>
                              <th className="px-4 py-3 font-medium">Date</th>
                              <th className="px-4 py-3 text-right font-medium">Amount</th>
                              <th className="px-4 py-3 text-right font-medium">Actions</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border-default">
                            {listData.items.map((item) => (
                              <tr key={item.id} className="hover:bg-bg-ivory/70">
                                <td className="px-4 py-3 text-small font-medium text-text-primary">
                                  {item.title}
                                </td>
                                <td className="px-4 py-3">
                                  <CategoryBadge label={item.category_name} tone="expense" />
                                </td>
                                <td className="px-4 py-3 text-small text-text-secondary">
                                  {item.merchant ?? "—"}
                                </td>
                                <td className="px-4 py-3 text-small text-text-secondary">
                                  {item.account_name}
                                </td>
                                <td className="text-numeric px-4 py-3 text-small text-text-secondary">
                                  {formatCompactDate(item.occurred_at)}
                                </td>
                                <td className="px-4 py-3 text-right">
                                  <CurrencyDisplay
                                    amount={minorToDisplayNumber(
                                      item.amount_minor,
                                      item.minor_unit_exponent,
                                    )}
                                    currency={item.currency}
                                    type="expense"
                                    showSign
                                    showIcon
                                  />
                                </td>
                                <td className="px-4 py-3 text-right">
                                  <div className="inline-flex items-center gap-1">
                                    <IconButton
                                      aria-label={`View ${item.title}`}
                                      size="sm"
                                      onClick={() => router.push(`/expenses/${item.id}`)}
                                    >
                                      <Eye className="h-4 w-4" aria-hidden="true" />
                                    </IconButton>
                                    <IconButton
                                      aria-label={`Edit ${item.title}`}
                                      size="sm"
                                      onClick={() => router.push(`/expenses/${item.id}/edit`)}
                                    >
                                      <Pencil className="h-4 w-4" aria-hidden="true" />
                                    </IconButton>
                                    <IconButton
                                      aria-label={`Delete ${item.title}`}
                                      size="sm"
                                      variant="danger"
                                      onClick={() => setDeleteTarget(item)}
                                    >
                                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                                    </IconButton>
                                  </div>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      <div className="mt-4 flex items-center justify-between text-small text-text-secondary">
                        <span>
                          Page {listData.page} of {listData.total_pages}
                        </span>
                        <div className="flex items-center gap-2">
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={page <= 1}
                            onClick={() => setPage((p) => Math.max(1, p - 1))}
                          >
                            Previous
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={page >= listData.total_pages}
                            onClick={() => setPage((p) => p + 1)}
                          >
                            Next
                          </Button>
                        </div>
                      </div>
                    </>
                  )}
                </section>
              </>
            ) : null}

            <ConfirmationDialog
              open={Boolean(deleteTarget)}
              onClose={() => setDeleteTarget(null)}
              onConfirm={() => void handleDelete()}
              title="Delete expense transaction?"
              description={
                deleteTarget
                  ? `"${deleteTarget.title}" will be reversed and removed from active totals while preserving audit history.`
                  : ""
              }
              confirmLabel="Delete expense"
              variant="danger"
              isLoading={deleting}
            />

            <Modal
              open={categoryModalOpen}
              onClose={() => setCategoryModalOpen(false)}
              title="New Expense Category"
              description="Create a custom category for organizing your expenses."
            >
              <form onSubmit={handleCreateCategory} className="flex flex-col gap-4">
                <Input
                  label="Category name"
                  placeholder="e.g., Coworking"
                  value={newCategoryName}
                  onChange={(e) => setNewCategoryName(e.target.value)}
                  required
                />
                <div className="flex justify-end gap-2">
                  <Button
                    variant="secondary"
                    onClick={() => setCategoryModalOpen(false)}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" isLoading={creatingCat}>
                    Create Category
                  </Button>
                </div>
              </form>
            </Modal>
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
