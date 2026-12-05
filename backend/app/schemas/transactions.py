from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TransactionKind = Literal[
    "all",
    "income",
    "expense",
    "transfer",
    "refund",
    "reversal",
    "adjustment",
]
TransactionSort = Literal[
    "newest",
    "oldest",
    "highest_amount",
    "lowest_amount",
    "title_asc",
    "recently_updated",
]
TransactionDatePreset = Literal[
    "all",
    "today",
    "yesterday",
    "last_7_days",
    "last_30_days",
    "this_week",
    "last_week",
    "this_month",
    "last_month",
    "this_year",
    "custom",
]


class StrictTransactionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _validate_oid(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if len(value) != 24 or not all(ch in "0123456789abcdefABCDEF" for ch in value):
        raise ValueError("Invalid identifier format")
    return value


class TransactionAttachmentMeta(BaseModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    uploaded_at: datetime | None = None


class TransactionAuditEntry(BaseModel):
    id: str
    action: str
    summary: str
    changes: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class TransactionPublic(BaseModel):
    id: str
    title: str
    type: Literal["income", "expense", "transfer"]
    display_kind: Literal["income", "expense", "transfer", "refund", "reversal", "adjustment"]
    amount_minor: int
    currency: str
    minor_unit_exponent: int
    category_id: str | None
    category_name: str
    category_color: str
    account_id: str | None
    account_name: str
    transfer_group_id: str | None = None
    transfer_direction: Literal["in", "out"] | None = None
    counterparty_account_id: str | None = None
    counterparty_account_name: str | None = None
    is_refund: bool = False
    refund_of_id: str | None = None
    reversal_of_id: str | None = None
    is_adjustment: bool = False
    payment_method: str | None = None
    status: Literal["posted", "pending", "reversed"]
    is_archived: bool = False
    merchant: str | None = None
    description: str | None = None
    notes: str | None = None
    reference_number: str | None = None
    tags: list[str] = Field(default_factory=list)
    attachments_count: int = 0
    attachments: list[TransactionAttachmentMeta] = Field(default_factory=list)
    occurred_at: datetime
    created_at: datetime
    updated_at: datetime


class TransactionDetailResponse(BaseModel):
    transaction: TransactionPublic
    audit_history: list[TransactionAuditEntry]
    related_transaction: TransactionPublic | None = None


class TransactionUpdate(StrictTransactionModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount_minor: int | None = Field(default=None, gt=0, le=100_000_000_000)
    occurred_at: datetime | None = None
    category_id: str | None = None
    account_id: str | None = None
    payment_method: str | None = Field(default=None, max_length=40)
    merchant: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=400)
    notes: str | None = Field(default=None, max_length=600)
    reference_number: str | None = Field(default=None, max_length=80)
    tags: list[str] | None = None
    is_archived: bool | None = None

    @field_validator("category_id", "account_id")
    @classmethod
    def check_oid(cls, v: str | None) -> str | None:
        return _validate_oid(v)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in v[:20]:
            tag = item.strip()[:30]
            if tag and tag.lower() not in seen:
                seen.add(tag.lower())
                cleaned.append(tag)
        return cleaned


class TransactionReverseRequest(StrictTransactionModel):
    reason: str | None = Field(default=None, max_length=240)


class TransactionSummaryResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    total_income_minor: int
    total_expenses_minor: int
    net_cash_flow_minor: int
    total_transfers_minor: int
    transaction_count: int
    average_expense_minor: int
    largest_expense_minor: int
    largest_income_minor: int
    multi_currency_warning: bool
    currencies_present: list[str]


class TransactionListResponse(BaseModel):
    items: list[TransactionPublic]
    summary: TransactionSummaryResponse
    page: int
    page_size: int
    total_items: int
    total_pages: int
    next_cursor: str | None = None


class SavedFilterDefinition(StrictTransactionModel):
    date_preset: TransactionDatePreset = "all"
    start_date: date | None = None
    end_date: date | None = None
    kind: TransactionKind = "all"
    category_id: str | None = None
    account_id: str | None = None
    payment_method: str | None = Field(default=None, max_length=40)
    status: Literal["posted", "pending", "reversed"] | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    merchant: str | None = Field(default=None, max_length=80)
    tag: str | None = Field(default=None, max_length=30)
    min_amount_minor: int | None = Field(default=None, ge=0)
    max_amount_minor: int | None = Field(default=None, ge=0)
    exact_amount_minor: int | None = Field(default=None, ge=0)
    q: str | None = Field(default=None, max_length=100)
    sort: TransactionSort = "newest"
    include_archived: bool = False

    @field_validator("category_id", "account_id")
    @classmethod
    def check_oid(cls, v: str | None) -> str | None:
        return _validate_oid(v)

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str | None) -> str | None:
        return v.upper() if v else None

    @model_validator(mode="after")
    def validate_ranges(self) -> "SavedFilterDefinition":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must not precede start_date")
        if (
            self.min_amount_minor is not None
            and self.max_amount_minor is not None
            and self.max_amount_minor < self.min_amount_minor
        ):
            raise ValueError("max_amount_minor must not be less than min_amount_minor")
        return self


class SavedFilterCreate(StrictTransactionModel):
    name: str = Field(..., min_length=1, max_length=60)
    is_default: bool = False
    filters: SavedFilterDefinition


class SavedFilterUpdate(StrictTransactionModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    is_default: bool | None = None
    filters: SavedFilterDefinition | None = None


class SavedFilterPublic(BaseModel):
    id: str
    name: str
    is_default: bool
    filters: SavedFilterDefinition
    created_at: datetime
    updated_at: datetime


class BulkActionRequest(StrictTransactionModel):
    transaction_ids: list[str] = Field(..., min_length=1, max_length=100)
    action: Literal["reassign_category", "add_tags", "archive", "unarchive", "export"]
    category_id: str | None = None
    tags: list[str] = Field(default_factory=list)

    @field_validator("transaction_ids")
    @classmethod
    def check_tx_ids(cls, v: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in v:
            oid = _validate_oid(item)
            if oid and oid not in seen:
                seen.add(oid)
                cleaned.append(oid)
        if not cleaned:
            raise ValueError("At least one valid transaction_id is required")
        return cleaned

    @field_validator("category_id")
    @classmethod
    def check_cat_id(cls, v: str | None) -> str | None:
        return _validate_oid(v)


class BulkActionFailure(BaseModel):
    id: str
    reason: str


class BulkActionResponse(BaseModel):
    action: str
    total_requested: int
    succeeded_ids: list[str]
    failed: list[BulkActionFailure]
    csv_content: str | None = None
