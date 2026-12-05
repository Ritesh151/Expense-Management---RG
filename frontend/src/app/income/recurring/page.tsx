"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft, CalendarClock, Pause, Play, Plus, Trash2 } from "lucide-react";
import { CurrencyDisplay } from "@/components/dashboard/currency-display";
import { EmptyState } from "@/components/dashboard/empty-state";
import { parseDecimalToMinorUnits } from "@/components/features/income/income-form";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Modal } from "@/components/feedback/modal";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { IconButton } from "@/components/ui/icon-button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { formatCompactDate, minorToDisplayNumber } from "@/lib/format";
import { incomeService } from "@/services/income-service";
import type {
  IncomeAccountOption,
  IncomeCategory,
  RecurringFrequency,
  RecurringIncomeRecord,
} from "@/types/income";

export default function RecurringIncomePage() {
  const { pushToast } = useToast();

  const [items, setItems] = React.useState<RecurringIncomeRecord[]>([]);
  const [categories, setCategories] = React.useState<IncomeCategory[]>([]);
  const [accounts, setAccounts] = React.useState<IncomeAccountOption[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [refreshTick, setRefreshTick] = React.useState(0);

  const [modalOpen, setModalOpen] = React.useState(false);
  const [title, setTitle] = React.useState("");
  const [amountInput, setAmountInput] = React.useState("");
  const [categoryId, setCategoryId] = React.useState("");
  const [accountId, setAccountId] = React.useState("");
  const [frequency, setFrequency] = React.useState<RecurringFrequency>("monthly");
  const [startDate, setStartDate] = React.useState(() =>
    new Date().toISOString().slice(0, 10),
  );
  const [submitting, setSubmitting] = React.useState(false);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      incomeService.listRecurring(),
      incomeService.listCategories(),
      incomeService.listAccounts(),
    ])
      .then(([rec, cats, accts]) => {
        if (cancelled) return;
        setItems(rec.items);
        setCategories(cats.categories);
        setAccounts(accts.accounts);
        setCategoryId((prev) => prev || cats.categories[0]?.id || "");
        setAccountId((prev) => prev || accts.accounts[0]?.id || "");
        setError(null);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Unable to load recurring income schedules.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [refreshTick]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const acct = accounts.find((a) => a.id === accountId) ?? accounts[0];
    const minor = parseDecimalToMinorUnits(
      amountInput,
      acct?.minor_unit_exponent ?? 2,
    );
    if (!title.trim() || minor === null || !categoryId || !accountId) {
      pushToast({
        title: "Invalid schedule",
        description: "Provide a valid title, positive amount, category, and account.",
        variant: "error",
      });
      return;
    }

    setSubmitting(true);
    try {
      await incomeService.createRecurring({
        title: title.trim(),
        amount_minor: minor,
        category_id: categoryId,
        account_id: accountId,
        payment_method: "direct_deposit",
        frequency,
        custom_interval_days: 1,
        start_date: new Date(`${startDate}T09:00:00.000Z`).toISOString(),
      });
      setTitle("");
      setAmountInput("");
      setModalOpen(false);
      pushToast({
        title: "Schedule created",
        description: "Recurring income schedule is now active.",
        variant: "success",
      });
      setRefreshTick((t) => t + 1);
    } catch (err) {
      pushToast({
        title: "Create failed",
        description:
          err instanceof ApiClientError ? err.message : "Could not create schedule.",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Recurring Income"
              description="Automate predictable salary, retainer, and rental deposits"
              actions={
                <>
                  <Link href="/income">
                    <Button
                      variant="secondary"
                      leftIcon={<ArrowLeft className="h-4 w-4" aria-hidden="true" />}
                    >
                      Back to Income
                    </Button>
                  </Link>
                  <Button
                    leftIcon={<Plus className="h-4 w-4" aria-hidden="true" />}
                    onClick={() => setModalOpen(true)}
                  >
                    New Schedule
                  </Button>
                </>
              }
            />

            {loading ? (
              <Skeleton variant="card" className="h-64" />
            ) : error ? (
              <ErrorState
                message={error}
                onRetry={() => setRefreshTick((t) => t + 1)}
              />
            ) : items.length === 0 ? (
              <EmptyState
                title="No recurring income schedules"
                description="Set up monthly salary or weekly freelance schedules so income posts automatically."
                icon={<CalendarClock className="h-5 w-5" aria-hidden="true" />}
                action={
                  <Button onClick={() => setModalOpen(true)}>
                    Create Schedule
                  </Button>
                }
              />
            ) : (
              <div className="flex flex-col gap-3">
                {items.map((item) => (
                  <div
                    key={item.id}
                    className="flex flex-col justify-between gap-4 rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] sm:flex-row sm:items-center"
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-small font-semibold text-text-primary">
                          {item.title}
                        </p>
                        <Badge variant={item.is_active ? "income" : "neutral"}>
                          {item.is_active ? "Active" : "Paused"}
                        </Badge>
                        <Badge variant="accent" className="capitalize">
                          {item.frequency}
                        </Badge>
                      </div>
                      <p className="mt-1 text-caption text-text-secondary">
                        {item.category_name} · {item.account_name} · Next:{" "}
                        {formatCompactDate(item.next_occurrence)}
                      </p>
                    </div>

                    <div className="flex items-center gap-3">
                      <CurrencyDisplay
                        amount={minorToDisplayNumber(
                          item.amount_minor,
                          item.minor_unit_exponent,
                        )}
                        currency={item.currency}
                        type="income"
                        showSign
                      />
                      <IconButton
                        aria-label={item.is_active ? "Pause schedule" : "Resume schedule"}
                        size="sm"
                        variant="secondary"
                        onClick={async () => {
                          await incomeService.updateRecurring(item.id, {
                            is_active: !item.is_active,
                          });
                          setRefreshTick((t) => t + 1);
                        }}
                      >
                        {item.is_active ? (
                          <Pause className="h-4 w-4" aria-hidden="true" />
                        ) : (
                          <Play className="h-4 w-4" aria-hidden="true" />
                        )}
                      </IconButton>
                      <IconButton
                        aria-label={`Delete ${item.title}`}
                        size="sm"
                        variant="danger"
                        onClick={async () => {
                          await incomeService.deleteRecurring(item.id);
                          pushToast({
                            title: "Schedule deleted",
                            description: `"${item.title}" has been removed.`,
                            variant: "info",
                          });
                          setRefreshTick((t) => t + 1);
                        }}
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </IconButton>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <Modal
              open={modalOpen}
              onClose={() => setModalOpen(false)}
              title="New Recurring Income"
              description="Idempotent schedules generate income automatically without duplicates."
            >
              <form onSubmit={handleCreate} className="flex flex-col gap-4">
                <Input
                  label="Schedule title"
                  placeholder="e.g., Monthly Salary"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <Input
                    label="Amount"
                    placeholder="0.00"
                    inputMode="decimal"
                    value={amountInput}
                    onChange={(e) => setAmountInput(e.target.value)}
                    required
                  />
                  <Select
                    label="Frequency"
                    value={frequency}
                    onChange={(e) =>
                      setFrequency(e.target.value as RecurringFrequency)
                    }
                    options={[
                      { label: "Daily", value: "daily" },
                      { label: "Weekly", value: "weekly" },
                      { label: "Monthly", value: "monthly" },
                      { label: "Quarterly", value: "quarterly" },
                      { label: "Yearly", value: "yearly" },
                    ]}
                  />
                </div>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <Select
                    label="Category"
                    value={categoryId}
                    onChange={(e) => setCategoryId(e.target.value)}
                    options={categories.map((c) => ({ label: c.name, value: c.id }))}
                  />
                  <Select
                    label="Account"
                    value={accountId}
                    onChange={(e) => setAccountId(e.target.value)}
                    options={accounts.map((a) => ({ label: a.name, value: a.id }))}
                  />
                </div>
                <Input
                  label="Start date"
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  required
                />
                <div className="flex justify-end gap-2 pt-2">
                  <Button
                    variant="secondary"
                    onClick={() => setModalOpen(false)}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" isLoading={submitting}>
                    Create Schedule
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
