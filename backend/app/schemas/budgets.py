from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

BudgetType = Literal["monthly", "weekly", "yearly", "custom", "category", "overall"]
BudgetFrequency = Literal["weekly", "monthly", "yearly", "custom", "one_time"]
BudgetStatus = Literal["active", "archived", "completed", "upcoming"]
RolloverPolicy = Literal["none", "carry_unused", "carry_all"]
AlertType = Literal["approaching_limit", "nearly_exhausted", "exceeded", "period_completed"]


class StrictBudgetModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _validate_object_id_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in values:
        if len(item) != 24 or not all(ch in "0123456789abcdefABCDEF" for ch in item):
            raise ValueError(f"Invalid identifier '{item}'")
        if item not in seen:
            seen.add(item)
            cleaned.append(item)
    return cleaned


def _validate_thresholds(values: list[int]) -> list[int]:
    cleaned = sorted({int(v) for v in values})
    for v in cleaned:
        if v < 1 or v > 500:
            raise ValueError("Alert thresholds must be between 1 and 500 percent")
    return cleaned


class BudgetCreate(StrictBudgetModel):
    name: str = Field(..., min_length=1, max_length=80)
    budget_type: BudgetType = "monthly"
    amount_minor: int = Field(..., gt=0, le=100_000_000_000)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    start_date: date
    end_date: date
    frequency: BudgetFrequency = "monthly"
    category_ids: list[str] = Field(default_factory=list)
    account_ids: list[str] = Field(default_factory=list)
    alert_thresholds: list[int] = Field(default_factory=lambda: [50, 75, 90, 100])
    notifications_enabled: bool = True
    rollover_policy: RolloverPolicy = "none"
    notes: str | None = Field(default=None, max_length=400)
    status: Literal["active", "archived"] = "active"
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str) -> str:
        return v.upper()

    @field_validator("category_ids", "account_ids")
    @classmethod
    def validate_ids(cls, v: list[str]) -> list[str]:
        return _validate_object_id_list(v)

    @field_validator("alert_thresholds")
    @classmethod
    def validate_thresholds(cls, v: list[int]) -> list[int]:
        return _validate_thresholds(v)

    @model_validator(mode="after")
    def validate_dates(self) -> "BudgetCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must not precede start_date")
        if self.budget_type == "category" and not self.category_ids:
            raise ValueError("At least one category is required for a category budget")
        return self


class BudgetUpdate(StrictBudgetModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    budget_type: BudgetType | None = None
    amount_minor: int | None = Field(default=None, gt=0, le=100_000_000_000)
    start_date: date | None = None
    end_date: date | None = None
    frequency: BudgetFrequency | None = None
    category_ids: list[str] | None = None
    account_ids: list[str] | None = None
    alert_thresholds: list[int] | None = None
    notifications_enabled: bool | None = None
    rollover_policy: RolloverPolicy | None = None
    notes: str | None = Field(default=None, max_length=400)
    status: Literal["active", "archived"] | None = None
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("category_ids", "account_ids")
    @classmethod
    def validate_ids(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return _validate_object_id_list(v)

    @field_validator("alert_thresholds")
    @classmethod
    def validate_thresholds(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return None
        return _validate_thresholds(v)


class BudgetDuplicateRequest(StrictBudgetModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    start_date: date | None = None
    end_date: date | None = None
    apply_rollover: bool = False


class BudgetSettingsUpdate(StrictBudgetModel):
    default_budget_currency: str | None = Field(default=None, min_length=3, max_length=3)
    default_alert_thresholds: list[int] | None = None
    budget_notifications_enabled: bool | None = None
    default_rollover_policy: RolloverPolicy | None = None
    week_starts_on: Literal["monday", "sunday"] | None = None
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("default_budget_currency")
    @classmethod
    def upper_currency(cls, v: str | None) -> str | None:
        return v.upper() if v is not None else None

    @field_validator("default_alert_thresholds")
    @classmethod
    def validate_thresholds(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return None
        return _validate_thresholds(v)


class BudgetSettingsPublic(BaseModel):
    default_budget_currency: str
    default_alert_thresholds: list[int]
    budget_notifications_enabled: bool
    default_rollover_policy: RolloverPolicy
    week_starts_on: Literal["monday", "sunday"]
    timezone: str


class BudgetCategoryRef(BaseModel):
    id: str
    name: str
    color: str
    icon: str
    is_active: bool


class BudgetAccountRef(BaseModel):
    id: str
    name: str
    currency: str


class BudgetPublic(BaseModel):
    id: str
    name: str
    budget_type: BudgetType
    frequency: BudgetFrequency
    status: Literal["active", "archived"]
    effective_status: BudgetStatus
    currency: str
    minor_unit_exponent: int
    amount_minor: int
    rollover_amount_minor: int
    effective_limit_minor: int
    spent_minor: int
    remaining_minor: int
    utilization_pct: float
    is_overspent: bool
    start_date: date
    end_date: date
    timezone: str
    category_ids: list[str]
    categories: list[BudgetCategoryRef]
    account_ids: list[str]
    accounts: list[BudgetAccountRef]
    alert_thresholds: list[int]
    notifications_enabled: bool
    rollover_policy: RolloverPolicy
    notes: str | None
    created_at: datetime
    updated_at: datetime


class BudgetDashboardTotals(BaseModel):
    currency: str
    minor_unit_exponent: int
    total_budget_minor: int
    total_spent_minor: int
    total_remaining_minor: int
    overall_utilization_pct: float
    active_count: int
    completed_count: int
    overspent_count: int
    upcoming_count: int


class BudgetListResponse(BaseModel):
    items: list[BudgetPublic]
    summary: BudgetDashboardTotals
    page: int
    page_size: int
    total_items: int
    total_pages: int


class BudgetTransactionItem(BaseModel):
    id: str
    title: str
    amount_minor: int
    is_refund: bool
    currency: str
    minor_unit_exponent: int
    category_id: str | None
    category_name: str
    account_id: str | None
    account_name: str
    occurred_at: datetime


class BudgetCategoryUsage(BaseModel):
    category_id: str | None
    category_name: str
    color: str
    budgeted_minor: int
    spent_minor: int
    remaining_minor: int
    utilization_pct: float
    is_overspent: bool


class BudgetAlertPublic(BaseModel):
    id: str
    budget_id: str
    budget_name: str
    period_key: str
    threshold_pct: int
    alert_type: AlertType
    utilization_pct: float
    spent_minor: int
    limit_minor: int
    currency: str
    minor_unit_exponent: int
    delivery_status: Literal["delivered", "skipped_disabled"]
    is_read: bool
    message: str
    created_at: datetime


class BudgetSummaryResponse(BaseModel):
    budget: BudgetPublic
    eligible_transactions: list[BudgetTransactionItem]
    category_breakdown: list[BudgetCategoryUsage]
    alerts: list[BudgetAlertPublic]


class MonthlyBudgetPoint(BaseModel):
    month: str
    budgeted_minor: int
    spent_minor: int
    utilization_pct: float


class BudgetRecommendation(BaseModel):
    kind: Literal["overspending", "spending_increase", "under_budget", "insufficient_data"]
    title: str
    detail: str
    category_name: str | None = None


class BudgetAnalyticsResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    monthly_performance: list[MonthlyBudgetPoint]
    category_spending: list[BudgetCategoryUsage]
    overspending_count: int
    total_budgeted_minor: int
    total_spent_minor: int
    overall_utilization_pct: float
    recommendations: list[BudgetRecommendation]
