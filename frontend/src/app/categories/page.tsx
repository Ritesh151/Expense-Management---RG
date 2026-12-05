"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowDownLeft, ArrowRight, ArrowUpRight, Tags } from "lucide-react";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { fetchManagedCategories } from "@/services/category-service";
import type { ManagedCategoryItem } from "@/types/accounts";

export default function CategoriesOverviewPage() {
  const [categories, setCategories] = React.useState<ManagedCategoryItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    fetchManagedCategories(undefined, true)
      .then((data) => {
        if (!cancelled) {
          setCategories(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load categories.");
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
  }, []);

  const incomeCats = categories.filter((c) => c.type === "income");
  const expenseCats = categories.filter((c) => c.type === "expense");
  const activeIncomeCount = incomeCats.filter((c) => c.is_active).length;
  const activeExpenseCount = expenseCats.filter((c) => c.is_active).length;

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Categories"
              description="Manage income and expense categories, archival status, and transaction reassignments."
            />

            {loading ? (
              <ResponsiveGrid cols={2}>
                <Skeleton className="h-52 rounded-xl" />
                <Skeleton className="h-52 rounded-xl" />
              </ResponsiveGrid>
            ) : error ? (
              <ErrorState
                title="Could not load categories"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : (
              <ResponsiveGrid cols={2}>
                <div className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-success-soft text-success-text">
                        <ArrowDownLeft className="h-5 w-5" />
                      </span>
                      <span className="text-caption font-medium text-text-secondary">
                        {activeIncomeCount} active / {incomeCats.length} total
                      </span>
                    </div>
                    <h2 className="mt-4 text-h3 font-semibold text-text-primary">
                      Income Categories
                    </h2>
                    <p className="mt-1 text-small text-text-secondary">
                      Salary, freelance, investments, dividends, and custom income
                      streams.
                    </p>
                  </div>
                  <div className="mt-6">
                    <Link href="/categories/income">
                      <Button>
                        Manage Income Categories
                        <ArrowRight className="ml-2 h-4 w-4" />
                      </Button>
                    </Link>
                  </div>
                </div>

                <div className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-danger-soft text-danger-text">
                        <ArrowUpRight className="h-5 w-5" />
                      </span>
                      <span className="text-caption font-medium text-text-secondary">
                        {activeExpenseCount} active / {expenseCats.length} total
                      </span>
                    </div>
                    <h2 className="mt-4 text-h3 font-semibold text-text-primary">
                      Expense Categories
                    </h2>
                    <p className="mt-1 text-small text-text-secondary">
                      Essentials, lifestyle, utilities, subscriptions, and custom spending
                      buckets.
                    </p>
                  </div>
                  <div className="mt-6">
                    <Link href="/categories/expenses">
                      <Button>
                        Manage Expense Categories
                        <ArrowRight className="ml-2 h-4 w-4" />
                      </Button>
                    </Link>
                  </div>
                </div>
              </ResponsiveGrid>
            )}

            {!loading && !error && (
              <div className="mt-8 rounded-xl border border-border-subtle bg-surface-card p-6 shadow-xs">
                <div className="flex items-center gap-2 text-body font-semibold text-text-primary">
                  <Tags className="h-4 w-4 text-accent-primary" />
                  <span>Top Active Categories by Usage</span>
                </div>
                <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {[...categories]
                    .sort((a, b) => b.transaction_count - a.transaction_count)
                    .slice(0, 6)
                    .map((cat) => (
                      <div
                        key={cat.id}
                        className="flex items-center justify-between rounded-lg border border-border-subtle bg-surface-subtle px-3.5 py-2.5"
                      >
                        <div className="flex items-center gap-2.5">
                          <span
                            className="h-2.5 w-2.5 rounded-full"
                            style={{ backgroundColor: cat.color }}
                          />
                          <span className="text-small font-medium text-text-primary">
                            {cat.name}
                          </span>
                        </div>
                        <span className="font-mono text-caption tabular-nums text-text-secondary">
                          {cat.transaction_count} tx
                        </span>
                      </div>
                    ))}
                </div>
              </div>
            )}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
