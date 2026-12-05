"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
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
import type {
  IncomeAccountOption,
  IncomeCategory,
  IncomeRecord,
} from "@/types/income";

export default function EditIncomePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();

  const [record, setRecord] = React.useState<IncomeRecord | null>(null);
  const [categories, setCategories] = React.useState<IncomeCategory[]>([]);
  const [accounts, setAccounts] = React.useState<IncomeAccountOption[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      incomeService.getById(params.id),
      incomeService.listCategories(),
      incomeService.listAccounts(),
    ])
      .then(([inc, cats, accts]) => {
        if (cancelled) return;
        setRecord(inc.income);
        setCategories(cats.categories);
        setAccounts(accts.accounts);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Unable to load income record.",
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
              title="Edit Income"
              description="Update income details while keeping account balances consistent"
            />

            <div className="mx-auto max-w-2xl rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)] sm:p-8">
              {loading ? (
                <Skeleton variant="card" className="h-80" />
              ) : error ? (
                <ErrorState message={error} />
              ) : record ? (
                <IncomeForm
                  categories={categories}
                  accounts={accounts}
                  initialRecord={record}
                  submitLabel="Save Changes"
                  onCancel={() => router.push(`/income/${record.id}`)}
                  onSubmit={async (values) => {
                    await incomeService.update(record.id, values);
                    pushToast({
                      title: "Income updated",
                      description: "Changes saved and balances reconciled.",
                      variant: "success",
                    });
                    router.push(`/income/${record.id}`);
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

