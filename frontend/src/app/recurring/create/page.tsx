"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { RecurringForm } from "@/components/features/recurring/recurring-form";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";
import { fetchAccounts } from "@/services/account-service";
import { fetchManagedCategories } from "@/services/category-service";
import { recurringService } from "@/services/recurring-service";
import type { AccountItem, ManagedCategoryItem } from "@/types/accounts";
import type {
  RecurringRuleCreatePayload,
  RecurringRuleUpdatePayload,
} from "@/types/recurring";

export default function CreateRecurringPage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [categories, setCategories] = React.useState<ManagedCategoryItem[]>([]);
  const [accounts, setAccounts] = React.useState<AccountItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([fetchManagedCategories(undefined, false), fetchAccounts(false)])
      .then(([cats, accts]) => {
        if (!cancelled) {
          setCategories(cats);
          setAccounts(accts);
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
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSubmit = async (
    payload: RecurringRuleCreatePayload | RecurringRuleUpdatePayload,
  ) => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const created = await recurringService.createRule(
        payload as RecurringRuleCreatePayload,
      );
      pushToast({
        title: "Recurring schedule created",
        description: `${created.title} has been scheduled.`,
        variant: "success",
      });
      router.push(`/recurring/${created.id}`);
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Could not create schedule.",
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
              title="New Recurring Schedule"
              description="Configure recurrence frequency, timezone, reminders, and automation mode."
              actions={
                <Link href="/recurring">
                  <Button variant="secondary">
                    <ArrowLeft className="mr-2 h-4 w-4" />
                    Back
                  </Button>
                </Link>
              }
            />

            {loading ? (
              <Skeleton className="h-96 rounded-xl" />
            ) : loadError ? (
              <ErrorState
                title="Could not load form"
                message={loadError}
                onRetry={() => window.location.reload()}
              />
            ) : (
              <div className="rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
                <RecurringForm
                  mode="create"
                  categories={categories}
                  accounts={accounts}
                  submitting={submitting}
                  errorMessage={submitError}
                  onSubmit={handleSubmit}
                  onCancel={() => router.push("/recurring")}
                />
              </div>
            )}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
