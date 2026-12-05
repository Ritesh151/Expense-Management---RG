"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Archive,
  Bookmark,
  Download,
  Eye,
  Filter,
  Pencil,
  RotateCcw,
  Search,
  Tag,
  Trash2,
} from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { StatCard } from "@/components/dashboard/stat-card";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ConfirmationDialog } from "@/components/feedback/confirmation-dialog";
import { ErrorState } from "@/components/feedback/error-state";
import { Modal } from "@/components/feedback/modal";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ResponsiveGrid } from "@/components/layout/responsive-grid";
import { PageTransition } from "@/components/motion/page-transition";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { IconButton } from "@/components/ui/icon-button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/hooks/use-toast";
import {
  formatCompactDate,
  formatMinorCurrency,
  minorToDisplayNumber,
} from "@/lib/format";
import { fetchAccounts } from "@/services/account-service";
import { fetchManagedCategories } from "@/services/category-service";
import {
  createSavedFilter,
  deleteSavedFilter,
  exportTransactionsCsv,
  fetchSavedFilters,
  fetchTransactions,
  reverseTransaction,
  runBulkTransactionAction,
} from "@/services/transaction-service";
import type { AccountItem, ManagedCategoryItem } from "@/types/accounts";
import type {
  SavedFilterItem,
  TransactionDatePreset,
  TransactionFilterState,
  TransactionKind,
  TransactionListResponse,
  TransactionRecord,
  TransactionSort,
} from "@/types/transactions";

const DEFAULT_FILTERS: TransactionFilterState = {
  date_preset: "all",
  kind: "all",
  sort: "newest",
  include_archived: false,
};

function HighlightMatch({ text, query }: { text: string; query: string }) {
  const q = query.trim();
  if (!q) return <>{text}</>;
  const idx = text.toLowerCase().indexOf(q.toLowerCase());
  if (idx === -1) return <>{text}</>;
  return (
    <>
      {text.slice(0, idx)}
      <mark className="rounded bg-accent-soft-green px-0.5 text-text-primary">
        {text.slice(idx, idx + q.length)}
      </mark>
      {text.slice(idx + q.length)}
    </>
  );
}

