from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.recurrence import RecurringFrequency

ExpensePaymentMethod = Literal[
    "cash",
    "upi",
    "debit_card",
    "credit_card",
    "bank_transfer",
    "net_banking",
    "wallet",
    "other",
]

RecurringExpenseStatus = Literal["active", "paused", "cancelled"]
OccurrenceLifecycleStatus = Literal["scheduled", "due", "paid", "skipped", "failed"]


class StrictExpenseModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ExpenseCategoryCreate(StrictExpenseModel):
    name: str = Field(..., min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    icon: str = Field(default="receipt", min_length=1, max_length=40)
    color: str = Field(default="#B96B65", pattern=r"^#[0-9A-Fa-f]{6}$")
    is_active: bool = True


class ExpenseCategoryUpdate(StrictExpenseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    icon: str | None = Field(default=None, min_length=1, max_length=40)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    is_active: bool | None = None


class ExpenseCategoryPublic(BaseModel):
    id: str
    name: str
    description: str | None
    icon: str
    color: str
    category_type: Literal["expense"]
    is_active: bool
    is_system: bool
    created_at: datetime


class ExpenseAttachmentPublic(BaseModel):
    attachment_id: str
    original_filename: str
    mime_type: str
    size_bytes: int
    uploaded_at: datetime


class ExpenseCreate(StrictExpenseModel):
    title: str = Field(..., min_length=1, max_length=120)
    amount_minor: int = Field(..., gt=0, le=100_000_000_000)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    category_id: str = Field(..., min_length=24, max_length=24)
    account_id: str = Field(..., min_length=24, max_length=24)
    payment_method: ExpensePaymentMethod = "debit_card"
    occurred_at: datetime
    merchant: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=500)
    reference_number: str | None = Field(default=None, max_length=80)
    tags: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, val: str | None) -> str | None:
        return val.upper() if val else None

    @field_validator("tags")
    @classmethod
    def sanitize_tags(cls, tags: list[str]) -> list[str]:
        cleaned: list[str] = []
        for t in tags:
            s = t.strip().lower()
            if s and len(s) <= 24 and s not in cleaned:
                cleaned.append(s)
        return cleaned


class ExpenseUpdate(StrictExpenseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount_minor: int | None = Field(default=None, gt=0, le=100_000_000_000)
    category_id: str | None = Field(default=None, min_length=24, max_length=24)
    account_id: str | None = Field(default=None, min_length=24, max_length=24)
    payment_method: ExpensePaymentMethod | None = None
    occurred_at: datetime | None = None
    merchant: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=500)
    reference_number: str | None = Field(default=None, max_length=80)
    tags: list[str] | None = Field(default=None, max_length=10)

    @field_validator("tags")
    @classmethod
    def sanitize_tags(cls, tags: list[str] | None) -> list[str] | None:
        if tags is None:
            return None
        cleaned: list[str] = []
        for t in tags:
            s = t.strip().lower()
            if s and len(s) <= 24 and s not in cleaned:
                cleaned.append(s)
        return cleaned


class ExpensePublic(BaseModel):
    id: str
    title: str
    amount_minor: int
    currency: str
    minor_unit_exponent: int
    category_id: str | None
    category_name: str
    category_color: str
    account_id: str
    account_name: str
    account_type: str
    payment_method: ExpensePaymentMethod
    occurred_at: datetime
    merchant: str | None
    description: str | None
    notes: str | None
    reference_number: str | None
    tags: list[str]
    attachments: list[ExpenseAttachmentPublic]
    status: Literal["posted", "pending", "reversed"]
    recurring_source_id: str | None
    created_at: datetime
    updated_at: datetime


class ExpenseListResponse(BaseModel):
    items: list[ExpensePublic]
    page: int
    page_size: int
    total_items: int
    total_pages: int


class ExpenseSummaryResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    total_expenses_minor: int
    today_expenses_minor: int
    current_month_expenses_minor: int
    previous_month_expenses_minor: int
    average_daily_spending_minor: int
    highest_spending_category: str | None
    highest_spending_category_minor: int
    month_over_month_percent: float | None


class ExpenseSeriesPoint(BaseModel):
    bucket: str
    label: str
    amount_minor: int


class ExpenseBreakdownItem(BaseModel):
    key: str
    label: str
    color: str
    amount_minor: int
    percentage: float


class ExpenseAnalyticsResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    daily_series: list[ExpenseSeriesPoint]
    weekly_series: list[ExpenseSeriesPoint]
    monthly_series: list[ExpenseSeriesPoint]
    yearly_series: list[ExpenseSeriesPoint]
    category_spending: list[ExpenseBreakdownItem]
    account_spending: list[ExpenseBreakdownItem]
    payment_method_distribution: list[ExpenseBreakdownItem]


class RecurringExpenseCreate(StrictExpenseModel):
    title: str = Field(..., min_length=1, max_length=120)
    amount_minor: int = Field(..., gt=0, le=100_000_000_000)
    category_id: str = Field(..., min_length=24, max_length=24)
    account_id: str = Field(..., min_length=24, max_length=24)
    payment_method: ExpensePaymentMethod = "debit_card"
    merchant: str | None = Field(default=None, max_length=100)
    frequency: RecurringFrequency
    custom_interval_days: int = Field(default=1, ge=1, le=365)
    start_date: datetime
    end_date: datetime | None = None
    reminder_days_before: int = Field(default=2, ge=0, le=30)
    auto_pay: bool = False
    status: RecurringExpenseStatus = "active"
    description: str | None = Field(default=None, max_length=500)


class RecurringExpenseUpdate(StrictExpenseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount_minor: int | None = Field(default=None, gt=0, le=100_000_000_000)
    category_id: str | None = Field(default=None, min_length=24, max_length=24)
    account_id: str | None = Field(default=None, min_length=24, max_length=24)
    payment_method: ExpensePaymentMethod | None = None
    merchant: str | None = Field(default=None, max_length=100)
    frequency: RecurringFrequency | None = None
    custom_interval_days: int | None = Field(default=None, ge=1, le=365)
    end_date: datetime | None = None
    reminder_days_before: int | None = Field(default=None, ge=0, le=30)
    auto_pay: bool | None = None
    status: RecurringExpenseStatus | None = None
    description: str | None = Field(default=None, max_length=500)


class RecurringOccurrencePublic(BaseModel):
    id: str
    recurring_id: str
    scheduled_for_utc: datetime
    amount_minor: int
    currency: str
    status: OccurrenceLifecycleStatus
    transaction_id: str | None


class RecurringExpensePublic(BaseModel):
    id: str
    title: str
    amount_minor: int
    currency: str
    minor_unit_exponent: int
    category_id: str
    category_name: str
    account_id: str
    account_name: str
    payment_method: ExpensePaymentMethod
    merchant: str | None
    frequency: RecurringFrequency
    custom_interval_days: int
    start_date: datetime
    next_occurrence: datetime
    end_date: datetime | None
    reminder_days_before: int
    auto_pay: bool
    status: RecurringExpenseStatus
    description: str | None
    due_occurrences: list[RecurringOccurrencePublic]
    created_at: datetime
    updated_at: datetime
