import { CategoryManager } from "@/components/features/categories/category-manager";

export default function ExpenseCategoriesPage() {
  return (
    <CategoryManager
      type="expense"
      title="Expense Categories"
      description="Create, edit, archive, or reassign categories for your expense records."
    />
  );
}
