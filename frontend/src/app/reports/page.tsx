"use client";

import * as React from "react";
import { AnalyticsControls } from "@/components/features/analytics/analytics-controls";
import { ProtectedRoute } from "@/components/features/auth/protected-route";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/feedback/skeleton";
import { AppShell } from "@/components/layout/app-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTransition } from "@/components/motion/page-transition";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { formatCompactDate, formatMinorCurrency } from "@/lib/format";
import { analyticsService } from "@/services/analytics-service";
import type {
  AnalyticsDatePreset,
  FinancialReportResponse,
  ReportType,
} from "@/types/analytics";

const REPORT_OPTIONS: { label: string; value: ReportType }[] = [
  { label: "Expense Report", value: "expense" },
  { label: "Income Report", value: "income" },
  { label: "Cash Flow Report", value: "cash_flow" },
  { label: "Category Report", value: "category" },
  { label: "Account Report", value: "account" },
  { label: "Budget Performance Report", value: "budget" },
  { label: "Monthly Financial Summary", value: "monthly_summary" },
  { label: "Annual Financial Summary", value: "annual_summary" },
];

export default function FinancialReportsPage() {
  const [reportType, setReportType] = React.useState<ReportType>("expense");
  const [preset, setPreset] = React.useState<AnalyticsDatePreset>("this_month");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [currency, setCurrency] = React.useState("");
  const [page, setPage] = React.useState(1);

  const [report, setReport] = React.useState<FinancialReportResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (preset === "custom" && (!startDate || !endDate)) return;
    let cancelled = false;
    analyticsService
      .getReport({
        report_type: reportType,
        preset,
        start_date: preset === "custom" ? startDate : undefined,
        end_date: preset === "custom" ? endDate : undefined,
        currency: currency || undefined,
        page,
        page_size: 25,
      })
      .then((res) => {
        if (!cancelled) {
          setReport(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to generate report.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reportType, preset, startDate, endDate, currency, page]);

  return (
    <ProtectedRoute>
      <AppShell>
        <PageContainer>
          <PageTransition>
            <PageHeader
              title="Financial Reports"
              description="Reproducible income, expense, cash flow, category, account, budget, and periodic summary reports."
            />

            <AnalyticsControls
              preset={preset}
              onPresetChange={(p) => {
                setPreset(p);
                setPage(1);
              }}
              startDate={startDate}
              endDate={endDate}
              onStartDateChange={setStartDate}
              onEndDateChange={setEndDate}
              currency={currency}
              onCurrencyChange={(c) => {
                setCurrency(c);
                setPage(1);
              }}
              currenciesPresent={report?.period.currencies_present}
            />

            <div className="mb-6 max-w-xs">
              <Select
                label="Report Type"
                value={reportType}
                onChange={(e) => {
                  setReportType(e.target.value as ReportType);
                  setPage(1);
                }}
                options={REPORT_OPTIONS}
              />
            </div>

            {loading && !report ? (
              <Skeleton className="h-72 rounded-xl" />
            ) : error ? (
              <ErrorState
                title="Unable to generate report"
                message={error}
                onRetry={() => window.location.reload()}
              />
            ) : report ? (
              <div className="overflow-hidden rounded-xl border border-border-subtle bg-surface-card shadow-xs">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-subtle bg-surface-subtle px-5 py-3.5">
                  <div>
                    <p className="text-small font-semibold text-text-primary">
                      {REPORT_OPTIONS.find((r) => r.value === report.report_type)?.label}
                    </p>
                    <p className="text-caption text-text-secondary">
                      {report.period.start_date} – {report.period.end_date} (
                      {report.period.currency})
                    </p>
                  </div>
                  <div className="text-right font-mono tabular-nums">
                    <p className="text-small font-semibold text-text-primary">
                      Total:{" "}
                      {formatMinorCurrency(
                        report.total_primary_minor,
                        report.period.currency,
                        report.period.minor_unit_exponent,
                      )}
                    </p>
                  </div>
                </div>

                {report.rows.length === 0 ? (
                  <p className="py-10 text-center text-small text-text-secondary">
                    No records match the selected report filters.
                  </p>
                ) : (
                  <div className="divide-y divide-border-subtle">
                    {report.rows.map((row) => (
                      <div
                        key={row.id}
                        className="flex items-center justify-between gap-4 px-5 py-3"
                      >
                        <div>
                          <p className="text-small font-medium text-text-primary">
                            {row.label}
                          </p>
                          <p className="text-caption text-text-secondary">
                            {row.sublabel}
                            {row.occurred_at ? ` · ${formatCompactDate(row.occurred_at)}` : ""}
                          </p>
                        </div>
                        <span className="font-mono text-small font-semibold tabular-nums text-text-primary">
                          {formatMinorCurrency(
                            row.amount_minor,
                            row.currency,
                            row.minor_unit_exponent,
                          )}
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {report.total_pages > 1 && (
                  <div className="flex items-center justify-between border-t border-border-subtle px-5 py-3">
                    <span className="text-caption text-text-secondary">
                      Page {report.page} of {report.total_pages}
                    </span>
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={page <= 1}
                        onClick={() => setPage((p) => Math.max(1, p - 1))}
                      >
                        Previous
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={page >= report.total_pages}
                        onClick={() => setPage((p) => p + 1)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            ) : null}
          </PageTransition>
        </PageContainer>
      </AppShell>
    </ProtectedRoute>
  );
}
