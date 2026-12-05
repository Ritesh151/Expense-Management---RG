"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Download, FileText, Pencil, Trash2, Upload } from "lucide-react";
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
import { IconButton } from "@/components/ui/icon-button";
import { useToast } from "@/hooks/use-toast";
import { ApiClientError } from "@/lib/api-client";
import { formatCompactDate, minorToDisplayNumber } from "@/lib/format";
import { expenseService } from "@/services/expense-service";
import type { ExpenseRecord } from "@/types/expense";

export default function ExpenseDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();

  const [record, setRecord] = React.useState<ExpenseRecord | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = React.useState(false);
  const [deleting, setDeleting] = React.useState(false);
  const [uploading, setUploading] = React.useState(false);
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  React.useEffect(() => {
    let cancelled = false;
    expenseService
      .getById(params.id)
      .then((res) => {
        if (!cancelled) setRecord(res.expense);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiClientError ? err.message : "Expense not found.",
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
      await expenseService.remove(record.id);
      pushToast({
        title: "Expense deleted",
        description: "Transaction reversed and archived.",
        variant: "success",
      });
      router.push("/expenses");
    } finally {
      setDeleting(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !record) return;
    setUploading(true);
    try {
      const att = await expenseService.uploadAttachment(record.id, file);
      setRecord((prev) =>
        prev ? { ...prev, attachments: [...prev.attachments, att] } : prev,
      );
      pushToast({
        title: "Receipt uploaded",
        description: `"${att.original_filename}" stored privately.`,
        variant: "success",
      });
    } catch (err) {
      pushToast({
        title: "Upload rejected",
        description:
          err instanceof ApiClientError ? err.message : "Invalid file.",
        variant: "error",
      });
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDeleteAttachment = async (attachmentId: string) => {
    if (!record) return;
    await expenseService.deleteAttachment(record.id, attachmentId);
    setRecord((prev) =>
      prev
        ? {
            ...prev,
            attachments: prev.attachments.filter(
              (a) => a.attachment_id !== attachmentId,
            ),
          }
        : prev,
    );
    pushToast({ title: "Receipt removed", variant: "info" });
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title={record?.title ?? "Expense Details"}
              description="Full audit details and private receipt attachments"
              actions={
                <>
                  <Link href="/expenses">
                    <Button
                      variant="secondary"
                      leftIcon={<ArrowLeft className="h-4 w-4" aria-hidden="true" />}
                    >
                      Back
                    </Button>
                  </Link>
                  {record ? (
                    <>
                      <Link href={`/expenses/${record.id}/edit`}>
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
              <Skeleton variant="card" className="h-72" />
            ) : error ? (
              <ErrorState message={error} />
            ) : record ? (
              <div className="mx-auto flex max-w-3xl flex-col gap-6">
                <div className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)] sm:p-8">
                  <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border-default pb-5">
                    <div>
                      <p className="text-caption text-text-secondary">Amount</p>
                      <CurrencyDisplay
                        amount={minorToDisplayNumber(
                          record.amount_minor,
                          record.minor_unit_exponent,
                        )}
                        currency={record.currency}
                        type="expense"
                        showSign
                        className="text-3xl font-semibold"
                      />
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CategoryBadge label={record.category_name} tone="expense" />
                      <Badge variant="neutral">{record.status}</Badge>
                    </div>
                  </div>

                  <dl className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div>
                      <dt className="text-caption text-text-muted">Merchant</dt>
                      <dd className="mt-0.5 text-small font-medium text-text-primary">
                        {record.merchant ?? "—"}
                      </dd>
                    </div>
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
                      <dt className="text-caption text-text-muted">Reference</dt>
                      <dd className="mt-0.5 text-small text-text-primary">
                        {record.reference_number ?? "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-caption text-text-muted">Tags</dt>
                      <dd className="mt-1 flex flex-wrap gap-1.5">
                        {record.tags.length > 0
                          ? record.tags.map((t) => (
                              <Badge key={t} variant="neutral">
                                #{t}
                              </Badge>
                            ))
                          : "—"}
                      </dd>
                    </div>
                    <div className="sm:col-span-2">
                      <dt className="text-caption text-text-muted">Description</dt>
                      <dd className="mt-0.5 text-small text-text-primary">
                        {record.description ?? "—"}
                      </dd>
                    </div>
                  </dl>
                </div>

                {/* Private Receipt Attachments */}
                <section className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-xs)]">
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h2 className="text-h3 text-text-primary">
                        Receipts & Attachments
                      </h2>
                      <p className="text-caption text-text-secondary">
                        Private storage · JPEG, PNG, WebP, or PDF (max 5 MB)
                      </p>
                    </div>
                    <div>
                      <input
                        ref={fileInputRef}
                        type="file"
                        accept="image/jpeg,image/png,image/webp,application/pdf"
                        className="sr-only"
                        onChange={(e) => void handleFileUpload(e)}
                      />
                      <Button
                        variant="secondary"
                        size="sm"
                        isLoading={uploading}
                        leftIcon={<Upload className="h-4 w-4" aria-hidden="true" />}
                        onClick={() => fileInputRef.current?.click()}
                      >
                        Upload Receipt
                      </Button>
                    </div>
                  </div>

                  {record.attachments.length === 0 ? (
                    <p className="text-small text-text-muted">
                      No receipts attached to this expense.
                    </p>
                  ) : (
                    <ul className="flex flex-col gap-2">
                      {record.attachments.map((att) => (
                        <li
                          key={att.attachment_id}
                          className="flex items-center justify-between gap-3 rounded-[var(--radius-sm)] border border-border-default bg-bg-ivory px-3.5 py-2.5"
                        >
                          <div className="flex min-w-0 items-center gap-2.5">
                            <FileText
                              className="h-4 w-4 shrink-0 text-text-secondary"
                              aria-hidden="true"
                            />
                            <div className="min-w-0">
                              <p className="truncate text-small font-medium text-text-primary">
                                {att.original_filename}
                              </p>
                              <p className="text-caption text-text-muted">
                                {att.mime_type} ·{" "}
                                {(att.size_bytes / 1024).toFixed(1)} KB
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-1">
                            <a
                              href={expenseService.getAttachmentDownloadUrl(
                                record.id,
                                att.attachment_id,
                              )}
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              <IconButton aria-label="Download receipt" size="sm">
                                <Download className="h-4 w-4" aria-hidden="true" />
                              </IconButton>
                            </a>
                            <IconButton
                              aria-label="Delete receipt"
                              size="sm"
                              variant="danger"
                              onClick={() =>
                                void handleDeleteAttachment(att.attachment_id)
                              }
                            >
                              <Trash2 className="h-4 w-4" aria-hidden="true" />
                            </IconButton>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              </div>
            ) : null}

            <ConfirmationDialog
              open={confirmDelete}
              onClose={() => setConfirmDelete(false)}
              onConfirm={() => void handleDelete()}
              title="Delete expense transaction?"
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
