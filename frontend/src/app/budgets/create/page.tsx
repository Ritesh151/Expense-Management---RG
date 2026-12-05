"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { BudgetForm } from "@/components/features/budgets/budget-form";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";
import { fetchAccounts } from "@/services/account-service";
import { createBudget, fetchBudgetSettings } from "@/services/budget-service";
import { fetchManagedCategories } from "@/services/category-service";
import type { AccountItem, ManagedCategoryItem } from "@/types/accounts";
import type {
  BudgetCreatePayload,
  BudgetSettingsItem,
  BudgetUpdatePayload,
} from "@/types/budgets";

export default function CreateBudgetPage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [categories, setCategories] = React.useState<ManagedCategoryItem[]>([]);
  const [accounts, setAccounts] = React.useState<AccountItem[]>([]);
  const [settings, setSettings] = React.useState<BudgetSettingsItem | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchManagedCategories("expense", false),
      fetchAccounts(false),
      fetchBudgetSettings(),
    ])
      .then(([cats, accts, prefs]) => {
        if (!cancelled) {
          setCategories(cats);
          setAccounts(accts);
          setSettings(prefs);
          setLoadError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(
            err instanceof Error ? err.message : "Failed to load form options.",
          );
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
  }, []);

  const handleSubmit = async (
    payload: BudgetCreatePayload | BudgetUpdatePayload,
  ) => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const created = await createBudget(payload as BudgetCreatePayload);
      pushToast({
        title: "Budget created",
        description: `${created.name} is now tracking eligible expenses.`,
        variant: "success",
      });
      router.push(`/budgets/${created.id}`);
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Could not create budget.",
      );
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
              title="Create Budget"
              description="Define a spending limit, period, categories, and alert thresholds."
              actions={
                <Link href="/budgets">
                  <Button variant="secondary">
                    <ArrowLeft className="mr-2 h-4 w-4" />
                    Back to Budgets
                  </Button>
                </Link>
              }
            />

            {loading ? (
              <Skeleton className="h-96 rounded-xl" />
            ) : loadError ? (
              <ErrorState
                title="Unable to load budget form"
                message={loadError}
                onRetry={() => window.location.reload()}
              />
            ) : (
              <div className="rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
                <BudgetForm
                  mode="create"
                  categories={categories}
                  accounts={accounts}
                  defaultCurrency={settings?.default_budget_currency ?? "USD"}
                  defaultThresholds={settings?.default_alert_thresholds ?? [50, 75, 90, 100]}
                  defaultRolloverPolicy={settings?.default_rollover_policy ?? "none"}
                  submitting={submitting}
                  errorMessage={submitError}
                  onSubmit={handleSubmit}
                  onCancel={() => router.push("/budgets")}
                />
              </div>
            )}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
