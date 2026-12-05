"use client";

import * as React from "react";
import Link from "next/link";
import {
  Archive,
  ArrowLeft,
  Eye,
  Pencil,
  Plus,
  Search,
  Tags,
  Trash2,
} from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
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
import { IconButton } from "@/components/ui/icon-button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/hooks/use-toast";
import { formatCompactDate, formatMinorCurrency } from "@/lib/format";
import {
  createManagedCategory,
  deleteOrReassignCategory,
  fetchCategoryTransactions,
  fetchManagedCategories,
  updateManagedCategory,
} from "@/services/category-service";
import type {
  AccountTransactionsResponse,
  ManagedCategoryItem,
} from "@/types/accounts";

const CATEGORY_COLORS = [
  "#577A62",
  "#2F5D50",
  "#3B6E8C",
  "#8A6B3E",
  "#7B4F6D",
  "#9B4D4D",
];

interface CategoryManagerProps {
  type: "income" | "expense";
  title: string;
  description: string;
}

export function CategoryManager({ type, title, description }: CategoryManagerProps) {
  const { pushToast } = useToast();

  const [categories, setCategories] = React.useState<ManagedCategoryItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [search, setSearch] = React.useState("");
  const [showInactive, setShowInactive] = React.useState(true);

  const [editorOpen, setEditorOpen] = React.useState(false);
  const [editingCategory, setEditingCategory] =
    React.useState<ManagedCategoryItem | null>(null);
  const [formName, setFormName] = React.useState("");
  const [formDescription, setFormDescription] = React.useState("");
  const [formColor, setFormColor] = React.useState("#577A62");
  const [saving, setSaving] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  const [deleteTarget, setDeleteTarget] =
    React.useState<ManagedCategoryItem | null>(null);
  const [reassignId, setReassignId] = React.useState("");
  const [deleting, setDeleting] = React.useState(false);

  const [historyTarget, setHistoryTarget] =
    React.useState<ManagedCategoryItem | null>(null);
  const [historyData, setHistoryData] =
    React.useState<AccountTransactionsResponse | null>(null);
  const [historyLoading, setHistoryLoading] = React.useState(false);

  const reloadCategories = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await fetchManagedCategories(type, true);
      setCategories(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load categories.");
    } finally {
      setLoading(false);
    }
  }, [type]);

  React.useEffect(() => {
    let cancelled = false;
    fetchManagedCategories(type, true)
      .then((list) => {
        if (!cancelled) {
          setCategories(list);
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
  }, [type]);

  const filteredCategories = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    return categories.filter((cat) => {
      if (!showInactive && !cat.is_active) return false;
      if (!q) return true;
      return (
        cat.name.toLowerCase().includes(q) ||
        (cat.description ?? "").toLowerCase().includes(q)
      );
    });
  }, [categories, search, showInactive]);

  const openCreateModal = () => {
    setEditingCategory(null);
    setFormName("");
    setFormDescription("");
    setFormColor("#577A62");
    setFormError(null);
    setEditorOpen(true);
  };

  const openEditModal = (cat: ManagedCategoryItem) => {
    setEditingCategory(cat);
    setFormName(cat.name);
    setFormDescription(cat.description ?? "");
    setFormColor(cat.color);
    setFormError(null);
    setEditorOpen(true);
  };

  const handleSaveCategory = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = formName.trim();
    if (!trimmed) {
      setFormError("Category name is required.");
      return;
    }

    setSaving(true);
    setFormError(null);
    try {
      if (editingCategory) {
        await updateManagedCategory(editingCategory.id, {
          name: trimmed,
          description: formDescription.trim() || null,
          color: formColor,
        });
        pushToast({ title: "Category updated", variant: "success" });
      } else {
        await createManagedCategory({
          name: trimmed,
          type,
          description: formDescription.trim() || null,
          color: formColor,
          icon: "tag",
          is_active: true,
        });
        pushToast({ title: "Category created", variant: "success" });
      }
      setEditorOpen(false);
      await reloadCategories();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not save category.");
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (cat: ManagedCategoryItem) => {
    try {
      await updateManagedCategory(cat.id, { is_active: !cat.is_active });
      pushToast({
        title: cat.is_active ? "Category archived" : "Category activated",
        variant: "success",
      });
      await reloadCategories();
    } catch (err) {
      pushToast({
        title: "Action failed",
        description: err instanceof Error ? err.message : "Unable to update category.",
        variant: "error",
      });
    }
  };

  const openDeleteModal = (cat: ManagedCategoryItem) => {
    setDeleteTarget(cat);
    const firstAlternative = categories.find(
      (c) => c.id !== cat.id && c.is_active,
    );
    setReassignId(firstAlternative?.id ?? "");
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      const msg = await deleteOrReassignCategory(
        deleteTarget.id,
        deleteTarget.transaction_count > 0 && reassignId ? reassignId : undefined,
      );
      pushToast({
        title: "Category updated",
        description: msg,
        variant: "success",
      });
      setDeleteTarget(null);
      await reloadCategories();
    } catch (err) {
      pushToast({
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Could not delete category.",
        variant: "error",
      });
    } finally {
      setDeleting(false);
    }
  };

  const openHistoryModal = async (cat: ManagedCategoryItem) => {
    setHistoryTarget(cat);
    setHistoryData(null);
    setHistoryLoading(true);
    try {
      const data = await fetchCategoryTransactions(cat.id, 1, 20);
      setHistoryData(data);
    } catch (err) {
      pushToast({
        title: "Failed to load transactions",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "error",
      });
    } finally {
      setHistoryLoading(false);
    }
  };

  const reassignOptions = categories
    .filter((c) => c.id !== deleteTarget?.id && c.is_active)
    .map((c) => ({ label: c.name, value: c.id }));

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title={title}
              description={description}
              actions={
                <div className="flex flex-wrap items-center gap-2.5">
                  <Link href="/categories">
                    <Button variant="secondary">
                      <ArrowLeft className="mr-2 h-4 w-4" />
                      All Categories
                    </Button>
                  </Link>
                  <Button onClick={openCreateModal}>
                    <Plus className="mr-2 h-4 w-4" />
                    New Category
                  </Button>
                </div>
              }
            />

            <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="relative w-full sm:w-72">
                <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-text-muted" />
                <Input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search categories..."
                  className="pl-9"
                />
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowInactive((prev) => !prev)}
              >
                {showInactive ? "Hide Archived" : "Show Archived"}
              </Button>
            </div>

            {loading ? (
              <ResponsiveGrid cols={3}>
                <Skeleton className="h-36 rounded-xl" />
                <Skeleton className="h-36 rounded-xl" />
                <Skeleton className="h-36 rounded-xl" />
              </ResponsiveGrid>
            ) : error ? (
              <ErrorState
                title="Could not load categories"
                message={error}
                onRetry={reloadCategories}
              />
            ) : filteredCategories.length === 0 ? (
              <EmptyState
                title="No matching categories"
                description="Create a custom category or clear your search filter."
                action={<Button onClick={openCreateModal}>New Category</Button>}
              />
            ) : (
              <ResponsiveGrid cols={3}>
                {filteredCategories.map((cat) => (
                  <div
                    key={cat.id}
                    className="flex flex-col justify-between rounded-xl border border-border-subtle bg-surface-card p-5 shadow-xs"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <span
                            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-white"
                            style={{ backgroundColor: cat.color }}
                          >
                            <Tags className="h-4 w-4" />
                          </span>
                          <div>
                            <h3 className="text-body font-semibold text-text-primary">
                              {cat.name}
                            </h3>
                            <p className="text-caption text-text-muted">
                              {cat.transaction_count}{" "}
                              {cat.transaction_count === 1
                                ? "transaction"
                                : "transactions"}
                            </p>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {cat.is_system && <Badge variant="neutral">Default</Badge>}
                          <Badge variant={cat.is_active ? "income" : "warning"}>
                            {cat.is_active ? "Active" : "Archived"}
                          </Badge>
                        </div>
                      </div>

                      {cat.description && (
                        <p className="mt-3 text-small text-text-secondary">
                          {cat.description}
                        </p>
                      )}
                    </div>

                    <div className="mt-4 flex items-center justify-between border-t border-border-subtle pt-3">
                      <div className="flex items-center gap-1">
                        <IconButton
                          aria-label={`View transactions for ${cat.name}`}
                          onClick={() => openHistoryModal(cat)}
                        >
                          <Eye className="h-4 w-4" />
                        </IconButton>
                        <IconButton
                          aria-label={`Edit ${cat.name}`}
                          onClick={() => openEditModal(cat)}
                        >
                          <Pencil className="h-4 w-4" />
                        </IconButton>
                        <IconButton
                          aria-label={
                            cat.is_active ? `Archive ${cat.name}` : `Activate ${cat.name}`
                          }
                          onClick={() => handleToggleActive(cat)}
                        >
                          <Archive className="h-4 w-4" />
                        </IconButton>
                      </div>
                      <IconButton
                        aria-label={`Delete ${cat.name}`}
                        onClick={() => openDeleteModal(cat)}
                      >
                        <Trash2 className="h-4 w-4 text-danger-text" />
                      </IconButton>
                    </div>
                  </div>
                ))}
              </ResponsiveGrid>
            )}
          </PageTransition>
        </PageContainer>

        <Modal
          open={editorOpen}
          onClose={() => setEditorOpen(false)}
          title={editingCategory ? `Edit ${editingCategory.name}` : "Create Category"}
          description={`Organize your ${type} entries with clear labels and colors.`}
        >
          <form onSubmit={handleSaveCategory} className="space-y-4">
            {formError && (
              <div
                role="alert"
                className="rounded-lg border border-danger-border bg-danger-soft px-3 py-2 text-small text-danger-text"
              >
                {formError}
              </div>
            )}

            <Input
              label="Category Name"
              value={formName}
              onChange={(e) => setFormName(e.target.value)}
              placeholder="e.g. Consulting"
              required
              maxLength={50}
            />

            <Textarea
              label="Description (Optional)"
              value={formDescription}
              onChange={(e) => setFormDescription(e.target.value)}
              placeholder="What belongs in this category?"
              maxLength={200}
              rows={2}
            />

            <div className="space-y-2">
              <span className="text-small font-medium text-text-primary">Color</span>
              <div className="flex flex-wrap gap-2">
                {CATEGORY_COLORS.map((swatch) => (
                  <button
                    key={swatch}
                    type="button"
                    onClick={() => setFormColor(swatch)}
                    aria-label={`Select color ${swatch}`}
                    className={`h-7 w-7 rounded-full border-2 ${
                      formColor.toUpperCase() === swatch.toUpperCase()
                        ? "scale-110 border-text-primary"
                        : "border-transparent"
                    }`}
                    style={{ backgroundColor: swatch }}
                  />
                ))}
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setEditorOpen(false)}
                disabled={saving}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? "Saving..." : editingCategory ? "Save Changes" : "Create"}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal
          open={Boolean(deleteTarget)}
          onClose={() => setDeleteTarget(null)}
          title={`Remove "${deleteTarget?.name ?? ""}"?`}
          description={
            deleteTarget && deleteTarget.transaction_count > 0
              ? `This category has ${deleteTarget.transaction_count} linked transactions. Choose a replacement category to reassign them, or archive without reassignment.`
              : "This unused category will be permanently deleted."
          }
        >
          <div className="space-y-4">
            {deleteTarget &&
              deleteTarget.transaction_count > 0 &&
              reassignOptions.length > 0 && (
                <Select
                  label="Reassign Transactions To (Optional)"
                  value={reassignId}
                  onChange={(e) => setReassignId(e.target.value)}
                  options={[
                    { label: "Archive without reassigning", value: "" },
                    ...reassignOptions,
                  ]}
                />
              )}

            <div className="flex justify-end gap-3 pt-2">
              <Button
                variant="secondary"
                onClick={() => setDeleteTarget(null)}
                disabled={deleting}
              >
                Cancel
              </Button>
              <Button variant="danger" onClick={handleConfirmDelete} disabled={deleting}>
                {deleting ? "Processing..." : "Confirm"}
              </Button>
            </div>
          </div>
        </Modal>

        <Modal
          open={Boolean(historyTarget)}
          onClose={() => setHistoryTarget(null)}
          title={`${historyTarget?.name ?? ""} Transactions`}
          description="Recent transactions assigned to this category."
        >
          {historyLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-12 rounded-lg" />
              <Skeleton className="h-12 rounded-lg" />
            </div>
          ) : !historyData || historyData.items.length === 0 ? (
            <p className="py-6 text-center text-small text-text-secondary">
              No transactions recorded for this category yet.
            </p>
          ) : (
            <div className="max-h-80 divide-y divide-border-subtle overflow-y-auto">
              {historyData.items.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between gap-3 py-2.5"
                >
                  <div>
                    <p className="text-small font-medium text-text-primary">
                      {item.title}
                    </p>
                    <p className="text-caption text-text-secondary">
                      {formatCompactDate(item.occurred_at)}
                    </p>
                  </div>
                  <span className="font-mono text-small font-semibold tabular-nums text-text-primary">
                    {formatMinorCurrency(
                      item.amount_minor,
                      item.currency,
                      item.minor_unit_exponent,
                    )}
                  </span>
                </div>
              ))}
            </div>
          )}
        </Modal>
      </AppShell>
    </ProtectedRoute>
  );
}
