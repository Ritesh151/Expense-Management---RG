"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ExpenseForm } from "@/components/features/expenses/expense-form";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { expenseService } from "@/services/expense-service";
import type { ExpenseCategory } from "@/types/expense";
import type { IncomeAccountOption } from "@/types/income";

export default function NewExpensePage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [categories, setCategories] = React.useState<ExpenseCategory[]>([]);
  const [accounts, setAccounts] = React.useState<IncomeAccountOption[]>([]);
  const [receiptFile, setReceiptFile] = React.useState<File | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([expenseService.listCategories(), expenseService.listAccounts()])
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
              title="Add Expense"
              description="Record an expense and optionally attach a private receipt"
            />

            <div className="mx-auto max-w-2xl rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)] sm:p-8">
              {loading ? (
                <Skeleton variant="card" className="h-96" />
              ) : error ? (
                <ErrorState message={error} />
              ) : (
                <div className="flex flex-col gap-5">
                  <Input
                    label="Receipt attachment (optional — JPEG, PNG, WebP, or PDF)"
                    type="file"
                    accept="image/jpeg,image/png,image/webp,application/pdf"
                    onChange={(e) =>
                      setReceiptFile(e.target.files?.[0] ?? null)
                    }
                  />
                  <ExpenseForm
                    categories={categories}
                    accounts={accounts}
                    submitLabel="Create Expense"
                    onCancel={() => router.push("/expenses")}
                    onSubmit={async (values) => {
                      const created = await expenseService.create(values);
                      if (receiptFile) {
                        await expenseService.uploadAttachment(
                          created.expense.id,
                          receiptFile,
                        );
                      }
                      pushToast({
                        title: "Expense recorded",
                        description: `"${values.title}" has been saved.`,
                        variant: "success",
                      });
                      router.push(`/expenses/${created.expense.id}`);
                    }}
                  />
                </div>
              )}
            </div>
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
