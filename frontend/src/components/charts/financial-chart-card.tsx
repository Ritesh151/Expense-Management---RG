import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";

export interface FinancialChartCardProps {
  title: string;
  subtitle?: string;
  srSummary: string;
  isDemo?: boolean;
  headerAction?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}

export function FinancialChartCard({
  title,
  subtitle,
  srSummary,
  isDemo = false,
  headerAction,
  children,
  className,
}: FinancialChartCardProps) {
  return (
    <section
      aria-label={title}
      className={cn(
        "rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-5 shadow-[var(--shadow-xs)] transition-shadow duration-200 hover:shadow-[var(--shadow-sm)] sm:p-6",
        className,
      )}
    >
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-h3 text-text-primary">{title}</h2>
            {isDemo ? <Badge variant="neutral">Demo Data</Badge> : null}
          </div>
          {subtitle ? (
            <p className="mt-0.5 text-caption text-text-secondary">{subtitle}</p>
          ) : null}
        </div>
        {headerAction}
      </div>

      <p className="sr-only">{srSummary}</p>

      <div className="w-full" aria-hidden="true">
        {children}
      </div>
    </section>
  );
}
