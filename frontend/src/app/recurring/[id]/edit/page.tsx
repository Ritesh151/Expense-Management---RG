"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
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
  RecurringRuleItem,
  RecurringRuleUpdatePayload,
} from "@/types/recurring";

export default function EditRecurringPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();
  const recurringId = params.id;

  const [rule, setRule] = React.useState<RecurringRuleItem | null>(null);
  const [categories, setCategories] = React.useState<ManagedCategoryItem[]>([]);
  const [accounts, setAccounts] = React.useState<AccountItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      recurringService.getRule(recurringId),
      fetchManagedCategories(undefined, false),
      fetchAccounts(false),
    ])
      .then(([r, cats, accts]) => {
        if (!cancelled) {
          setRule(r);
          setCategories(cats);
          setAccounts(accts);
          setLoadError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(
            err instanceof Error ? err.message : "Failed to load schedule.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [recurringId]);

  const handleSubmit = async (
    payload: RecurringRuleCreatePayload | RecurringRuleUpdatePayload,
  ) => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const updated = await recurringService.updateRule(
        recurringId,
        payload as RecurringRuleUpdatePayload,
      );
      pushToast({
        title: "Schedule updated",
        description: "Changes apply to future occurrences only.",
        variant: "success",
      });
      router.push(`/recurring/${updated.id}`);
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Could not update schedule.",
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
              title={rule ? `Edit ${rule.title}` : "Edit Schedule"}
              description="Edits apply strictly to future occurrences; posted history is never modified."
              actions={
                <Link href={`/recurring/${recurringId}`}>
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
                title="Could not load schedule"
                message={loadError}
                onRetry={() => window.location.reload()}
              />
            ) : rule ? (
              <div className="rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
                <RecurringForm
                  mode="edit"
                  initialRule={rule}
                  categories={categories}
                  accounts={accounts}
                  submitting={submitting}
                  errorMessage={submitError}
                  onSubmit={handleSubmit}
                  onCancel={() => router.push(`/recurring/${rule.id}`)}
                />
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
