"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ExpenseForm } from "@/components/features/expenses/expense-form";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { expenseService } from "@/services/expense-service";
import type { ExpenseCategory, ExpenseRecord } from "@/types/expense";
import type { IncomeAccountOption } from "@/types/income";

export default function EditExpensePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();

  const [record, setRecord] = React.useState<ExpenseRecord | null>(null);
  const [categories, setCategories] = React.useState<ExpenseCategory[]>([]);
  const [accounts, setAccounts] = React.useState<IncomeAccountOption[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      expenseService.getById(params.id),
      expenseService.listCategories(),
      expenseService.listAccounts(),
    ])
      .then(([exp, cats, accts]) => {
        if (cancelled) return;
        setRecord(exp.expense);
        setCategories(cats.categories);
        setAccounts(accts.accounts);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Unable to load expense record.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [params.id]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Edit Expense"
              description="Update expense details while preserving account balance consistency"
            />

            <div className="mx-auto max-w-2xl rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)] sm:p-8">
              {loading ? (
                <Skeleton variant="card" className="h-96" />
              ) : error ? (
                <ErrorState message={error} />
              ) : record ? (
                <ExpenseForm
                  categories={categories}
                  accounts={accounts}
                  initialRecord={record}
                  submitLabel="Save Changes"
                  onCancel={() => router.push(`/expenses/${record.id}`)}
                  onSubmit={async (values) => {
                    await expenseService.update(record.id, values);
                    pushToast({
                      title: "Expense updated",
                      description: "Changes saved and balances reconciled.",
                      variant: "success",
                    });
                    router.push(`/expenses/${record.id}`);
                  }}
                />
              ) : null}
            </div>
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
