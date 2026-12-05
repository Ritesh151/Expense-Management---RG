import { ArrowDownLeft, ArrowUpRight, ArrowLeftRight } from "lucide-react";
import { formatCurrency } from "@/lib/format";
import { cn } from "@/lib/cn";
import type { TransactionKind } from "@/types/dashboard";

export interface CurrencyDisplayProps {
  amount: number;
  currency?: string;
  type?: TransactionKind;
  showSign?: boolean;
  showIcon?: boolean;
  className?: string;
}

export function CurrencyDisplay({
  amount,
  currency = "USD",
  type,
  showSign = false,
  showIcon = false,
  className,
}: CurrencyDisplayProps) {
  const absFormatted = formatCurrency(Math.abs(amount), currency);
  const signPrefix =
    showSign && type === "income"
      ? "+"
      : showSign && type === "expense"
        ? "-"
        : amount < 0
          ? "-"
          : "";

  const colorClass =
    type === "income"
      ? "text-income"
      : type === "expense"
        ? "text-expense"
        : "text-text-primary";

  const Icon =
    type === "income"
      ? ArrowDownLeft
      : type === "expense"
        ? ArrowUpRight
        : ArrowLeftRight;

  return (
    <span
      className={cn(
        "text-numeric inline-flex items-center gap-1 font-medium",
        colorClass,
        className,
      )}
    >
      {showIcon && type ? (
        <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      ) : null}
      <span>
        {signPrefix}
        {absFormatted}
      </span>
    </span>
  );
}
