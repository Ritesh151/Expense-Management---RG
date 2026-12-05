"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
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
import { fetchBudget, updateBudget } from "@/services/budget-service";
import { fetchManagedCategories } from "@/services/category-service";
import type { AccountItem, ManagedCategoryItem } from "@/types/accounts";
import type {
  BudgetCreatePayload,
  BudgetItem,
  BudgetUpdatePayload,
} from "@/types/budgets";

export default function EditBudgetPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();
  const budgetId = params.id;

  const [budget, setBudget] = React.useState<BudgetItem | null>(null);
  const [categories, setCategories] = React.useState<ManagedCategoryItem[]>([]);
  const [accounts, setAccounts] = React.useState<AccountItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchBudget(budgetId),
      fetchManagedCategories("expense", false),
      fetchAccounts(false),
    ])
      .then(([b, cats, accts]) => {
        if (!cancelled) {
          setBudget(b);
          setCategories(cats);
          setAccounts(accts);
          setLoadError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Failed to load budget.");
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
  }, [budgetId]);

  const handleSubmit = async (
    payload: BudgetCreatePayload | BudgetUpdatePayload,
  ) => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const updated = await updateBudget(budgetId, payload as BudgetUpdatePayload);
      pushToast({
        title: "Budget updated",
        description: `${updated.name} has been saved.`,
        variant: "success",
      });
      router.push(`/budgets/${updated.id}`);
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Unable to update budget.",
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
              title={budget ? `Edit ${budget.name}` : "Edit Budget"}
              description="Adjust spending limit, period dates, categories, or alert thresholds."
              actions={
                <Link href={`/budgets/${budgetId}`}>
                  <Button variant="secondary">
                    <ArrowLeft className="mr-2 h-4 w-4" />
                    Back to Budget
                  </Button>
                </Link>
              }
            />

            {loading ? (
              <Skeleton className="h-96 rounded-xl" />
            ) : loadError ? (
              <ErrorState
                title="Could not load budget"
                message={loadError}
                onRetry={() => window.location.reload()}
              />
            ) : budget ? (
              <div className="rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
                <BudgetForm
                  mode="edit"
                  initialBudget={budget}
                  categories={categories}
                  accounts={accounts}
                  submitting={submitting}
                  errorMessage={submitError}
                  onSubmit={handleSubmit}
                  onCancel={() => router.push(`/budgets/${budget.id}`)}
                />
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
