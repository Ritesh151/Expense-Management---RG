import { CategoryBadge } from "@/components/dashboard/category-badge";
import { CurrencyDisplay } from "@/components/dashboard/currency-display";
import { formatCompactDate } from "@/lib/format";
import { cn } from "@/lib/cn";
import type { DemoTransaction } from "@/types/dashboard";

export interface TransactionItemProps {
  transaction: DemoTransaction;
  className?: string;
}

export function TransactionItem({
  transaction,
  className,
}: TransactionItemProps) {
  return (
    <div
      className={cn(
        "flex items-center justify-between gap-3 rounded-[var(--radius-md)] border border-border-default bg-bg-surface p-3.5 transition-colors hover:bg-bg-ivory",
        className,
      )}
    >
      <div className="min-w-0 flex-1">
        <p className="truncate text-small font-medium text-text-primary">
          {transaction.title}
        </p>
        <div className="mt-1 flex flex-wrap items-center gap-2">
          <CategoryBadge
            label={transaction.category}
            tone={transaction.categoryTone}
          />
          <span className="text-caption text-text-muted">
            {formatCompactDate(transaction.date)}
          </span>
        </div>
      </div>

      <div className="shrink-0 text-right">
        <CurrencyDisplay
          amount={transaction.amount}
          type={transaction.type}
          showSign
          showIcon
          className="text-small font-semibold"
        />
        <p className="mt-0.5 text-caption text-text-muted">
          {transaction.accountName}
        </p>
      </div>
    </div>
  );
}
