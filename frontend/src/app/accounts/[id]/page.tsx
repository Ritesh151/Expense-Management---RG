"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Archive,
  ArrowLeft,
  ArrowLeftRight,
  CreditCard,
  Landmark,
  Pencil,
  Search,
  Trash2,
} from "lucide-react";
import { TransferModal } from "@/components/features/accounts/transfer-modal";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ConfirmationDialog } from "@/components/feedback/confirmation-dialog";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/hooks/use-toast";
import { formatCompactDate, formatMinorCurrency } from "@/lib/format";
import {
  deleteOrArchiveAccount,
  fetchAccount,
  fetchAccounts,
  fetchAccountTransactions,
  updateAccount,
} from "@/services/account-service";
import {
  ACCOUNT_TYPE_LABELS,
  type AccountItem,
  type AccountTransactionsResponse,
} from "@/types/accounts";

export default function AccountDetailsPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { pushToast } = useToast();
  const accountId = params.id;

  const [account, setAccount] = React.useState<AccountItem | null>(null);
  const [allAccounts, setAllAccounts] = React.useState<AccountItem[]>([]);
  const [txData, setTxData] = React.useState<AccountTransactionsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [searchQuery, setSearchQuery] = React.useState("");
  const [typeFilter, setTypeFilter] = React.useState<"" | "income" | "expense" | "transfer">("");
  const [page, setPage] = React.useState(1);

  const [transferOpen, setTransferOpen] = React.useState(false);
  const [deleteDialogOpen, setDeleteDialogOpen] = React.useState(false);
  const [deleting, setDeleting] = React.useState(false);

  const reloadAll = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [acct, list, txs] = await Promise.all([
        fetchAccount(accountId),
        fetchAccounts(false),
        fetchAccountTransactions(accountId, {
          q: searchQuery || undefined,
          type: typeFilter || undefined,
          page,
          page_size: 15,
        }),
      ]);
      setAccount(acct);
      setAllAccounts(list);
      setTxData(txs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load account details.");
    } finally {
      setLoading(false);
    }
  }, [accountId, page, searchQuery, typeFilter]);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchAccount(accountId),
      fetchAccounts(false),
      fetchAccountTransactions(accountId, {
        q: searchQuery || undefined,
        type: typeFilter || undefined,
        page,
        page_size: 15,
      }),
    ])
      .then(([acct, list, txs]) => {
        if (!cancelled) {
          setAccount(acct);
          setAllAccounts(list);
          setTxData(txs);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load account details.",
          );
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
  }, [accountId, page, searchQuery, typeFilter]);

  const handleToggleArchive = async () => {
    if (!account) return;
    try {
      const updated = await updateAccount(account.id, {
        is_archived: !account.is_archived,
      });
      setAccount(updated);
      pushToast({
        title: updated.is_archived ? "Account archived" : "Account restored",
        variant: "success",
      });
    } catch (err) {
      pushToast({
        title: "Update failed",
        description: err instanceof Error ? err.message : "Could not update status.",
        variant: "error",
      });
    }
  };

  const handleDeleteOrArchive = async () => {
    if (!account) return;
    setDeleting(true);
    try {
      const message = await deleteOrArchiveAccount(account.id);
      pushToast({
        title: "Account updated",
        description: message,
        variant: "success",
      });
      router.push("/accounts");
    } catch (err) {
      pushToast({
        title: "Action failed",
        description: err instanceof Error ? err.message : "Could not delete account.",
        variant: "error",
      });
    } finally {
      setDeleting(false);
      setDeleteDialogOpen(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title={account ? account.name : "Account Details"}
              description={
                account
                  ? `${ACCOUNT_TYPE_LABELS[account.account_type]}${
                      account.institution_name ? ` · ${account.institution_name}` : ""
                    }${account.masked_identifier ? ` · ${account.masked_identifier}` : ""}`
                  : "Loading account information..."
              }
              actions={
                <div className="flex flex-wrap items-center gap-2">
                  <Link href="/accounts">
                    <Button variant="secondary">
                      <ArrowLeft className="mr-2 h-4 w-4" />
                      Back
                    </Button>
                  </Link>
                  {account && !account.is_archived && allAccounts.length >= 2 && (
                    <Button variant="secondary" onClick={() => setTransferOpen(true)}>
                      <ArrowLeftRight className="mr-2 h-4 w-4" />
                      Transfer
                    </Button>
                  )}
                  {account && (
                    <Link href={`/accounts/${account.id}/edit`}>
                      <Button>
                        <Pencil className="mr-2 h-4 w-4" />
                        Edit
                      </Button>
                    </Link>
                  )}
                </div>
              }
            />

            {loading && !account ? (
              <div className="space-y-4">
                <Skeleton className="h-36 rounded-xl" />
                <Skeleton className="h-64 rounded-xl" />
              </div>
            ) : error ? (
              <ErrorState
                title="Unable to load account"
                message={error}
                onRetry={reloadAll}
              />
            ) : account ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={3}>
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div className="flex items-center justify-between text-caption text-text-secondary">
                      <span>
                        {account.is_liability
                          ? "Outstanding Liability"
                          : "Current Balance"}
                      </span>
                      {account.is_liability ? (
                        <CreditCard className="h-4 w-4 text-accent-primary" />
                      ) : (
                        <Landmark className="h-4 w-4 text-accent-primary" />
                      )}
                    </div>
                    <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {formatMinorCurrency(
                        account.is_liability
                          ? account.outstanding_liability_minor
                          : account.current_balance_minor,
                        account.currency,
                        account.minor_unit_exponent,
                      )}
                    </p>
                    <p className="mt-1 text-caption text-text-muted">
                      Opening:{" "}
                      {formatMinorCurrency(
                        account.opening_balance_minor,
                        account.currency,
                        account.minor_unit_exponent,
                      )}
                    </p>
                  </div>

                  {account.is_liability ? (
                    <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                      <p className="text-caption text-text-secondary">Available Credit</p>
                      <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                        {formatMinorCurrency(
                          account.available_credit_minor ?? 0,
                          account.currency,
                          account.minor_unit_exponent,
                        )}
                      </p>
                      <p className="mt-1 text-caption text-text-muted">
                        Limit:{" "}
                        {formatMinorCurrency(
                          account.credit_limit_minor ?? 0,
                          account.currency,
                          account.minor_unit_exponent,
                        )}
                        {account.due_day ? ` · Due day ${account.due_day}` : ""}
                      </p>
                    </div>
                  ) : (
                    <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                      <p className="text-caption text-text-secondary">Account Status</p>
                      <div className="mt-3 flex flex-wrap gap-2">
                        <Badge variant={account.is_archived ? "warning" : "income"}>
                          {account.is_archived ? "Archived" : "Active"}
                        </Badge>
                        {account.is_default && <Badge variant="info">Default</Badge>}
                        <Badge variant="neutral">
                          {account.include_in_net_worth
                            ? "In Net Worth"
                            : "Excluded from Net Worth"}
                        </Badge>
                      </div>
                    </div>
                  )}

                  <div className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div>
                      <p className="text-caption text-text-secondary">Account Actions</p>
                      <p className="mt-1 text-small text-text-muted">
                        {account.description || "No notes added."}
                      </p>
                    </div>
                    <div className="mt-4 flex flex-wrap gap-2">
                      <Button variant="secondary" size="sm" onClick={handleToggleArchive}>
                        <Archive className="mr-1.5 h-3.5 w-3.5" />
                        {account.is_archived ? "Restore" : "Archive"}
                      </Button>
                      <Button
                        variant="danger"
                        size="sm"
                        onClick={() => setDeleteDialogOpen(true)}
                      >
                        <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                        Delete
                      </Button>
                    </div>
                  </div>
                </ResponsiveGrid>

                <section className="space-y-4 rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <h2 className="text-h3 font-semibold text-text-primary">
                      Transaction History
                    </h2>
                    <div className="flex flex-wrap items-center gap-2.5">
                      <div className="relative w-full sm:w-56">
                        <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-text-muted" />
                        <Input
                          value={searchQuery}
                          onChange={(e) => {
                            setSearchQuery(e.target.value);
                            setPage(1);
                          }}
                          placeholder="Search transactions..."
                          className="pl-9"
                        />
                      </div>
                      <Select
                        value={typeFilter}
                        onChange={(e) => {
                          setTypeFilter(
                            e.target.value as "" | "income" | "expense" | "transfer",
                          );
                          setPage(1);
                        }}
                        options={[
                          { label: "All Types", value: "" },
                          { label: "Income", value: "income" },
                          { label: "Expense", value: "expense" },
                          { label: "Transfer", value: "transfer" },
                        ]}
                      />
                    </div>
                  </div>

                  {!txData || txData.items.length === 0 ? (
                    <p className="py-8 text-center text-small text-text-secondary">
                      No transactions match the current filters.
                    </p>
                  ) : (
                    <>
                      <div className="divide-y divide-border-subtle">
                        {txData.items.map((item) => {
                          const isPositive =
                            item.type === "income" ||
                            (item.type === "transfer" && item.transfer_direction === "in");
                          return (
                            <div
                              key={item.id}
                              className="flex items-center justify-between gap-4 py-3"
                            >
                              <div>
                                <div className="flex items-center gap-2">
                                  <span className="text-small font-medium text-text-primary">
                                    {item.title}
                                  </span>
                                  <Badge
                                    variant={
                                      item.status === "reversed"
                                        ? "warning"
                                        : item.type === "income"
                                          ? "income"
                                          : "neutral"
                                    }
                                  >
                                    {item.type}
                                  </Badge>
                                </div>
                                <p className="text-caption text-text-secondary">
                                  {formatCompactDate(item.occurred_at)} ·{" "}
                                  {item.category_name}
                                  {item.reference_number
                                    ? ` · Ref: ${item.reference_number}`
                                    : ""}
                                </p>
                              </div>
                              <span
                                className={`font-mono text-small font-semibold tabular-nums ${
                                  isPositive ? "text-success-text" : "text-text-primary"
                                }`}
                              >
                                {isPositive ? "+" : "-"}
                                {formatMinorCurrency(
                                  item.amount_minor,
                                  item.currency,
                                  item.minor_unit_exponent,
                                )}
                              </span>
                            </div>
                          );
                        })}
                      </div>

                      {txData.total_pages > 1 && (
                        <div className="flex items-center justify-between border-t border-border-subtle pt-3">
                          <span className="text-caption text-text-secondary">
                            Page {txData.page} of {txData.total_pages} ({txData.total_items}{" "}
                            total)
                          </span>
                          <div className="flex gap-2">
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={page <= 1}
                              onClick={() => setPage((p) => Math.max(1, p - 1))}
                            >
                              Previous
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={page >= txData.total_pages}
                              onClick={() => setPage((p) => p + 1)}
                            >
                              Next
                            </Button>
                          </div>
                        </div>
                      )}
                    </>
                  )}
                </section>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>

        <TransferModal
          open={transferOpen}
          onClose={() => setTransferOpen(false)}
          accounts={allAccounts}
          defaultSourceId={account?.id}
          onSuccess={() => {
            pushToast({
              title: "Transfer completed",
              variant: "success",
            });
            void reloadAll();
          }}
        />

        <ConfirmationDialog
          open={deleteDialogOpen}
          onClose={() => setDeleteDialogOpen(false)}
          onConfirm={handleDeleteOrArchive}
          title="Delete or Archive Account?"
          description="Accounts with existing transactions or transfers are safely archived to preserve your financial ledger. Empty accounts are permanently removed."
          confirmLabel="Continue"
          variant="danger"
          isLoading={deleting}
        />
      </AppShell>
    </ProtectedRoute>
  );
}
