import * as React from "react";
import { cn } from "@/lib/cn";

export type BadgeVariant =
  | "neutral"
  | "accent"
  | "income"
  | "expense"
  | "warning"
  | "info";

const variantClasses: Record<BadgeVariant, string> = {
  neutral: "bg-bg-secondary text-text-secondary border-border-default",
  accent: "bg-accent-soft-green text-accent-primary border-transparent",
  income: "bg-income-bg text-income border-transparent",
  expense: "bg-expense-bg text-expense border-transparent",
  warning: "bg-warning-bg text-warning border-transparent",
  info: "bg-info-bg text-info border-transparent",
};

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export function Badge({
  className,
  variant = "neutral",
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-caption font-medium whitespace-nowrap",
        variantClasses[variant],
        className,
      )}
      {...props}
    >
      {children}
    </span>
  );
}
