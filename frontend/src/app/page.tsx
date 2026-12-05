"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, ShieldCheck, Wallet } from "lucide-react";
import { LoadingIndicator } from "@/components/feedback/loading-indicator";
import { AmbientBackdrop } from "@/components/motion/ambient-backdrop";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/use-auth";

export default function HomePage() {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  React.useEffect(() => {
    if (!isLoading && user) {
      router.replace("/dashboard");
    }
  }, [isLoading, user, router]);

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg-main">
        <LoadingIndicator label="Loading Expense Manager..." />
      </div>
    );
  }

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center bg-bg-main px-4 py-16">
      <AmbientBackdrop />
      <PageTransition className="relative z-10 w-full max-w-lg">
        <div className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-8 shadow-[var(--shadow-sm)] sm:p-10">
          <div className="mb-6 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-[var(--radius-md)] bg-accent-primary text-white">
              <Wallet className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-caption uppercase tracking-wider text-text-muted">
                Personal Finance
              </p>
              <h1 className="text-h1 text-text-primary">Expense Manager</h1>
            </div>
          </div>

          <p className="text-body text-text-secondary">
            Calm, accurate personal finance management for income, daily
            expenses, budgets, and multi-session security.
          </p>

          <div className="mt-6 flex items-center gap-2 rounded-[var(--radius-sm)] bg-accent-soft-green px-3.5 py-2.5 text-small text-accent-primary">
            <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Protected by Argon2id, HttpOnly rotating sessions, and CSRF guards.
            </span>
          </div>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link href="/login" className="flex-1">
              <Button
                className="w-full"
                rightIcon={<ArrowRight className="h-4 w-4" aria-hidden="true" />}
              >
                Sign in
              </Button>
            </Link>
            <Link href="/register" className="flex-1">
              <Button variant="secondary" className="w-full">
                Create account
              </Button>
            </Link>
          </div>
        </div>
      </PageTransition>
    </div>
  );
}
