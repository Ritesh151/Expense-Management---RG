"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  BarChart3,
  Bell,
  Check,
  Copy,
  Eye,
  Pencil,
  PieChart,
  Plus,
  Search,
  Settings,
  TrendingUp,
} from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { StatCard } from "@/components/dashboard/stat-card";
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
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { IconButton } from "@/components/ui/icon-button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/hooks/use-toast";
import {
  formatCompactDate,
  formatMinorCurrency,
  minorToDisplayNumber,
} from "@/lib/format";
import {
  duplicateBudget,
  fetchBudgetAlerts,
  fetchBudgets,
  fetchBudgetSettings,
  markBudgetAlertRead,
  updateBudgetSettings,
} from "@/services/budget-service";
import {
  BUDGET_TYPE_LABELS,
  type BudgetAlertItem,
  type BudgetItem,
  type BudgetListResponse,
  type BudgetSettingsItem,
  type BudgetStatus,
  type BudgetType,
  type RolloverPolicy,
} from "@/types/budgets";

export default function BudgetsDashboardPage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [data, setData] = React.useState<BudgetListResponse | null>(null);
  const [alerts, setAlerts] = React.useState<BudgetAlertItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<BudgetStatus | "">("");
  const [typeFilter, setTypeFilter] = React.useState<BudgetType | "">("");
  const [page, setPage] = React.useState(1);

  const [dupTarget, setDupTarget] = React.useState<BudgetItem | null>(null);
  const [duplicating, setDuplicating] = React.useState(false);

  const [settingsOpen, setSettingsOpen] = React.useState(false);
  const [settings, setSettings] = React.useState<BudgetSettingsItem | null>(null);
  const [savingSettings, setSavingSettings] = React.useState(false);

  const reloadDashboard = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [listRes, alertList] = await Promise.all([
        fetchBudgets({
          status: statusFilter || undefined,
          budget_type: typeFilter || undefined,
          q: search || undefined,
          page,
          page_size: 12,
        }),
        fetchBudgetAlerts(true),
      ]);
      setData(listRes);
      setAlerts(alertList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load budgets.");
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, typeFilter]);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchBudgets({
        status: statusFilter || undefined,
        budget_type: typeFilter || undefined,
        q: search || undefined,
        page,
        page_size: 12,
      }),
      fetchBudgetAlerts(true),
    ])
      .then(([listRes, alertList]) => {
        if (!cancelled) {
          setData(listRes);
          setAlerts(alertList);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load budgets.");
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
  }, [page, search, statusFilter, typeFilter]);

  const handleOpenSettings = async () => {
    try {
      const s = await fetchBudgetSettings();
      setSettings(s);
      setSettingsOpen(true);
    } catch (err) {
      pushToast({
        title: "Failed to load settings",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    }
  };

  const handleSaveSettings = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!settings) return;
    setSavingSettings(true);
    try {
      const updated = await updateBudgetSettings(settings);
      setSettings(updated);
      setSettingsOpen(false);
      pushToast({ title: "Budget settings saved", variant: "success" });
      await reloadDashboard();
    } catch (err) {
      pushToast({
        title: "Failed to save settings",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    } finally {
      setSavingSettings(false);
    }
  };

  const handleConfirmDuplicate = async () => {
    if (!dupTarget) return;
    setDuplicating(true);
    try {
      const created = await duplicateBudget(dupTarget.id, {
        apply_rollover: dupTarget.rollover_policy !== "none",
      });
      pushToast({
        title: "Budget duplicated",
        description: `${created.name} created for the next period.`,
        variant: "success",
      });
      setDupTarget(null);
      await reloadDashboard();
    } catch (err) {
      pushToast({
        title: "Duplicate failed",
        description: err instanceof Error ? err.message : "Could not duplicate budget.",
        variant: "error",
      });
    } finally {
      setDuplicating(false);
    }
  };

  const handleDismissAlert = async (alertId: string) => {
    try {
      await markBudgetAlertRead(alertId);
      setAlerts((prev) => prev.filter((a) => a.id !== alertId));
    } catch (err) {
      pushToast({
        title: "Could not mark alert read",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Budgets"
              description="Track monthly, weekly, yearly, custom, and category-wise spending limits in real time."
              actions={
                <div className="flex flex-wrap items-center gap-2.5">
                  <Button variant="secondary" onClick={handleOpenSettings}>
                    <Settings className="mr-2 h-4 w-4" />
                    Settings
                  </Button>
                  <Link href="/budgets/analytics">
                    <Button variant="secondary">
                      <BarChart3 className="mr-2 h-4 w-4" />
                      Analytics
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

            {alerts.length > 0 && (
              <div className="mb-6 rounded-xl border border-border-subtle bg-surface-card p-4 shadow-xs">
                <div className="flex items-center gap-2 text-small font-semibold text-text-primary">
                  <Bell className="h-4 w-4 text-accent-primary" />
                  <span>Unread Budget Alerts ({alerts.length})</span>
                </div>
                <div className="mt-3 space-y-2">
                  {alerts.slice(0, 4).map((alert) => (
                    <div
                      key={alert.id}
                      className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface-subtle px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="flex items-center gap-2.5">
                        <Badge
                          variant={
                            alert.alert_type === "exceeded" ? "expense" : "warning"
                          }
                        >
                          {alert.threshold_pct > 0
                            ? `${alert.threshold_pct}%`
                            : "Completed"}
                        </Badge>
                        <span className="text-small text-text-primary">
                          {alert.message}
                        </span>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleDismissAlert(alert.id)}
                      >
                        <Check className="mr-1 h-3.5 w-3.5" />
                        Dismiss
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {loading && !data ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={4}>
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                </ResponsiveGrid>
                <ResponsiveGrid cols={3}>
                  <Skeleton className="h-48 rounded-xl" />
                  <Skeleton className="h-48 rounded-xl" />
                  <Skeleton className="h-48 rounded-xl" />
                </ResponsiveGrid>
              </div>
            ) : error ? (
              <ErrorState
                title="Could not load budgets"
                message={error}
                onRetry={reloadDashboard}
              />
            ) : data ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={4}>
                  <StatCard
                    label="Total Budget"
                    value={minorToDisplayNumber(
                      data.summary.total_budget_minor,
                      data.summary.minor_unit_exponent,
                    )}
                    currency={data.summary.currency}
                    tone="accent"
                    icon={<PieChart className="h-4 w-4" />}
                    deltaLabel={`${data.summary.active_count} active · ${data.summary.upcoming_count} upcoming`}
                  />
                  <StatCard
                    label="Total Spent"
                    value={minorToDisplayNumber(
                      data.summary.total_spent_minor,
                      data.summary.minor_unit_exponent,
                    )}
                    currency={data.summary.currency}
                    tone="expense"
                    icon={<TrendingUp className="h-4 w-4" />}
                    deltaLabel={`${data.summary.overall_utilization_pct.toFixed(1)}% utilized`}
                  />
                  <StatCard
                    label="Remaining Budget"
                    value={minorToDisplayNumber(
                      data.summary.total_remaining_minor,
                      data.summary.minor_unit_exponent,
                    )}
                    currency={data.summary.currency}
                    tone={
                      data.summary.total_remaining_minor < 0 ? "expense" : "income"
                    }
                    deltaLabel={`${data.summary.completed_count} completed`}
                  />
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div className="flex items-center justify-between text-caption font-medium text-text-secondary">
                      <span>Overspent Budgets</span>
                      <AlertTriangle className="h-4 w-4 text-expense" />
                    </div>
                    <p className="mt-3 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {data.summary.overspent_count}
                    </p>
                    <p className="mt-1 text-caption text-text-muted">
                      Overall utilization {data.summary.overall_utilization_pct.toFixed(1)}%
                    </p>
                  </div>
                </ResponsiveGrid>

                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="relative w-full sm:w-72">
                    <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-text-muted" />
                    <Input
                      value={search}
                      onChange={(e) => {
                        setSearch(e.target.value);
                        setPage(1);
                      }}
                      placeholder="Search budgets..."
                      className="pl-9"
                    />
                  </div>
                  <div className="flex flex-wrap gap-2.5">
                    <Select
                      value={statusFilter}
                      onChange={(e) => {
                        setStatusFilter(e.target.value as BudgetStatus | "");
                        setPage(1);
                      }}
                      options={[
                        { label: "All Statuses", value: "" },
                        { label: "Active", value: "active" },
                        { label: "Upcoming", value: "upcoming" },
                        { label: "Completed", value: "completed" },
                        { label: "Archived", value: "archived" },
                      ]}
                    />
                    <Select
                      value={typeFilter}
                      onChange={(e) => {
                        setTypeFilter(e.target.value as BudgetType | "");
                        setPage(1);
                      }}
                      options={[
                        { label: "All Types", value: "" },
                        { label: "Monthly", value: "monthly" },
                        { label: "Weekly", value: "weekly" },
                        { label: "Yearly", value: "yearly" },
                        { label: "Category", value: "category" },
                        { label: "Overall", value: "overall" },
                        { label: "Custom", value: "custom" },
                      ]}
                    />
                  </div>
                </div>

                {data.items.length === 0 ? (
                  <EmptyState
                    title="No budgets found"
                    description="Create a monthly, category-wise, or custom budget to monitor your spending."
                    action={
                      <Link href="/budgets/create">
                        <Button>Create Budget</Button>
                      </Link>
                    }
                  />
                ) : (
                  <>
                    <ResponsiveGrid cols={3}>
                      {data.items.map((budget) => {
                        const barWidth = Math.min(100, Math.max(0, budget.utilization_pct));
                        const statusVariant =
                          budget.effective_status === "active"
                            ? budget.is_overspent
                              ? "expense"
                              : "income"
                            : budget.effective_status === "upcoming"
                              ? "info"
                              : budget.effective_status === "archived"
                                ? "warning"
                                : "neutral";

                        return (
                          <div
                            key={budget.id}
                            className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs transition-colors hover:border-border-strong"
                          >
                            <div>
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <h3 className="text-body font-semibold text-text-primary">
                                    {budget.name}
                                  </h3>
                                  <p className="text-caption text-text-secondary">
                                    {BUDGET_TYPE_LABELS[budget.budget_type]} ·{" "}
                                    {formatCompactDate(budget.start_date)} –{" "}
                                    {formatCompactDate(budget.end_date)}
                                  </p>
                                </div>
                                <Badge variant={statusVariant}>
                                  {budget.is_overspent && budget.effective_status === "active"
                                    ? "Overspent"
                                    : budget.effective_status}
                                </Badge>
                              </div>

                              {budget.categories.length > 0 && (
                                <div className="mt-3 flex flex-wrap gap-1.5">
                                  {budget.categories.slice(0, 3).map((cat) => (
                                    <span
                                      key={cat.id}
                                      className="inline-flex items-center gap-1.5 rounded-full border border-border-subtle bg-surface-subtle px-2.5 py-0.5 text-caption text-text-secondary"
                                    >
                                      <span
                                        className="h-2 w-2 rounded-full"
                                        style={{ backgroundColor: cat.color }}
                                      />
                                      {cat.name}
                                    </span>
                                  ))}
                                  {budget.categories.length > 3 && (
                                    <span className="text-caption text-text-muted">
                                      +{budget.categories.length - 3} more
                                    </span>
                                  )}
                                </div>
                              )}

                              <div className="mt-4 space-y-2">
                                <div className="flex items-baseline justify-between font-mono tabular-nums">
                                  <span className="text-small font-semibold text-text-primary">
                                    {formatMinorCurrency(
                                      budget.spent_minor,
                                      budget.currency,
                                      budget.minor_unit_exponent,
                                    )}
                                  </span>
                                  <span className="text-caption text-text-secondary">
                                    of{" "}
                                    {formatMinorCurrency(
                                      budget.effective_limit_minor,
                                      budget.currency,
                                      budget.minor_unit_exponent,
                                    )}
                                  </span>
                                </div>

                                <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted">
                                  <div
                                    className={`h-full rounded-full transition-all ${
                                      budget.is_overspent
                                        ? "bg-expense"
                                        : budget.utilization_pct >= 85
                                          ? "bg-warning"
                                          : "bg-accent-primary"
                                    }`}
                                    style={{ width: `${barWidth}%` }}
                                  />
                                </div>

                                <div className="flex items-center justify-between text-caption">
                                  <span
                                    className={`font-mono tabular-nums ${
                                      budget.remaining_minor < 0
                                        ? "text-danger-text"
                                        : "text-text-secondary"
                                    }`}
                                  >
                                    {budget.remaining_minor < 0 ? "Over by " : "Remaining: "}
                                    {formatMinorCurrency(
                                      Math.abs(budget.remaining_minor),
                                      budget.currency,
                                      budget.minor_unit_exponent,
                                    )}
                                  </span>
                                  <span className="font-mono font-medium tabular-nums text-text-primary">
                                    {budget.utilization_pct.toFixed(1)}%
                                  </span>
                                </div>
                              </div>
                            </div>

                            <div className="mt-4 flex items-center justify-between border-t border-border-subtle pt-3">
                              <div className="flex items-center gap-1">
                                <IconButton
                                  aria-label={`View ${budget.name}`}
                                  onClick={() => router.push(`/budgets/${budget.id}`)}
                                >
                                  <Eye className="h-4 w-4" />
                                </IconButton>
                                <IconButton
                                  aria-label={`Edit ${budget.name}`}
                                  onClick={() => router.push(`/budgets/${budget.id}/edit`)}
                                >
                                  <Pencil className="h-4 w-4" />
                                </IconButton>
                                <IconButton
                                  aria-label={`Duplicate ${budget.name}`}
                                  onClick={() => setDupTarget(budget)}
                                >
                                  <Copy className="h-4 w-4" />
                                </IconButton>
                              </div>
                              <Link
                                href={`/budgets/${budget.id}`}
                                className="text-caption font-medium text-accent-primary hover:underline"
                              >
                                Details &rarr;
                              </Link>
                            </div>
                          </div>
                        );
                      })}
                    </ResponsiveGrid>

                    {data.total_pages > 1 && (
                      <div className="flex items-center justify-between border-t border-border-subtle pt-4">
                        <span className="text-caption text-text-secondary">
                          Page {data.page} of {data.total_pages} ({data.total_items} budgets)
                        </span>
                        <div className="flex gap-2">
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
                            disabled={page >= data.total_pages}
                            onClick={() => setPage((p) => p + 1)}
                          >
                            Next
                          </Button>
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>

        <ConfirmationDialog
          open={Boolean(dupTarget)}
          onClose={() => setDupTarget(null)}
          onConfirm={handleConfirmDuplicate}
          title={`Duplicate "${dupTarget?.name ?? ""}"?`}
          description={
            dupTarget && dupTarget.rollover_policy !== "none"
              ? `Creates a copy for the next period and applies its '${dupTarget.rollover_policy}' rollover policy.`
              : "Creates a copy of this budget for the next period."
          }
          confirmLabel="Duplicate"
          isLoading={duplicating}
        />

        <Modal
          open={settingsOpen}
          onClose={() => setSettingsOpen(false)}
          title="Budget Preferences"
          description="Configure default currency, thresholds, rollover policy, and timezone."
        >
          {settings && (
            <form onSubmit={handleSaveSettings} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Select
                  label="Default Budget Currency"
                  value={settings.default_budget_currency}
                  onChange={(e) =>
                    setSettings({ ...settings, default_budget_currency: e.target.value })
                  }
                  options={[
                    { label: "USD", value: "USD" },
                    { label: "INR", value: "INR" },
                    { label: "EUR", value: "EUR" },
                    { label: "GBP", value: "GBP" },
                  ]}
                />
                <Select
                  label="Default Rollover Policy"
                  value={settings.default_rollover_policy}
                  onChange={(e) =>
                    setSettings({
                      ...settings,
                      default_rollover_policy: e.target.value as RolloverPolicy,
                    })
                  }
                  options={[
                    { label: "None", value: "none" },
                    { label: "Carry Unused", value: "carry_unused" },
                    { label: "Carry All", value: "carry_all" },
                  ]}
                />
                <Select
                  label="Week Starts On"
                  value={settings.week_starts_on}
                  onChange={(e) =>
                    setSettings({
                      ...settings,
                      week_starts_on: e.target.value as "monday" | "sunday",
                    })
                  }
                  options={[
                    { label: "Monday", value: "monday" },
                    { label: "Sunday", value: "sunday" },
                  ]}
                />
                <Input
                  label="Timezone (IANA)"
                  value={settings.timezone}
                  onChange={(e) =>
                    setSettings({ ...settings, timezone: e.target.value })
                  }
                  placeholder="UTC or Asia/Kolkata"
                />
              </div>

              <Checkbox
                label="Enable budget threshold notifications"
                checked={settings.budget_notifications_enabled}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    budget_notifications_enabled: e.target.checked,
                  })
                }
              />

              <div className="flex justify-end gap-3 pt-2">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setSettingsOpen(false)}
                  disabled={savingSettings}
                >
                  Cancel
                </Button>
                <Button type="submit" disabled={savingSettings}>
                  {savingSettings ? "Saving..." : "Save Preferences"}
                </Button>
              </div>
            </form>
          )}
        </Modal>
      </AppShell>
    </ProtectedRoute>
  );
}
