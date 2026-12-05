"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeftRight,
  CreditCard,
  Eye,
  Landmark,
  Pencil,
  Plus,
  RotateCcw,
  ShieldCheck,
  Wallet,
} from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { StatCard } from "@/components/dashboard/stat-card";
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
import { IconButton } from "@/components/ui/icon-button";
import { useToast } from "@/hooks/use-toast";
import {
  formatCompactDate,
  formatMinorCurrency,
  minorToDisplayNumber,
} from "@/lib/format";
import { fetchAccountsSummary, reverseTransfer } from "@/services/account-service";
import {
  ACCOUNT_TYPE_LABELS,
  type AccountItem,
  type AccountsSummaryResponse,
  type TransferItem,
} from "@/types/accounts";

export default function AccountsPage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [summary, setSummary] = React.useState<AccountsSummaryResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [showArchived, setShowArchived] = React.useState(false);
  const [transferOpen, setTransferOpen] = React.useState(false);
  const [transferSourceId, setTransferSourceId] = React.useState<string | undefined>(
    undefined,
  );
  const [reverseTarget, setReverseTarget] = React.useState<TransferItem | null>(null);
  const [reversing, setReversing] = React.useState(false);

  const loadSummary = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAccountsSummary();
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load accounts.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    let cancelled = false;
    fetchAccountsSummary()
      .then((data) => {
        if (!cancelled) {
          setSummary(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load accounts.");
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

  const visibleAccounts = React.useMemo(() => {
    const all = summary?.accounts ?? [];
    return showArchived ? all : all.filter((a) => !a.is_archived);
  }, [summary, showArchived]);

  const handleConfirmReverse = async () => {
    if (!reverseTarget) return;
    setReversing(true);
    try {
      await reverseTransfer(reverseTarget.id);
      pushToast({
        title: "Transfer reversed",
        description: "Reversal legs have been posted and balances updated.",
        variant: "success",
      });
      setReverseTarget(null);
      await loadSummary();
    } catch (err) {
      pushToast({
        title: "Failed to reverse transfer",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    } finally {
      setReversing(false);
    }
  };

  const openTransferFrom = (account?: AccountItem) => {
    setTransferSourceId(account?.id);
    setTransferOpen(true);
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Accounts &amp; Wallets"
              description="Manage bank accounts, cash, wallets, investments, credit card liabilities, and transfers."
              actions={
                <div className="flex flex-wrap items-center gap-2.5">
                  <Button
                    variant="secondary"
                    onClick={() => openTransferFrom()}
                    disabled={!summary || summary.active_accounts_count < 2}
                  >
                    <ArrowLeftRight className="mr-2 h-4 w-4" />
                    Transfer
                  </Button>
                  <Link href="/accounts/new">
                    <Button>
                      <Plus className="mr-2 h-4 w-4" />
                      Add Account
                    </Button>
                  </Link>
                </div>
              }
            />

            {loading ? (
              <div className="space-y-6">
                <ResponsiveGrid cols={4}>
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                  <Skeleton className="h-28 rounded-xl" />
                </ResponsiveGrid>
                <ResponsiveGrid cols={3}>
                  <Skeleton className="h-44 rounded-xl" />
                  <Skeleton className="h-44 rounded-xl" />
                  <Skeleton className="h-44 rounded-xl" />
                </ResponsiveGrid>
              </div>
            ) : error ? (
              <ErrorState
                title="Could not load accounts"
                message={error}
                onRetry={loadSummary}
              />
            ) : summary ? (
              <div className="space-y-8">
                <ResponsiveGrid cols={4}>
                  <StatCard
                    label="Total Assets"
                    value={minorToDisplayNumber(
                      summary.total_assets_minor,
                      summary.minor_unit_exponent,
                    )}
                    currency={summary.currency}
                    tone="income"
                    icon={<Landmark className="h-4 w-4" />}
                    deltaLabel="Positive asset balances"
                  />
                  <StatCard
                    label="Total Liabilities"
                    value={minorToDisplayNumber(
                      summary.total_liabilities_minor,
                      summary.minor_unit_exponent,
                    )}
                    currency={summary.currency}
                    tone="expense"
                    icon={<CreditCard className="h-4 w-4" />}
                    deltaLabel="Credit card outstanding"
                  />
                  <StatCard
                    label="Net Worth"
                    value={minorToDisplayNumber(
                      summary.net_worth_minor,
                      summary.minor_unit_exponent,
                    )}
                    currency={summary.currency}
                    tone="accent"
                    icon={<ShieldCheck className="h-4 w-4" />}
                    deltaLabel="Assets minus liabilities"
                  />
                  <div className="rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs">
                    <div className="flex items-center justify-between text-caption font-medium text-text-secondary">
                      <span>Active Accounts</span>
                      <Wallet className="h-4 w-4 text-accent-primary" />
                    </div>
                    <p className="mt-3 font-mono text-2xl font-semibold tabular-nums text-text-primary">
                      {summary.active_accounts_count}
                    </p>
                    <p className="mt-1 text-caption text-text-muted">
                      {summary.accounts.length - summary.active_accounts_count} archived
                    </p>
                  </div>
                </ResponsiveGrid>

                <section className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-h3 font-semibold text-text-primary">
                      Your Accounts
                    </h2>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setShowArchived((prev) => !prev)}
                    >
                      {showArchived ? "Hide Archived" : "Show Archived"}
                    </Button>
                  </div>

                  {visibleAccounts.length === 0 ? (
                    <EmptyState
                      title="No accounts found"
                      description="Add your bank account, cash wallet, or credit card to start tracking balances."
                      action={
                        <Link href="/accounts/new">
                          <Button>Add Account</Button>
                        </Link>
                      }
                    />
                  ) : (
                    <ResponsiveGrid cols={3}>
                      {visibleAccounts.map((account) => {
                        const utilizationPct =
                          account.is_liability &&
                          account.credit_limit_minor &&
                          account.credit_limit_minor > 0
                            ? Math.min(
                                100,
                                Math.round(
                                  (account.outstanding_liability_minor /
                                    account.credit_limit_minor) *
                                    100,
                                ),
                              )
                            : null;

                        return (
                          <div
                            key={account.id}
                            className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs transition-colors hover:border-border-strong"
                          >
                            <div>
                              <div className="flex items-start justify-between gap-3">
                                <div className="flex items-center gap-3">
                                  <span
                                    className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-white"
                                    style={{ backgroundColor: account.color }}
                                  >
                                    {account.is_liability ? (
                                      <CreditCard className="h-5 w-5" />
                                    ) : (
                                      <Landmark className="h-5 w-5" />
                                    )}
                                  </span>
                                  <div>
                                    <div className="flex items-center gap-2">
                                      <h3 className="text-body font-semibold text-text-primary">
                                        {account.name}
                                      </h3>
                                      {account.is_default && (
                                        <Badge variant="income">Default</Badge>
                                      )}
                                      {account.is_archived && (
                                        <Badge variant="warning">Archived</Badge>
                                      )}
                                    </div>
                                    <p className="text-caption text-text-secondary">
                                      {ACCOUNT_TYPE_LABELS[account.account_type]}
                                      {account.institution_name
                                        ? ` · ${account.institution_name}`
                                        : ""}
                                      {account.masked_identifier
                                        ? ` · ${account.masked_identifier}`
                                        : ""}
                                    </p>
                                  </div>
                                </div>
                              </div>

                              <div className="mt-5">
                                <p className="text-caption text-text-muted">
                                  {account.is_liability
                                    ? "Outstanding Liability"
                                    : "Current Balance"}
                                </p>
                                <p
                                  className={`mt-1 font-mono text-xl font-semibold tabular-nums ${
                                    account.is_liability &&
                                    account.outstanding_liability_minor > 0
                                      ? "text-danger-text"
                                      : "text-text-primary"
                                  }`}
                                >
                                  {formatMinorCurrency(
                                    account.is_liability
                                      ? account.outstanding_liability_minor
                                      : account.current_balance_minor,
                                    account.currency,
                                    account.minor_unit_exponent,
                                  )}
                                </p>
                              </div>

                              {account.is_liability && account.credit_limit_minor != null && (
                                <div className="mt-3 space-y-1.5">
                                  <div className="flex justify-between text-caption text-text-secondary">
                                    <span>
                                      Available:{" "}
                                      <span className="font-mono tabular-nums text-text-primary">
                                        {formatMinorCurrency(
                                          account.available_credit_minor ?? 0,
                                          account.currency,
                                          account.minor_unit_exponent,
                                        )}
                                      </span>
                                    </span>
                                    <span>
                                      Limit:{" "}
                                      <span className="font-mono tabular-nums">
                                        {formatMinorCurrency(
                                          account.credit_limit_minor,
                                          account.currency,
                                          account.minor_unit_exponent,
                                        )}
                                      </span>
                                    </span>
                                  </div>
                                  {utilizationPct != null && (
                                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-muted">
                                      <div
                                        className="h-full rounded-full bg-accent-primary transition-all"
                                        style={{ width: `${utilizationPct}%` }}
                                      />
                                    </div>
                                  )}
                                </div>
                              )}
                            </div>

                            <div className="mt-5 flex items-center justify-between border-t border-border-subtle pt-3">
                              <div className="flex items-center gap-1">
                                <IconButton
                                  aria-label={`View ${account.name}`}
                                  onClick={() => router.push(`/accounts/${account.id}`)}
                                >
                                  <Eye className="h-4 w-4" />
                                </IconButton>
                                <IconButton
                                  aria-label={`Edit ${account.name}`}
                                  onClick={() =>
                                    router.push(`/accounts/${account.id}/edit`)
                                  }
                                >
                                  <Pencil className="h-4 w-4" />
                                </IconButton>
                              </div>
                              {!account.is_archived && summary.active_accounts_count >= 2 && (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => openTransferFrom(account)}
                                >
                                  <ArrowLeftRight className="mr-1.5 h-3.5 w-3.5" />
                                  Transfer
                                </Button>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </ResponsiveGrid>
                  )}
                </section>

                <section className="space-y-4">
                  <h2 className="text-h3 font-semibold text-text-primary">
                    Recent Transfers
                  </h2>

                  {summary.recent_transfers.length === 0 ? (
                    <div className="rounded-xl border border-border-subtle bg-surface-card p-6 text-center text-small text-text-secondary">
                      No account transfers recorded yet.
                    </div>
                  ) : (
                    <div className="overflow-hidden rounded-xl border border-border-subtle bg-surface-card">
                      <div className="divide-y divide-border-subtle">
                        {summary.recent_transfers.map((txf) => (
                          <div
                            key={txf.id}
                            className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between"
                          >
                            <div className="space-y-1">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="text-small font-semibold text-text-primary">
                                  {txf.source_account_name} &rarr;{" "}
                                  {txf.destination_account_name}
                                </span>
                                <Badge
                                  variant={
                                    txf.status === "reversed" ? "warning" : "income"
                                  }
                                >
                                  {txf.status}
                                </Badge>
                              </div>
                              <p className="text-caption text-text-secondary">
                                {formatCompactDate(txf.occurred_at)}
                                {txf.description ? ` · ${txf.description}` : ""}
                                {txf.reference_number ? ` · Ref: ${txf.reference_number}` : ""}
                              </p>
                            </div>

                            <div className="flex items-center gap-4">
                              <div className="text-right font-mono tabular-nums">
                                <p className="text-small font-semibold text-text-primary">
                                  {formatMinorCurrency(
                                    txf.source_amount_minor,
                                    txf.source_currency,
                                    txf.source_exponent,
                                  )}
                                </p>
                                {txf.source_currency !== txf.destination_currency && (
                                  <p className="text-caption text-text-secondary">
                                    &rarr;{" "}
                                    {formatMinorCurrency(
                                      txf.destination_amount_minor,
                                      txf.destination_currency,
                                      txf.destination_exponent,
                                    )}{" "}
                                    (@ {txf.exchange_rate})
                                  </p>
                                )}
                              </div>
                              {txf.status === "posted" && (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => setReverseTarget(txf)}
                                >
                                  <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
                                  Reverse
                                </Button>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </section>
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>

        <TransferModal
          open={transferOpen}
          onClose={() => setTransferOpen(false)}
          accounts={summary?.accounts ?? []}
          defaultSourceId={transferSourceId}
          onSuccess={() => {
            pushToast({
              title: "Transfer completed",
              description: "Both account balances have been updated.",
              variant: "success",
            });
            void loadSummary();
          }}
        />

        <ConfirmationDialog
          open={Boolean(reverseTarget)}
          onClose={() => setReverseTarget(null)}
          onConfirm={handleConfirmReverse}
          title="Reverse Transfer?"
          description="This posts offsetting reversal entries to both accounts and marks the transfer as reversed while preserving the audit trail."
          confirmLabel="Reverse Transfer"
          variant="danger"
          isLoading={reversing}
        />
      </AppShell>
    </ProtectedRoute>
  );
}
