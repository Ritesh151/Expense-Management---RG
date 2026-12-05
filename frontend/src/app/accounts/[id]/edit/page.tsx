"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { AccountForm } from "@/components/features/accounts/account-form";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";
import { fetchAccount, updateAccount } from "@/services/account-service";
import type {
  AccountCreatePayload,
  AccountItem,
  AccountUpdatePayload,
} from "@/types/accounts";

export default function EditAccountPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();
  const accountId = params.id;

  const [account, setAccount] = React.useState<AccountItem | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    fetchAccount(accountId)
      .then((acct) => {
        if (!cancelled) {
          setAccount(acct);
          setLoadError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Failed to load account.");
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
  }, [accountId]);

  const handleSubmit = async (
    payload: AccountCreatePayload | AccountUpdatePayload,
  ) => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const updated = await updateAccount(accountId, payload as AccountUpdatePayload);
      pushToast({
        title: "Account updated",
        description: `${updated.name} has been saved.`,
        variant: "success",
      });
      router.push(`/accounts/${updated.id}`);
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Unable to update account.",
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
              title={account ? `Edit ${account.name}` : "Edit Account"}
              description="Update account metadata, credit card limits, or net worth settings."
              actions={
                <Link href={`/accounts/${accountId}`}>
                  <Button variant="secondary">
                    <ArrowLeft className="mr-2 h-4 w-4" />
                    Back to Account
                  </Button>
                </Link>
              }
            />

            {loading ? (
              <Skeleton className="h-96 rounded-xl" />
            ) : loadError ? (
              <ErrorState
                title="Could not load account"
                message={loadError}
                onRetry={() => router.refresh()}
              />
            ) : account ? (
              <div className="rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
                <AccountForm
                  mode="edit"
                  initialAccount={account}
                  submitting={submitting}
                  errorMessage={submitError}
                  onSubmit={handleSubmit}
                  onCancel={() => router.push(`/accounts/${account.id}`)}
                />
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
