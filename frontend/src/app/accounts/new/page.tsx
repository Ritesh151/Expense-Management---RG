"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { AccountForm } from "@/components/features/accounts/account-form";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";
import { createAccount } from "@/services/account-service";
import type { AccountCreatePayload, AccountUpdatePayload } from "@/types/accounts";

export default function NewAccountPage() {
  const router = useRouter();
  const { pushToast } = useToast();
  const [submitting, setSubmitting] = React.useState(false);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  const handleSubmit = async (
    payload: AccountCreatePayload | AccountUpdatePayload,
  ) => {
    setSubmitting(true);
    setErrorMessage(null);
    try {
      const created = await createAccount(payload as AccountCreatePayload);
      pushToast({
        title: "Account created",
        description: `${created.name} is ready to use.`,
        variant: "success",
      });
      router.push(`/accounts/${created.id}`);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Unable to create account.",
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
              title="Add Account"
              description="Connect a bank account, cash wallet, investment account, or credit card."
              actions={
                <Link href="/accounts">
                  <Button variant="secondary">
                    <ArrowLeft className="mr-2 h-4 w-4" />
                    Back to Accounts
                  </Button>
                </Link>
              }
            />

            <div className="rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
              <AccountForm
                mode="create"
                submitting={submitting}
                errorMessage={errorMessage}
                onSubmit={handleSubmit}
                onCancel={() => router.push("/accounts")}
              />
            </div>
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