function downloadCsvFile(csvContent: string, filename: string) {
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export default function TransactionsPage() {
  const router = useRouter();
  const { pushToast } = useToast();

  const [filters, setFilters] = React.useState<TransactionFilterState>(DEFAULT_FILTERS);
  const [searchInput, setSearchInput] = React.useState("");
  const [debouncedQuery, setDebouncedQuery] = React.useState("");
  const [showFilters, setShowFilters] = React.useState(false);
  const [page, setPage] = React.useState(1);

  const [data, setData] = React.useState<TransactionListResponse | null>(null);
  const [categories, setCategories] = React.useState<ManagedCategoryItem[]>([]);
  const [accounts, setAccounts] = React.useState<AccountItem[]>([]);
  const [savedFilters, setSavedFilters] = React.useState<SavedFilterItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [selectedIds, setSelectedIds] = React.useState<string[]>([]);
  const [saveModalOpen, setSaveModalOpen] = React.useState(false);
  const [saveFilterName, setSaveFilterName] = React.useState("");
  const [saveAsDefault, setSaveAsDefault] = React.useState(false);

  const [bulkCatModalOpen, setBulkCatModalOpen] = React.useState(false);
  const [bulkCategoryId, setBulkCategoryId] = React.useState("");
  const [bulkTagModalOpen, setBulkTagModalOpen] = React.useState(false);
  const [bulkTagsInput, setBulkTagsInput] = React.useState("");
  const [bulkArchiveOpen, setBulkArchiveOpen] = React.useState(false);
  const [bulkRunning, setBulkRunning] = React.useState(false);

  const [reverseTarget, setReverseTarget] = React.useState<TransactionRecord | null>(
    null,
  );
  const [reversing, setReversing] = React.useState(false);

  React.useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  React.useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchManagedCategories(undefined, true),
      fetchAccounts(true),
      fetchSavedFilters(),
    ])
      .then(([cats, accts, sfs]) => {
        if (!cancelled) {
          setCategories(cats);
          setAccounts(accts);
          setSavedFilters(sfs);
        }
      })
      .catch(() => {
        // Non-fatal metadata load
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const effectiveFilters = React.useMemo(
    () => ({ ...filters, q: debouncedQuery || undefined }),
    [filters, debouncedQuery],
  );

  const reloadList = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchTransactions(effectiveFilters, page, 20);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load transactions.");
    } finally {
      setLoading(false);
    }
  }, [effectiveFilters, page]);

  React.useEffect(() => {
    let cancelled = false;
    fetchTransactions(effectiveFilters, page, 20)
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load transactions.",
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
  }, [effectiveFilters, page]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  };

  const toggleSelectAllOnPage = () => {
    const pageIds = data?.items.map((i) => i.id) ?? [];
    const allSelected =
      pageIds.length > 0 && pageIds.every((id) => selectedIds.includes(id));
    setSelectedIds(allSelected ? [] : pageIds);
  };

  const handleSaveFilter = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!saveFilterName.trim()) return;
    try {
      const created = await createSavedFilter({
        name: saveFilterName.trim(),
        is_default: saveAsDefault,
        filters: effectiveFilters,
      });
      setSavedFilters((prev) => [created, ...prev]);
      setSaveModalOpen(false);
      setSaveFilterName("");
      setSaveAsDefault(false);
      pushToast({ title: "Saved filter created", variant: "success" });
    } catch (err) {
      pushToast({
        title: "Could not save filter",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    }
  };

  const handleApplySavedFilter = (sf: SavedFilterItem) => {
    setFilters(sf.filters);
    setSearchInput(sf.filters.q ?? "");
    setPage(1);
  };

  const handleDeleteSavedFilter = async (id: string) => {
    try {
      await deleteSavedFilter(id);
      setSavedFilters((prev) => prev.filter((f) => f.id !== id));
      pushToast({ title: "Saved filter removed", variant: "success" });
    } catch (err) {
      pushToast({
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    }
  };

  const handleExportAll = async () => {
    try {
      const res = await exportTransactionsCsv(effectiveFilters);
      downloadCsvFile(res.csv_content, res.filename);
      pushToast({ title: "CSV exported", variant: "success" });
    } catch (err) {
      pushToast({
        title: "Export failed",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    }
  };

  const handleBulkAction = async (
    action: "reassign_category" | "add_tags" | "archive" | "export",
  ) => {
    if (selectedIds.length === 0) return;
    setBulkRunning(true);
    try {
      const res = await runBulkTransactionAction({
        transaction_ids: selectedIds,
        action,
        category_id: action === "reassign_category" ? bulkCategoryId : null,
        tags:
          action === "add_tags"
            ? bulkTagsInput
                .split(",")
                .map((s) => s.trim())
                .filter(Boolean)
            : [],
      });
      if (action === "export" && res.csv_content) {
        downloadCsvFile(res.csv_content, "selected-transactions.csv");
      }
      pushToast({
        title: `Bulk ${action.replace("_", " ")} complete`,
        description: `${res.succeeded_ids.length} succeeded, ${res.failed.length} skipped.`,
        variant: res.failed.length > 0 ? "warning" : "success",
      });
      setSelectedIds([]);
      setBulkCatModalOpen(false);
      setBulkTagModalOpen(false);
      setBulkArchiveOpen(false);
      await reloadList();
    } catch (err) {
      pushToast({
        title: "Bulk action failed",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    } finally {
      setBulkRunning(false);
    }
  };

  const handleConfirmReverse = async () => {
    if (!reverseTarget) return;
    setReversing(true);
    try {
      await reverseTransaction(reverseTarget.id, "Reversed from transactions ledger");
      pushToast({ title: "Transaction reversed", variant: "success" });
      setReverseTarget(null);
      await reloadList();
    } catch (err) {
      pushToast({
        title: "Reversal failed",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    } finally {
      setReversing(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Transactions"
              description="Unified ledger across income, expenses, transfers, refunds, and reversals."
              actions={
                <div className="flex flex-wrap items-center gap-2">
                  <Button variant="secondary" onClick={handleExportAll}>
                    <Download className="mr-2 h-4 w-4" />
                    Export CSV
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() => setSaveModalOpen(true)}
                  >
                    <Bookmark className="mr-2 h-4 w-4" />
                    Save Filter
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() => setShowFilters((p) => !p)}
                  >
                    <Filter className="mr-2 h-4 w-4" />
                    {showFilters ? "Hide Filters" : "Filters"}
                  </Button>
                </div>
              }
            />

            {data?.summary.multi_currency_warning && (
              <div className="mb-4 rounded-xl border border-border-subtle bg-warning-bg px-4 py-2.5 text-small text-warning">
                Multiple currencies detected ({data.summary.currencies_present.join(", ")}
                ). Summary totals below are scoped strictly to {data.summary.currency}.
              </div>
            )}

            {data && (
              <ResponsiveGrid cols={4} className="mb-6">
                <StatCard
                  label="Total Income"
                  value={minorToDisplayNumber(
                    data.summary.total_income_minor,
                    data.summary.minor_unit_exponent,
                  )}
                  currency={data.summary.currency}
                  tone="income"
                  deltaLabel={`Largest: ${formatMinorCurrency(
                    data.summary.largest_income_minor,
                    data.summary.currency,
                    data.summary.minor_unit_exponent,
                  )}`}
                />
                <StatCard
                  label="Total Expenses"
                  value={minorToDisplayNumber(
                    data.summary.total_expenses_minor,
                    data.summary.minor_unit_exponent,
                  )}
                  currency={data.summary.currency}
                  tone="expense"
                  deltaLabel={`Avg: ${formatMinorCurrency(
                    data.summary.average_expense_minor,
                    data.summary.currency,
                    data.summary.minor_unit_exponent,
                  )}`}
                />
                <StatCard
                  label="Net Cash Flow"
                  value={minorToDisplayNumber(
                    data.summary.net_cash_flow_minor,
                    data.summary.minor_unit_exponent,
                  )}
                  currency={data.summary.currency}
                  tone={data.summary.net_cash_flow_minor >= 0 ? "income" : "expense"}
                  deltaLabel={`${data.summary.transaction_count} matching records`}
                />
                <StatCard
                  label="Total Transfers"
                  value={minorToDisplayNumber(
                    data.summary.total_transfers_minor,
                    data.summary.minor_unit_exponent,
                  )}
                  currency={data.summary.currency}
                  tone="accent"
                  deltaLabel="Excluded from income/expense"
                />
              </ResponsiveGrid>
            )}

            {savedFilters.length > 0 && (
              <div className="mb-4 flex flex-wrap items-center gap-2">
                <span className="text-caption font-medium text-text-secondary">
                  Saved Views:
                </span>
                {savedFilters.map((sf) => (
                  <div
                    key={sf.id}
                    className="inline-flex items-center gap-1 rounded-full border border-border-subtle bg-surface-card px-3 py-1 text-caption"
                  >
                    <button
                      type="button"
                      onClick={() => handleApplySavedFilter(sf)}
                      className="font-medium text-text-primary hover:text-accent-primary"
                    >
                      {sf.name}
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete saved filter ${sf.name}`}
                      onClick={() => handleDeleteSavedFilter(sf.id)}
                      className="ml-1 text-text-muted hover:text-danger-text"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}

            <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="relative w-full sm:w-80">
                <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-text-muted" />
                <Input
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search title, merchant, category, ref, ID..."
                  className="pl-9"
                />
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Select
                  value={filters.date_preset}
                  onChange={(e) => {
                    setFilters((f) => ({
                      ...f,
                      date_preset: e.target.value as TransactionDatePreset,
                    }));
                    setPage(1);
                  }}
                  options={[
                    { label: "All Dates", value: "all" },
                    { label: "Today", value: "today" },
                    { label: "Yesterday", value: "yesterday" },
                    { label: "Last 7 Days", value: "last_7_days" },
                    { label: "Last 30 Days", value: "last_30_days" },
                    { label: "This Week", value: "this_week" },
                    { label: "Last Week", value: "last_week" },
                    { label: "This Month", value: "this_month" },
                    { label: "Last Month", value: "last_month" },
                    { label: "This Year", value: "this_year" },
                    { label: "Custom Range", value: "custom" },
                  ]}
                />

                <Select
                  value={filters.kind}
                  onChange={(e) => {
                    setFilters((f) => ({
                      ...f,
                      kind: e.target.value as TransactionKind,
                    }));
                    setPage(1);
                  }}
                  options={[
                    { label: "All Types", value: "all" },
                    { label: "Income", value: "income" },
                    { label: "Expenses", value: "expense" },
                    { label: "Transfers", value: "transfer" },
                    { label: "Refunds", value: "refund" },
                    { label: "Reversals", value: "reversal" },
                    { label: "Adjustments", value: "adjustment" },
                  ]}
                />

                <Select
                  value={filters.sort}
                  onChange={(e) => {
                    setFilters((f) => ({
                      ...f,
                      sort: e.target.value as TransactionSort,
                    }));
                    setPage(1);
                  }}
                  options={[
                    { label: "Newest First", value: "newest" },
                    { label: "Oldest First", value: "oldest" },
                    { label: "Highest Amount", value: "highest_amount" },
                    { label: "Lowest Amount", value: "lowest_amount" },
                    { label: "Title A-Z", value: "title_asc" },
                    { label: "Recently Updated", value: "recently_updated" },
                  ]}
                />
              </div>
            </div>

            {showFilters && (
              <div className="mb-6 grid grid-cols-1 gap-3 rounded-xl border border-border-subtle bg-surface-card p-4 shadow-xs sm:grid-cols-2 lg:grid-cols-4">
                {filters.date_preset === "custom" && (
                  <>
                    <Input
                      label="Start Date"
                      type="date"
                      value={filters.start_date ?? ""}
                      onChange={(e) =>
                        setFilters((f) => ({ ...f, start_date: e.target.value || null }))
                      }
                    />
                    <Input
                      label="End Date"
                      type="date"
                      value={filters.end_date ?? ""}
                      onChange={(e) =>
                        setFilters((f) => ({ ...f, end_date: e.target.value || null }))
                      }
                    />
                  </>
                )}
                <Select
                  label="Category"
                  value={filters.category_id ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({
                      ...f,
                      category_id: e.target.value || null,
                    }))
                  }
                  options={[
                    { label: "All Categories", value: "" },
                    ...categories.map((c) => ({ label: c.name, value: c.id })),
                  ]}
                />
                <Select
                  label="Account"
                  value={filters.account_id ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, account_id: e.target.value || null }))
                  }
                  options={[
                    { label: "All Accounts", value: "" },
                    ...accounts.map((a) => ({ label: a.name, value: a.id })),
                  ]}
                />
                <Select
                  label="Status"
                  value={filters.status ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({
                      ...f,
                      status: (e.target.value || null) as
                        | "posted"
                        | "pending"
                        | "reversed"
                        | null,
                    }))
                  }
                  options={[
                    { label: "All Statuses", value: "" },
                    { label: "Posted", value: "posted" },
                    { label: "Pending", value: "pending" },
                    { label: "Reversed", value: "reversed" },
                  ]}
                />
                <Input
                  label="Merchant"
                  value={filters.merchant ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, merchant: e.target.value || null }))
                  }
                  placeholder="e.g. Amazon"
                />
                <Input
                  label="Tag"
                  value={filters.tag ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, tag: e.target.value || null }))
                  }
                  placeholder="e.g. travel"
                />
                <Input
                  label="Currency"
                  value={filters.currency ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({
                      ...f,
                      currency: e.target.value.toUpperCase() || null,
                    }))
                  }
                  placeholder="e.g. USD"
                  maxLength={3}
                />
                <div className="flex items-end gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setFilters(DEFAULT_FILTERS);
                      setSearchInput("");
                      setPage(1);
                    }}
                  >
                    Reset All Filters
                  </Button>
                </div>
              </div>
            )}

            {selectedIds.length > 0 && (
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-accent-primary/40 bg-accent-soft-green px-4 py-3">
                <span className="text-small font-medium text-text-primary">
                  {selectedIds.length} selected
                </span>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => handleBulkAction("export")}
                    disabled={bulkRunning}
                  >
                    <Download className="mr-1.5 h-3.5 w-3.5" />
                    Export
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => setBulkCatModalOpen(true)}
                  >
                    Reassign Category
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => setBulkTagModalOpen(true)}
                  >
                    <Tag className="mr-1.5 h-3.5 w-3.5" />
                    Add Tags
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => setBulkArchiveOpen(true)}
                  >
                    <Archive className="mr-1.5 h-3.5 w-3.5" />
                    Archive
                  </Button>
                </div>
              </div>
            )}

            {loading && !data ? (
              <div className="space-y-3">
                <Skeleton className="h-14 rounded-xl" />
                <Skeleton className="h-14 rounded-xl" />
                <Skeleton className="h-14 rounded-xl" />
              </div>
            ) : error ? (
              <ErrorState
                title="Could not load transactions"
                message={error}
                onRetry={reloadList}
              />
            ) : !data || data.items.length === 0 ? (
              <EmptyState
                title="No matching transactions"
                description="Try clearing your search or expanding the date and category filters."
                action={
                  <Button
                    variant="secondary"
                    onClick={() => {
                      setFilters(DEFAULT_FILTERS);
                      setSearchInput("");
                    }}
                  >
                    Clear Filters
                  </Button>
                }
              />
            ) : (
              <div className="overflow-hidden rounded-xl border border-border-subtle bg-surface-card shadow-xs">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-small">
                    <thead className="border-b border-border-subtle bg-surface-subtle text-caption font-medium text-text-secondary">
                      <tr>
                        <th className="w-10 px-4 py-3">
                          <Checkbox
                            aria-label="Select all on page"
                            checked={
                              data.items.length > 0 &&
                              data.items.every((i) => selectedIds.includes(i.id))
                            }
                            onChange={toggleSelectAllOnPage}
                          />
                        </th>
                        <th className="px-4 py-3">Transaction</th>
                        <th className="px-4 py-3">Type</th>
                        <th className="px-4 py-3">Category</th>
                        <th className="px-4 py-3">Account</th>
                        <th className="px-4 py-3">Date</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3 text-right">Amount</th>
                        <th className="px-4 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {data.items.map((tx) => {
                        const isPositive =
                          tx.type === "income" ||
                          (tx.type === "transfer" && tx.transfer_direction === "in");
                        return (
                          <tr
                            key={tx.id}
                            className="transition-colors hover:bg-surface-subtle/60"
                          >
                            <td className="px-4 py-3">
                              <Checkbox
                                aria-label={`Select ${tx.title}`}
                                checked={selectedIds.includes(tx.id)}
                                onChange={() => toggleSelect(tx.id)}
                              />
                            </td>
                            <td className="px-4 py-3">
                              <Link
                                href={`/transactions/${tx.id}`}
                                className="font-medium text-text-primary hover:text-accent-primary"
                              >
                                <HighlightMatch text={tx.title} query={debouncedQuery} />
                              </Link>
                              <p className="text-caption text-text-muted">
                                {tx.merchant ? `${tx.merchant} · ` : ""}
                                {tx.id.slice(-8)}
                              </p>
                            </td>
                            <td className="px-4 py-3">
                              <Badge
                                variant={
                                  tx.display_kind === "income" ||
                                  tx.display_kind === "refund"
                                    ? "income"
                                    : tx.display_kind === "transfer"
                                      ? "accent"
                                      : tx.display_kind === "reversal"
                                        ? "warning"
                                        : "neutral"
                                }
                              >
                                {tx.display_kind}
                              </Badge>
                            </td>
                            <td className="px-4 py-3 text-text-secondary">
                              {tx.category_name}
                            </td>
                            <td className="px-4 py-3 text-text-secondary">
                              {tx.account_name}
                            </td>
                            <td className="px-4 py-3 text-text-secondary">
                              {formatCompactDate(tx.occurred_at)}
                            </td>
                            <td className="px-4 py-3">
                              <Badge
                                variant={
                                  tx.status === "reversed"
                                    ? "warning"
                                    : tx.status === "pending"
                                      ? "info"
                                      : "income"
                                }
                              >
                                {tx.status}
                              </Badge>
                            </td>
                            <td
                              className={`px-4 py-3 text-right font-mono font-semibold tabular-nums ${
                                isPositive ? "text-income" : "text-text-primary"
                              }`}
                            >
                              {isPositive ? "+" : "-"}
                              {formatMinorCurrency(
                                tx.amount_minor,
                                tx.currency,
                                tx.minor_unit_exponent,
                              )}
                            </td>
                            <td className="px-4 py-3 text-right">
                              <div className="inline-flex items-center gap-1">
                                <IconButton
                                  aria-label={`View ${tx.title}`}
                                  onClick={() => router.push(`/transactions/${tx.id}`)}
                                >
                                  <Eye className="h-4 w-4" />
                                </IconButton>
                                {tx.status !== "reversed" && (
                                  <IconButton
                                    aria-label={`Edit ${tx.title}`}
                                    onClick={() =>
                                      router.push(`/transactions/${tx.id}/edit`)
                                    }
                                  >
                                    <Pencil className="h-4 w-4" />
                                  </IconButton>
                                )}
                                {tx.status === "posted" && tx.type !== "transfer" && (
                                  <IconButton
                                    aria-label={`Reverse ${tx.title}`}
                                    onClick={() => setReverseTarget(tx)}
                                  >
                                    <RotateCcw className="h-4 w-4" />
                                  </IconButton>
                                )}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {data.total_pages > 1 && (
                  <div className="flex items-center justify-between border-t border-border-subtle px-4 py-3">
                    <span className="text-caption text-text-secondary">
                      Page {data.page} of {data.total_pages} ({data.total_items} total)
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
                        disabled={page >= data.total_pages}
                        onClick={() => setPage((p) => p + 1)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </PageTransition>
        </PageContainer>

        <Modal
          open={saveModalOpen}
          onClose={() => setSaveModalOpen(false)}
          title="Save Filter View"
          description="Save the current search and filter combination for quick reuse."
        >
          <form onSubmit={handleSaveFilter} className="space-y-4">
            <Input
              label="Filter Name"
              value={saveFilterName}
              onChange={(e) => setSaveFilterName(e.target.value)}
              placeholder="e.g. Monthly Card Expenses"
              required
              maxLength={60}
            />
            <Checkbox
              label="Set as default view"
              checked={saveAsDefault}
              onChange={(e) => setSaveAsDefault(e.target.checked)}
            />
            <div className="flex justify-end gap-3 pt-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setSaveModalOpen(false)}
              >
                Cancel
              </Button>
              <Button type="submit">Save Filter</Button>
            </div>
          </form>
        </Modal>

        <Modal
          open={bulkCatModalOpen}
          onClose={() => setBulkCatModalOpen(false)}
          title="Bulk Reassign Category"
          description="Reassign selected income or expense transactions to a matching category."
        >
          <div className="space-y-4">
            <Select
              label="Target Category"
              value={bulkCategoryId}
              onChange={(e) => setBulkCategoryId(e.target.value)}
              options={[
                { label: "Select category...", value: "" },
                ...categories.map((c) => ({
                  label: `${c.name} (${c.type})`,
                  value: c.id,
                })),
              ]}
            />
            <div className="flex justify-end gap-3">
              <Button variant="secondary" onClick={() => setBulkCatModalOpen(false)}>
                Cancel
              </Button>
              <Button
                onClick={() => handleBulkAction("reassign_category")}
                disabled={!bulkCategoryId || bulkRunning}
              >
                Apply
              </Button>
            </div>
          </div>
        </Modal>

        <Modal
          open={bulkTagModalOpen}
          onClose={() => setBulkTagModalOpen(false)}
          title="Bulk Add Tags"
          description="Add comma-separated tags to all selected transactions."
        >
          <div className="space-y-4">
            <Input
              label="Tags (comma-separated)"
              value={bulkTagsInput}
              onChange={(e) => setBulkTagsInput(e.target.value)}
              placeholder="e.g. business, reimbursable"
            />
            <div className="flex justify-end gap-3">
              <Button variant="secondary" onClick={() => setBulkTagModalOpen(false)}>
                Cancel
              </Button>
              <Button
                onClick={() => handleBulkAction("add_tags")}
                disabled={!bulkTagsInput.trim() || bulkRunning}
              >
                Add Tags
              </Button>
            </div>
          </div>
        </Modal>

        <ConfirmationDialog
          open={bulkArchiveOpen}
          onClose={() => setBulkArchiveOpen(false)}
          onConfirm={() => handleBulkAction("archive")}
          title={`Archive ${selectedIds.length} transactions?`}
          description="Archived transactions are hidden from default views while preserving financial balances and audit history."
          confirmLabel="Archive"
          variant="danger"
          isLoading={bulkRunning}
        />

        <ConfirmationDialog
          open={Boolean(reverseTarget)}
          onClose={() => setReverseTarget(null)}
          onConfirm={handleConfirmReverse}
          title={`Reverse "${reverseTarget?.title ?? ""}"?`}
          description="Marks the transaction as reversed, records an audit entry, and excludes it from posted balances and budgets."
          confirmLabel="Reverse Transaction"
          variant="danger"
          isLoading={reversing}
        />
      </AppShell>
    </ProtectedRoute>
  );
}
