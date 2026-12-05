"use client";

import { motion } from "motion/react";
import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import { formatCurrency } from "@/lib/format";
import { MOTION_EASE } from "@/lib/motion";
import { cn } from "@/lib/cn";

export interface BudgetProgressProps {
  category: string;
  spent: number;
  limit: number;
  currency?: string;
  className?: string;
}

export function BudgetProgress({
  category,
  spent,
  limit,
  currency = "USD",
  className,
}: BudgetProgressProps) {
  const ratio = limit > 0 ? (spent / limit) * 100 : 0;
  const clampedPercent = Math.min(100, Math.max(0, ratio));
  const remaining = limit - spent;

  const status =
    ratio >= 100 ? "exceeded" : ratio >= 80 ? "warning" : "on_track";

  const barColor =
    status === "exceeded"
      ? "bg-expense"
      : status === "warning"
        ? "bg-warning"
        : "bg-accent-primary";

  const StatusIcon =
    status === "exceeded"
      ? ShieldAlert
      : status === "warning"
        ? AlertTriangle
        : CheckCircle2;

  const statusText =
    status === "exceeded"
      ? "Over budget"
      : status === "warning"
        ? "Near limit"
        : "On track";

  const statusColor =
    status === "exceeded"
      ? "text-expense"
      : status === "warning"
        ? "text-warning"
        : "text-income";

  return (
    <div
      className={cn(
        "rounded-[var(--radius-md)] border border-border-default bg-bg-ivory p-4",
        className,
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-small font-medium text-text-primary">
            {category}
          </span>
          <span
            className={cn(
              "inline-flex items-center gap-1 text-caption font-medium",
              statusColor,
            )}
          >
            <StatusIcon className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{statusText}</span>
          </span>
        </div>
        <span className="text-numeric text-caption font-semibold text-text-secondary">
          {ratio.toFixed(0)}%
        </span>
      </div>

      <div
        role="progressbar"
        aria-label={`${category} budget utilization`}
        aria-valuenow={Math.round(ratio)}
        aria-valuemin={0}
        aria-valuemax={100}
        className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-bg-secondary"
      >
        <motion.div
          initial={{ width: 0 }}
          whileInView={{ width: `${clampedPercent}%` }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.6, ease: MOTION_EASE }}
          className={cn("h-full rounded-full", barColor)}
        />
      </div>

      <div className="mt-2.5 flex items-center justify-between text-caption text-text-secondary">
        <span className="text-numeric">
          {formatCurrency(spent, currency)} of {formatCurrency(limit, currency)}
        </span>
        <span className="text-numeric font-medium">
          {remaining >= 0
            ? `${formatCurrency(remaining, currency)} left`
            : `${formatCurrency(Math.abs(remaining), currency)} over`}
        </span>
      </div>
    </div>
  );
}
