"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { AnalyticsDatePreset } from "@/types/analytics";

const ANALYTICS_TABS = [
  { href: "/analytics", label: "Overview" },
  { href: "/analytics/income", label: "Income" },
  { href: "/analytics/expenses", label: "Expenses" },
  { href: "/analytics/cash-flow", label: "Cash Flow" },
  { href: "/analytics/categories", label: "Categories" },
  { href: "/analytics/accounts", label: "Accounts" },
  { href: "/analytics/trends", label: "Trends" },
  { href: "/reports", label: "Reports" },
];

export const ANALYTICS_PRESET_OPTIONS: { label: string; value: AnalyticsDatePreset }[] = [
  { label: "This Week", value: "this_week" },
  { label: "This Month", value: "this_month" },
  { label: "Last Month", value: "last_month" },
  { label: "Last 3 Months", value: "last_3_months" },
  { label: "Last 6 Months", value: "last_6_months" },
  { label: "This Year", value: "this_year" },
  { label: "Last Year", value: "last_year" },
  { label: "Custom Range", value: "custom" },
];

interface AnalyticsControlsProps {
  preset: AnalyticsDatePreset;
  onPresetChange: (p: AnalyticsDatePreset) => void;
  startDate: string;
  endDate: string;
  onStartDateChange: (v: string) => void;
  onEndDateChange: (v: string) => void;
  currency?: string;
  onCurrencyChange?: (c: string) => void;
  currenciesPresent?: string[];
}

export function AnalyticsControls({
  preset,
  onPresetChange,
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
  currency = "",
  onCurrencyChange,
  currenciesPresent = [],
}: AnalyticsControlsProps) {
  const pathname = usePathname();

  return (
    <div className="mb-6 space-y-3">
      <nav aria-label="Analytics sections" className="flex flex-wrap gap-1.5">
        {ANALYTICS_TABS.map((tab) => {
          const active = pathname === tab.href;
          return (
            <Link
              key={tab.href}
              href={tab.href}
              className={`rounded-lg border px-3 py-1.5 text-caption font-medium transition-colors ${
                active
                  ? "border-accent-primary bg-accent-soft-green text-accent-primary"
                  : "border-border-subtle bg-surface-card text-text-secondary hover:border-border-strong"
              }`}
            >
              {tab.label}
            </Link>
          );
        })}
      </nav>

      <div className="flex flex-wrap items-end gap-3">
        <Select
          label="Period"
          value={preset}
          onChange={(e) => onPresetChange(e.target.value as AnalyticsDatePreset)}
          options={ANALYTICS_PRESET_OPTIONS}
        />

        {preset === "custom" && (
          <>
            <Input
              label="Start Date"
              type="date"
              value={startDate}
              onChange={(e) => onStartDateChange(e.target.value)}
            />
            <Input
              label="End Date"
              type="date"
              value={endDate}
              onChange={(e) => onEndDateChange(e.target.value)}
            />
          </>
        )}

        {onCurrencyChange && currenciesPresent.length > 1 && (
          <Select
            label="Currency"
            value={currency}
            onChange={(e) => onCurrencyChange(e.target.value)}
            options={[
              { label: "Default", value: "" },
              ...currenciesPresent.map((c) => ({ label: c, value: c })),
            ]}
          />
        )}
      </div>
    </div>
  );
}
