"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Pencil, Trash2 } from "lucide-react";
import { CategoryBadge } from "@/components/dashboard/category-badge";
import { CurrencyDisplay } from "@/components/dashboard/currency-display";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ConfirmationDialog } from "@/components/feedback/confirmation-dialog";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { formatCompactDate, minorToDisplayNumber } from "@/lib/format";
import { incomeService } from "@/services/income-service";
import type { IncomeRecord } from "@/types/income";

export default function IncomeDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();

  const [record, setRecord] = React.useState<IncomeRecord | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = React.useState(false);
  const [deleting, setDeleting] = React.useState(false);

  React.useEffect(() => {
    let cancelled = false;
    incomeService
      .getById(params.id)
      .then((res) => {
        if (!cancelled) setRecord(res.income);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError ? err.message : "Income not found.",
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

  const handleDelete = async () => {
    if (!record) return;
    setDeleting(true);
    try {
      await incomeService.remove(record.id);
      pushToast({
        title: "Income deleted",
        description: "Transaction reversed and archived.",
        variant: "success",
      });
      router.push("/income");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title={record?.title ?? "Income Details"}
              description="Full audit details for this income entry"
              actions={
                <>
                  <Link href="/income">
                    <Button
                      variant="secondary"
                      leftIcon={<ArrowLeft className="h-4 w-4" aria-hidden="true" />}
                    >
                      Back
                    </Button>
                  </Link>
                  {record ? (
                    <>
                      <Link href={`/income/${record.id}/edit`}>
                        <Button
                          variant="secondary"
                          leftIcon={<Pencil className="h-4 w-4" aria-hidden="true" />}
                        >
                          Edit
                        </Button>
                      </Link>
                      <Button
                        variant="danger"
                        leftIcon={<Trash2 className="h-4 w-4" aria-hidden="true" />}
                        onClick={() => setConfirmDelete(true)}
                      >
                        Delete
                      </Button>
                    </>
                  ) : null}
                </>
              }
            />

            {loading ? (
              <Skeleton variant="card" className="h-64" />
            ) : error ? (
              <ErrorState message={error} />
            ) : record ? (
              <div className="mx-auto max-w-2xl rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)] sm:p-8">
                <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border-default pb-5">
                  <div>
                    <p className="text-caption text-text-secondary">Amount</p>
                    <CurrencyDisplay
                      amount={minorToDisplayNumber(
                        record.amount_minor,
                        record.minor_unit_exponent,
                      )}
                      currency={record.currency}
                      type="income"
                      showSign
                      className="text-3xl font-semibold"
                    />
                  </div>
                  <div className="flex items-center gap-2">
                    <CategoryBadge label={record.category_name} tone="income" />
                    <Badge variant="neutral">{record.status}</Badge>
                  </div>
                </div>

                <dl className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <dt className="text-caption text-text-muted">Account</dt>
                    <dd className="mt-0.5 text-small font-medium text-text-primary">
                      {record.account_name}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-caption text-text-muted">Date</dt>
                    <dd className="text-numeric mt-0.5 text-small font-medium text-text-primary">
                      {formatCompactDate(record.occurred_at)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-caption text-text-muted">Payment Method</dt>
                    <dd className="mt-0.5 text-small font-medium capitalize text-text-primary">
                      {record.payment_method.replace("_", " ")}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-caption text-text-muted">Reference Number</dt>
                    <dd className="mt-0.5 text-small font-medium text-text-primary">
                      {record.reference_number ?? "—"}
                    </dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-caption text-text-muted">Description</dt>
                    <dd className="mt-0.5 text-small text-text-primary">
                      {record.description ?? "—"}
                    </dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-caption text-text-muted">Notes</dt>
                    <dd className="mt-0.5 text-small text-text-primary">
                      {record.notes ?? "—"}
                    </dd>
                  </div>
                </dl>
              </div>
            ) : null}

            <ConfirmationDialog
              open={confirmDelete}
              onClose={() => setConfirmDelete(false)}
              onConfirm={() => void handleDelete()}
              title="Delete income transaction?"
              description="This reverses the transaction and preserves audit history."
              confirmLabel="Delete"
              variant="danger"
              isLoading={deleting}
            />
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}

