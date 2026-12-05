from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.utils.date_ranges import DatePeriodPreset


class PeriodComparison(BaseModel):
    current_minor: int
    previous_minor: int
    delta_minor: int
    delta_percent: float | None
    trend: Literal["up", "down", "neutral"]


class DashboardSummaryResponse(BaseModel):
    period: DatePeriodPreset
    start_date: date
    end_date: date
    timezone: str
    currency: str
    currency_symbol: str
    minor_unit_exponent: int
    total_balance: PeriodComparison
    total_income: PeriodComparison
    total_expenses: PeriodComparison
    net_savings: PeriodComparison
    savings_rate_percent: float
    health_status: Literal["healthy", "balanced", "deficit", "no_activity"]


class CashFlowPoint(BaseModel):
    bucket: str
    label: str
    income_minor: int
    expense_minor: int
    net_cash_flow_minor: int


class CashFlowResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    granularity: Literal["day", "week", "month"]
    points: list[CashFlowPoint]


class IncomeExpenseResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    points: list[CashFlowPoint]


class SpendingTrendPoint(BaseModel):
    bucket: str
    label: str
    expense_minor: int


class SpendingTrendResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    granularity: Literal["day", "week", "month"]
    points: list[SpendingTrendPoint]


class CategoryBreakdownItem(BaseModel):
    category_id: str | None
    category_name: str
    color: str
    amount_minor: int
    percentage: float


class CategoryBreakdownResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    total_expense_minor: int
    categories: list[CategoryBreakdownItem]


class RecentTransactionItem(BaseModel):
    id: str
    title: str
    category_name: str
    account_name: str
    occurred_at: datetime
    type: Literal["income", "expense", "transfer"]
    status: Literal["posted", "pending", "reversed"]
    is_refund: bool
    amount_minor: int
    currency: str
    minor_unit_exponent: int


class RecentTransactionsResponse(BaseModel):
    items: list[RecentTransactionItem]
    page: int
    page_size: int
    total_items: int
    total_pages: int


class BudgetOverviewItem(BaseModel):
    budget_id: str
    category_id: str | None
    category_name: str
    month: str
    limit_minor: int
    spent_minor: int
    remaining_minor: int
    utilization_percent: float
    status: Literal["on_track", "warning", "exceeded"]


class BudgetOverviewResponse(BaseModel):
    month: str
    currency: str
    minor_unit_exponent: int
    total_limit_minor: int
    total_spent_minor: int
    total_remaining_minor: int
    items: list[BudgetOverviewItem]
