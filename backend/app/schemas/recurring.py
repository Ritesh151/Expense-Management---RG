from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

RecurringTxType = Literal["income", "expense"]
RecurringFrequencyType = Literal[
    "daily",
    "weekly",
    "biweekly",
    "monthly",
    "quarterly",
    "half_yearly",
    "yearly",
    "custom",
]
AutomationMode = Literal["reminder_only", "scheduled_draft", "auto_post"]
RecurringRuleStatus = Literal["active", "paused", "cancelled", "ended"]
OccurrenceStatus = Literal[
    "scheduled",
    "due",
    "pending",
    "posted",
    "skipped",
    "failed",
    "cancelled",
]


class StrictRecurringModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _validate_oid(value: str, label: str = "identifier") -> str:
    if len(value) != 24 or not all(ch in "0123456789abcdefABCDEF" for ch in value):
        raise ValueError(f"Invalid {label}")
    return value


class RecurringRuleCreate(StrictRecurringModel):
    title: str = Field(..., min_length=1, max_length=120)
    type: RecurringTxType
    amount_minor: int = Field(..., gt=0, le=100_000_000_000)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    category_id: str
    account_id: str
    payment_method: str | None = Field(default=None, max_length=40)
    merchant: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=400)
    notes: str | None = Field(default=None, max_length=400)
    frequency: RecurringFrequencyType = "monthly"
    interval: int = Field(default=1, ge=1, le=365)
    custom_interval_days: int = Field(default=30, ge=1, le=3650)
    weekdays: list[int] = Field(default_factory=list)
    day_of_month: int | None = Field(default=None, ge=1, le=31)
    month_of_year: int | None = Field(default=None, ge=1, le=12)
    start_date: date
    end_date: date | None = None
    timezone: str = Field(default="UTC", max_length=64)
    max_occurrences: int | None = Field(default=None, ge=1, le=1000)
    automation_mode: AutomationMode = "reminder_only"
    reminder_days_before: int = Field(default=1, ge=0, le=30)
    reminders_enabled: bool = True

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str) -> str:
        return v.upper()

    @field_validator("category_id", "account_id")
    @classmethod
    def check_oids(cls, v: str) -> str:
        return _validate_oid(v)

    @field_validator("weekdays")
    @classmethod
    def check_weekdays(cls, v: list[int]) -> list[int]:
        return sorted({d for d in v if 0 <= d <= 6})

    @model_validator(mode="after")
    def check_dates(self) -> "RecurringRuleCreate":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date must not precede start_date")
        return self


class RecurringRuleUpdate(StrictRecurringModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount_minor: int | None = Field(default=None, gt=0, le=100_000_000_000)
    category_id: str | None = None
    account_id: str | None = None
    payment_method: str | None = Field(default=None, max_length=40)
    merchant: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=400)
    notes: str | None = Field(default=None, max_length=400)
    frequency: RecurringFrequencyType | None = None
    interval: int | None = Field(default=None, ge=1, le=365)
    custom_interval_days: int | None = Field(default=None, ge=1, le=3650)
    weekdays: list[int] | None = None
    day_of_month: int | None = Field(default=None, ge=1, le=31)
    month_of_year: int | None = Field(default=None, ge=1, le=12)
    end_date: date | None = None
    next_occurrence_date: date | None = None
    timezone: str | None = Field(default=None, max_length=64)
    max_occurrences: int | None = Field(default=None, ge=1, le=1000)
    automation_mode: AutomationMode | None = None
    reminder_days_before: int | None = Field(default=None, ge=0, le=30)
    reminders_enabled: bool | None = None

    @field_validator("category_id", "account_id")
    @classmethod
    def check_oids(cls, v: str | None) -> str | None:
        return _validate_oid(v) if v is not None else None


class RecurringRulePublic(BaseModel):
    id: str
    title: str
    type: RecurringTxType
    amount_minor: int
    currency: str
    minor_unit_exponent: int
    category_id: str
    category_name: str
    category_color: str
    account_id: str
    account_name: str
    payment_method: str | None
    merchant: str | None
    description: str | None
    notes: str | None
    frequency: RecurringFrequencyType
    interval: int
    custom_interval_days: int
    weekdays: list[int]
    day_of_month: int | None
    month_of_year: int | None
    start_date: date
    end_date: date | None
    next_occurrence: datetime
    timezone: str
    max_occurrences: int | None
    generated_count: int
    automation_mode: AutomationMode
    reminder_days_before: int
    reminders_enabled: bool
    status: RecurringRuleStatus
    last_executed_at: datetime | None = None
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime


class RecurringOccurrencePublic(BaseModel):
    id: str
    recurring_id: str
    title: str
    type: RecurringTxType
    amount_minor: int
    currency: str
    minor_unit_exponent: int
    scheduled_for_utc: datetime
    status: OccurrenceStatus
    automation_mode: AutomationMode
    transaction_id: str | None = None
    retry_count: int = 0
    error_message: str | None = None
    is_forecast: bool = False
    created_at: datetime
    updated_at: datetime


class RecurringForecastResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    horizon_days: int
    expected_income_minor: int
    expected_expenses_minor: int
    expected_net_cash_flow_minor: int
    is_estimate: bool = True
    disclaimer: str
    upcoming_items: list[RecurringOccurrencePublic]


class RecurringCalendarResponse(BaseModel):
    start_date: date
    end_date: date
    items: list[RecurringOccurrencePublic]


class RecurringDashboardSummary(BaseModel):
    currency: str
    minor_unit_exponent: int
    active_count: int
    paused_count: int
    due_count: int
    failed_count: int
    upcoming_income_minor: int
    upcoming_expenses_minor: int
    rules: list[RecurringRulePublic]
    recent_occurrences: list[RecurringOccurrencePublic]
