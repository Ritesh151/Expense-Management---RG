from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

AnalyticsDatePreset = Literal[
    "this_week",
    "this_month",
    "last_month",
    "last_3_months",
    "last_6_months",
    "this_year",
    "last_year",
    "custom",
]

TrendGranularity = Literal["daily", "weekly", "monthly", "quarterly", "yearly"]

ReportType = Literal[
    "income",
    "expense",
    "cash_flow",
    "category",
    "account",
    "budget",
    "monthly_summary",
    "annual_summary",
]


class AnalyticsPeriodMeta(BaseModel):
    preset: AnalyticsDatePreset
    start_date: date
    end_date: date
    timezone: str
    currency: str
    minor_unit_exponent: int
    currencies_present: list[str] = Field(default_factory=list)


class OverviewAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    total_income_minor: int
    total_expenses_minor: int
    net_savings_minor: int
    savings_rate_pct: float | None
    total_assets_minor: int
    total_liabilities_minor: int
    net_worth_minor: int
    avg_monthly_income_minor: int
    avg_monthly_expenses_minor: int
    previous_income_minor: int
    previous_expenses_minor: int
    income_change_pct: float | None
    expense_change_pct: float | None


class AnalyticsSeriesPoint(BaseModel):
    bucket: str
    income_minor: int
    expense_minor: int
    net_minor: int
    savings_rate_pct: float | None = None
    transaction_count: int = 0


class CategoryAnalyticsItem(BaseModel):
    category_id: str | None
    category_name: str
    color: str
    is_archived: bool = False
    amount_minor: int
    transaction_count: int
    average_amount_minor: int
    percent_of_total: float
    previous_amount_minor: int
    change_pct: float | None


class AccountAnalyticsItem(BaseModel):
    account_id: str
    account_name: str
    account_type: str
    is_liability: bool
    currency: str
    minor_unit_exponent: int
    current_balance_minor: int
    outstanding_liability_minor: int
    credits_minor: int
    debits_minor: int
    net_cash_flow_minor: int
    transaction_count: int


class PaymentMethodSlice(BaseModel):
    method: str
    amount_minor: int
    transaction_count: int
    percent_of_total: float


class MerchantSpendItem(BaseModel):
    merchant: str
    amount_minor: int
    transaction_count: int


class TopTransactionRow(BaseModel):
    id: str
    title: str
    amount_minor: int
    category_name: str
    account_name: str
    occurred_at: datetime


class IncomeAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    total_income_minor: int
    average_income_minor: int
    highest_period: AnalyticsSeriesPoint | None
    series: list[AnalyticsSeriesPoint]
    by_category: list[CategoryAnalyticsItem]
    by_account: list[AccountAnalyticsItem]


class ExpenseAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    total_expenses_minor: int
    average_daily_minor: int
    average_monthly_minor: int
    series: list[AnalyticsSeriesPoint]
    by_category: list[CategoryAnalyticsItem]
    by_account: list[AccountAnalyticsItem]
    by_payment_method: list[PaymentMethodSlice]
    by_merchant: list[MerchantSpendItem]
    largest_expenses: list[TopTransactionRow]


class CashFlowAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    cash_inflows_minor: int
    cash_outflows_minor: int
    net_cash_flow_minor: int
    monthly_series: list[AnalyticsSeriesPoint]
    weekly_series: list[AnalyticsSeriesPoint]


class SavingsAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    total_income_minor: int
    total_expenses_minor: int
    net_savings_minor: int
    savings_rate_pct: float | None
    best_month: AnalyticsSeriesPoint | None
    lowest_month: AnalyticsSeriesPoint | None
    series: list[AnalyticsSeriesPoint]
    note: str


class CategoriesAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    expense_categories: list[CategoryAnalyticsItem]
    income_categories: list[CategoryAnalyticsItem]


class AccountsAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    total_assets_minor: int
    total_liabilities_minor: int
    net_worth_minor: int
    accounts: list[AccountAnalyticsItem]
    multi_currency_accounts: bool


class TrendSignal(BaseModel):
    direction: Literal["increasing", "decreasing", "stable", "unusual_spike"]
    title: str
    detail: str


class TrendsAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    granularity: TrendGranularity
    series: list[AnalyticsSeriesPoint]
    signals: list[TrendSignal]


class ComparisonMetric(BaseModel):
    label: str
    period_a_minor: int
    period_b_minor: int
    absolute_diff_minor: int
    percent_diff: float | None
    direction: Literal["up", "down", "flat"]


class PeriodComparisonResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    period_a_label: str
    period_b_label: str
    metrics: list[ComparisonMetric]
    category_changes: list[CategoryAnalyticsItem]


class FinancialInsight(BaseModel):
    kind: Literal["expense_change", "income_source", "budget_alert", "savings", "insufficient_data"]
    title: str
    detail: str


class InsightsAnalyticsResponse(BaseModel):
    period: AnalyticsPeriodMeta
    insights: list[FinancialInsight]


class ReportRow(BaseModel):
    id: str
    label: str
    sublabel: str
    amount_minor: int
    secondary_amount_minor: int | None = None
    count: int | None = None
    currency: str
    minor_unit_exponent: int
    occurred_at: datetime | None = None


class FinancialReportResponse(BaseModel):
    report_type: ReportType
    period: AnalyticsPeriodMeta
    total_primary_minor: int
    total_secondary_minor: int
    rows: list[ReportRow]
    page: int
    page_size: int
    total_items: int
    total_pages: int
