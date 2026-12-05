"use client";

import * as React from "react";
import { TrendingDown, TrendingUp, Minus } from "lucide-react";
import { AnimatedNumber } from "@/components/motion/animated-number";
import { formatCurrency } from "@/lib/format";
import { cn } from "@/lib/cn";

export interface StatCardProps {
  label: string;
  value: number;
  currency?: string;
  deltaLabel?: string;
  trend?: "up" | "down" | "neutral";
  tone?: "default" | "income" | "expense" | "accent";
  icon?: React.ReactNode;
  isDemo?: boolean;
  className?: string;
}

export function StatCard({
  label,
  value,
  currency = "USD",
  deltaLabel,
  trend = "neutral",
  tone = "default",
  icon,
  isDemo = false,
  className,
}: StatCardProps) {
  const formatter = React.useCallback(
    (num: number) => formatCurrency(num, currency),
    [currency],
  );

  const TrendIcon =
    trend === "up" ? TrendingUp : trend === "down" ? TrendingDown : Minus;

  const trendColor =
    trend === "up"
      ? "bg-income-bg text-income"
      : trend === "down"
        ? "bg-expense-bg text-expense"
        : "bg-bg-secondary text-text-secondary";

  const iconTint =
    tone === "income"
      ? "bg-income-bg text-income"
      : tone === "expense"
        ? "bg-expense-bg text-expense"
        : tone === "accent"
          ? "bg-accent-soft-green text-accent-primary"
          : "bg-bg-secondary text-text-primary";

  return (
    <article
      className={cn(
        "group rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] transition-all duration-200 hover:-translate-y-0.5 hover:border-border-strong hover:shadow-[var(--shadow-sm)]",
        className,
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <p className="text-small font-medium text-text-secondary">{label}</p>
            {isDemo ? (
              <span className="rounded bg-bg-secondary px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-text-muted">
                Demo
              </span>
            ) : null}
          </div>
          <p className="text-numeric mt-2 text-2xl font-semibold text-text-primary sm:text-[1.625rem]">
            <AnimatedNumber value={value} formatter={formatter} />
          </p>
        </div>
        {icon ? (
          <div
            className={cn(
              "flex h-10 w-10 shrink-0 items-center justify-center rounded-[var(--radius-md)] transition-transform duration-200 group-hover:scale-105",
              iconTint,
            )}
          >
            {icon}
          </div>
        ) : null}
      </div>

      {deltaLabel ? (
        <div className="mt-4 flex items-center gap-2">
          <span
            className={cn(
              "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-caption font-medium",
              trendColor,
            )}
          >
            <TrendIcon className="h-3 w-3" aria-hidden="true" />
            <span>{deltaLabel}</span>
          </span>
        </div>
      ) : null}
    </article>
  );
}
