"use client";

import { RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/cn";
import type { DatePeriodPreset } from "@/types/dashboard";

const PERIOD_OPTIONS: { value: DatePeriodPreset; label: string }[] = [
  { value: "today", label: "Today" },
  { value: "this_week", label: "This Week" },
  { value: "this_month", label: "This Month" },
  { value: "last_month", label: "Last Month" },
  { value: "last_3_months", label: "Last 3 Months" },
  { value: "this_year", label: "This Year" },
  { value: "custom", label: "Custom" },
];

export interface DateFilterBarProps {
  period: DatePeriodPreset;
  startDate: string;
  endDate: string;
  onPeriodChange: (period: DatePeriodPreset) => void;
  onCustomRangeChange: (start: string, end: string) => void;
  onRefresh: () => void;
  isRefreshing?: boolean;
}

export function DateFilterBar({
  period,
  startDate,
  endDate,
  onPeriodChange,
  onCustomRangeChange,
  onRefresh,
  isRefreshing = false,
}: DateFilterBarProps) {
  return (
    <div className="mb-6 flex flex-col gap-3 rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-3 shadow-[var(--shadow-xs)] sm:p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="group"
          aria-label="Financial period filter"
          className="flex flex-1 items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0"
        >
          {PERIOD_OPTIONS.map((opt) => {
            const active = period === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                aria-pressed={active}
                onClick={() => onPeriodChange(opt.value)}
                className={cn(
                  "shrink-0 rounded-[var(--radius-sm)] px-3 py-1.5 text-caption font-medium transition-colors",
                  active
                    ? "bg-accent-primary text-white shadow-xs"
                    : "bg-bg-ivory text-text-secondary hover:bg-bg-secondary hover:text-text-primary",
                )}
              >
                {opt.label}
              </button>
            );
          })}
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={onRefresh}
          isLoading={isRefreshing}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
        >
          Refresh
        </Button>
      </div>

      {period === "custom" ? (
        <div className="flex flex-col gap-3 border-t border-border-default pt-3 sm:flex-row sm:items-end">
          <div className="w-full sm:w-44">
            <Input
              label="Start date"
              type="date"
              value={startDate}
              onChange={(e) => onCustomRangeChange(e.target.value, endDate)}
            />
          </div>
          <div className="w-full sm:w-44">
            <Input
              label="End date"
              type="date"
              value={endDate}
              onChange={(e) => onCustomRangeChange(startDate, e.target.value)}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
