from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.recurrence import RecurringFrequency

PaymentMethod = Literal[
    "bank_transfer",
    "direct_deposit",
    "cash",
    "check",
    "card",
    "digital_wallet",
    "other",
]


class StrictIncomeModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class IncomeCategoryCreate(StrictIncomeModel):
    name: str = Field(..., min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    icon: str = Field(default="wallet", min_length=1, max_length=40)
    color: str = Field(default="#548466", pattern=r"^#[0-9A-Fa-f]{6}$")
    is_active: bool = True


class IncomeCategoryUpdate(StrictIncomeModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    icon: str | None = Field(default=None, min_length=1, max_length=40)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    is_active: bool | None = None


class IncomeCategoryPublic(BaseModel):
    id: str
    name: str
    description: str | None
    icon: str
    color: str
    is_active: bool
    is_system: bool
    created_at: datetime


class IncomeAccountOption(BaseModel):
    id: str
    name: str
    account_type: str
    currency: str
    minor_unit_exponent: int


class IncomeCreate(StrictIncomeModel):
    title: str = Field(..., min_length=1, max_length=120)
    amount_minor: int = Field(..., gt=0, le=100_000_000_000)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    category_id: str = Field(..., min_length=24, max_length=24)
    account_id: str = Field(..., min_length=24, max_length=24)
    payment_method: PaymentMethod = "bank_transfer"
    occurred_at: datetime
    description: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=500)
    reference_number: str | None = Field(default=None, max_length=80)
    attachment_name: str | None = Field(default=None, max_length=120)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, val: str | None) -> str | None:
        return val.upper() if val else None


class IncomeUpdate(StrictIncomeModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount_minor: int | None = Field(default=None, gt=0, le=100_000_000_000)
    category_id: str | None = Field(default=None, min_length=24, max_length=24)
    account_id: str | None = Field(default=None, min_length=24, max_length=24)
    payment_method: PaymentMethod | None = None
    occurred_at: datetime | None = None
    description: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=500)
    reference_number: str | None = Field(default=None, max_length=80)
    attachment_name: str | None = Field(default=None, max_length=120)


class IncomePublic(BaseModel):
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
    payment_method: PaymentMethod
    occurred_at: datetime
    description: str | None
    notes: str | None
    reference_number: str | None
    attachment_name: str | None
    status: Literal["posted", "pending", "reversed"]
    is_refund: bool
    recurring_source_id: str | None
    created_at: datetime
    updated_at: datetime


class IncomeListResponse(BaseModel):
    items: list[IncomePublic]
    page: int
    page_size: int
    total_items: int
    total_pages: int


class IncomeSummaryResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    total_income_minor: int
    refunds_minor: int
    current_month_income_minor: int
    previous_month_income_minor: int
    average_monthly_income_minor: int
    highest_income_source: str | None
    highest_income_source_minor: int
    income_growth_percent: float | None


class IncomeSeriesPoint(BaseModel):
    bucket: str
    label: str
    amount_minor: int


class IncomeCategoryBreakdown(BaseModel):
    category_id: str | None
    category_name: str
    color: str
    amount_minor: int
    percentage: float


class IncomeAnalyticsResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    monthly_series: list[IncomeSeriesPoint]
    yearly_series: list[IncomeSeriesPoint]
    category_distribution: list[IncomeCategoryBreakdown]


class RecurringIncomeCreate(StrictIncomeModel):
    title: str = Field(..., min_length=1, max_length=120)
    amount_minor: int = Field(..., gt=0, le=100_000_000_000)
    category_id: str = Field(..., min_length=24, max_length=24)
    account_id: str = Field(..., min_length=24, max_length=24)
    payment_method: PaymentMethod = "bank_transfer"
    frequency: RecurringFrequency
    custom_interval_days: int = Field(default=1, ge=1, le=365)
    start_date: datetime
    end_date: datetime | None = None
    is_active: bool = True
    description: str | None = Field(default=None, max_length=500)


class RecurringIncomeUpdate(StrictIncomeModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount_minor: int | None = Field(default=None, gt=0, le=100_000_000_000)
    category_id: str | None = Field(default=None, min_length=24, max_length=24)
    account_id: str | None = Field(default=None, min_length=24, max_length=24)
    payment_method: PaymentMethod | None = None
    frequency: RecurringFrequency | None = None
    custom_interval_days: int | None = Field(default=None, ge=1, le=365)
    end_date: datetime | None = None
    is_active: bool | None = None
    description: str | None = Field(default=None, max_length=500)


class RecurringIncomePublic(BaseModel):
    id: str
    title: str
    amount_minor: int
    currency: str
    minor_unit_exponent: int
    category_id: str
    category_name: str
    account_id: str
    account_name: str
    payment_method: PaymentMethod
    frequency: RecurringFrequency
    custom_interval_days: int
    start_date: datetime
    next_occurrence: datetime
    end_date: datetime | None
    is_active: bool
    description: str | None
    created_at: datetime
    updated_at: datetime

