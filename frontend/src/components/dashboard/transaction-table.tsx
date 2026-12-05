import { CategoryBadge } from "@/components/dashboard/category-badge";
import { CurrencyDisplay } from "@/components/dashboard/currency-display";
import { TransactionItem } from "@/components/dashboard/transaction-item";
import { EmptyState } from "@/components/dashboard/empty-state";
import { formatCompactDate } from "@/lib/format";
import { cn } from "@/lib/cn";
import type { DemoTransaction } from "@/types/dashboard";

export interface TransactionTableProps {
  transactions: DemoTransaction[];
  className?: string;
}

export function TransactionTable({
  transactions,
  className,
}: TransactionTableProps) {
  if (transactions.length === 0) {
    return (
      <EmptyState
        title="No transactions yet"
        description="Your recent income and expenses will appear here."
      />
    );
  }

  return (
    <div className={cn("w-full", className)}>
      {/* Mobile card list (prevents horizontal overflow) */}
      <div className="flex flex-col gap-2.5 md:hidden">
        {transactions.map((tx) => (
          <TransactionItem key={tx.id} transaction={tx} />
        ))}
      </div>

      {/* Desktop / Tablet clean table */}
      <div className="hidden overflow-x-auto rounded-[var(--radius-md)] border border-border-default bg-bg-surface md:block">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-border-default bg-bg-ivory text-caption text-text-secondary">
              <th scope="col" className="px-4 py-3 font-medium">
                Description
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Category
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Account
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Date
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Amount
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-default">
            {transactions.map((tx) => (
              <tr
                key={tx.id}
                className="transition-colors hover:bg-bg-ivory/80"
              >
                <td className="px-4 py-3 text-small font-medium text-text-primary">
                  {tx.title}
                </td>
                <td className="px-4 py-3">
                  <CategoryBadge label={tx.category} tone={tx.categoryTone} />
                </td>
                <td className="px-4 py-3 text-small text-text-secondary">
                  {tx.accountName}
                </td>
                <td className="text-numeric px-4 py-3 text-small text-text-secondary">
                  {formatCompactDate(tx.date)}
                </td>
                <td className="px-4 py-3 text-right">
                  <CurrencyDisplay
                    amount={tx.amount}
                    type={tx.type}
                    showSign
                    showIcon
                    className="text-small"
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
