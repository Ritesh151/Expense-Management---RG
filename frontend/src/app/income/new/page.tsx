"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { IncomeForm } from "@/components/features/income/income-form";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { incomeService } from "@/services/income-service";
import type { IncomeAccountOption, IncomeCategory } from "@/types/income";

export default function NewIncomePage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [categories, setCategories] = React.useState<IncomeCategory[]>([]);
  const [accounts, setAccounts] = React.useState<IncomeAccountOption[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([incomeService.listCategories(), incomeService.listAccounts()])
      .then(([cats, accts]) => {
        if (cancelled) return;
        setCategories(cats.categories);
        setAccounts(accts.accounts);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Failed to load categories and accounts.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Add Income"
              description="Record a new income transaction into your selected account"
            />

            <div className="mx-auto max-w-2xl rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)] sm:p-8">
              {loading ? (
                <Skeleton variant="card" className="h-80" />
              ) : error ? (
                <ErrorState message={error} />
              ) : (
                <IncomeForm
                  categories={categories}
                  accounts={accounts}
                  submitLabel="Create Income"
                  onCancel={() => router.push("/income")}
                  onSubmit={async (values) => {
                    await incomeService.create(values);
                    pushToast({
                      title: "Income recorded",
                      description: `"${values.title}" has been added.`,
                      variant: "success",
                    });
                    router.push("/income");
                  }}
                />
              )}
            </div>
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}

