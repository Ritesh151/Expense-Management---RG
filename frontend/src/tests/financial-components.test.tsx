import { describe, expect, it, vi } from "vitest";
import { render } from "@testing-library/react";
import { screen } from "@testing-library/dom";
import { DEMO_TRANSACTIONS } from "@/features/dashboard/demo-data";
import { FinancialChartCard } from "@/components/charts/financial-chart-card";
import { BudgetProgress } from "@/components/dashboard/budget-progress";
import { CategoryBadge } from "@/components/dashboard/category-badge";
import { CurrencyDisplay } from "@/components/dashboard/currency-display";
import { StatCard } from "@/components/dashboard/stat-card";
import { TransactionTable } from "@/components/dashboard/transaction-table";
import { MotionProvider } from "@/providers/motion-provider";
import { formatMinorCurrency } from "@/lib/format";
import { DateFilterBar } from "@/components/dashboard/date-filter-bar";
import userEvent from "@testing-library/user-event";

describe("Financial UI Components", () => {
  it("formats CurrencyDisplay with explicit signs for income and expense", () => {
    render(
      <>
        <CurrencyDisplay amount={1250} type="income" showSign showIcon />
        <CurrencyDisplay amount={45.5} type="expense" showSign showIcon />
      </>,
    );

    expect(screen.getByText("+$1,250.00")).toBeInTheDocument();
    expect(screen.getByText("-$45.50")).toBeInTheDocument();
  });

  it("renders StatCard with demo badge and reduced-motion immediate value", () => {
    render(
      <MotionProvider>
        <StatCard
          label="Total Balance"
          value={24850.4}
          deltaLabel="+4.2% vs last month"
          trend="up"
          isDemo
        />
      </MotionProvider>,
    );

    expect(screen.getByText("Total Balance")).toBeInTheDocument();
    expect(screen.getByText("Demo")).toBeInTheDocument();
    expect(screen.getByText("$24,850.40")).toBeInTheDocument();
    expect(screen.getByText("+4.2% vs last month")).toBeInTheDocument();
  });

  it("renders BudgetProgress with non-color status indicators", () => {
    render(
      <MotionProvider>
        <BudgetProgress category="Groceries" spent={780} limit={900} />
        <BudgetProgress category="Transport" spent={420} limit={400} />
      </MotionProvider>,
    );

    expect(screen.getByText("Near limit")).toBeInTheDocument();
    expect(screen.getByText("Over budget")).toBeInTheDocument();
    expect(
      screen.getByRole("progressbar", { name: "Groceries budget utilization" }),
    ).toHaveAttribute("aria-valuenow", "87");
  });

  it("renders CategoryBadge, TransactionTable rows, and EmptyState", () => {
    const { rerender } = render(
      <>
        <CategoryBadge label="Utilities" />
        <TransactionTable transactions={DEMO_TRANSACTIONS.slice(0, 2)} />
      </>,
    );

    expect(screen.getByText("Utilities")).toBeInTheDocument();
    expect(screen.getAllByText("Monthly Salary Deposit").length).toBeGreaterThan(0);

    rerender(<TransactionTable transactions={[]} />);
    expect(screen.getByText("No transactions yet")).toBeInTheDocument();
  });

  it("renders FinancialChartCard with screen-reader summary", () => {
    render(
      <FinancialChartCard
        title="Income vs Expenses"
        srSummary="December income exceeded expenses by $2,929.40."
        isDemo
      >
        <div>Chart Placeholder</div>
      </FinancialChartCard>,
    );

    expect(screen.getByText("Demo Data")).toBeInTheDocument();
    expect(
      screen.getByText("December income exceeded expenses by $2,929.40."),
    ).toBeInTheDocument();
  });

  it("formats minor-unit currency and switches DateFilterBar presets", async () => {
    const user = userEvent.setup();
    const onPeriodChange = vi.fn();

    expect(formatMinorCurrency(785000, "USD", 2)).toBe("$7,850.00");
    expect(formatMinorCurrency(1500, "JPY", 0)).toBe("¥1,500");

    render(
      <DateFilterBar
        period="this_month"
        startDate=""
        endDate=""
        onPeriodChange={onPeriodChange}
        onCustomRangeChange={vi.fn()}
        onRefresh={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Last 3 Months" }));
    expect(onPeriodChange).toHaveBeenCalledWith("last_3_months");
  });
});
