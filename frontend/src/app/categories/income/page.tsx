import { CategoryManager } from "@/components/features/categories/category-manager";

export default function IncomeCategoriesPage() {
  return (
    <CategoryManager
      type="income"
      title="Income Categories"
      description="Create, edit, archive, or reassign categories for your income records."
    />
  );
}
