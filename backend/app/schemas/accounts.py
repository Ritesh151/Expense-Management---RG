from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AccountType = Literal[
    "cash",
    "savings",
    "current",
    "bank",
    "credit_card",
    "digital_wallet",
    "investment",
    "other",
    "checking",
]

ASSET_ACCOUNT_TYPES = {
    "cash",
    "savings",
    "current",
    "bank",
    "digital_wallet",
    "investment",
    "other",
    "checking",
}


class StrictAccountModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _mask_account_number(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = "".join(ch for ch in raw if ch.isalnum())
    if not digits:
        return None
    last4 = digits[-4:]
    return f"****{last4}"


class AccountCreate(StrictAccountModel):
    name: str = Field(..., min_length=1, max_length=60)
    account_type: AccountType
    institution_name: str | None = Field(default=None, max_length=80)
    account_number_or_nickname: str | None = Field(default=None, max_length=32)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    opening_balance_minor: int = Field(default=0, ge=-100_000_000_000, le=100_000_000_000)
    credit_limit_minor: int | None = Field(default=None, ge=0, le=100_000_000_000)
    billing_cycle_day: int | None = Field(default=None, ge=1, le=31)
    due_day: int | None = Field(default=None, ge=1, le=31)
    description: str | None = Field(default=None, max_length=240)
    icon: str = Field(default="landmark", min_length=1, max_length=40)
    color: str = Field(default="#577A62", pattern=r"^#[0-9A-Fa-f]{6}$")
    is_default: bool = False
    include_in_net_worth: bool = True

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def validate_credit_card_fields(self) -> "AccountCreate":
        if self.account_type == "credit_card" and self.credit_limit_minor is None:
            raise ValueError("credit_limit_minor is required for credit_card accounts")
        return self


class AccountUpdate(StrictAccountModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    institution_name: str | None = Field(default=None, max_length=80)
    account_number_or_nickname: str | None = Field(default=None, max_length=32)
    credit_limit_minor: int | None = Field(default=None, ge=0, le=100_000_000_000)
    billing_cycle_day: int | None = Field(default=None, ge=1, le=31)
    due_day: int | None = Field(default=None, ge=1, le=31)
    description: str | None = Field(default=None, max_length=240)
    icon: str | None = Field(default=None, min_length=1, max_length=40)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    is_default: bool | None = None
    is_archived: bool | None = None
    include_in_net_worth: bool | None = None


class AccountPublic(BaseModel):
    id: str
    name: str
    account_type: AccountType
    is_liability: bool
    institution_name: str | None
    masked_identifier: str | None
    currency: str
    minor_unit_exponent: int
    opening_balance_minor: int
    current_balance_minor: int
    outstanding_liability_minor: int
    credit_limit_minor: int | None
    available_credit_minor: int | None
    billing_cycle_day: int | None
    due_day: int | None
    description: str | None
    icon: str
    color: str
    is_default: bool
    is_archived: bool
    include_in_net_worth: bool
    created_at: datetime
    updated_at: datetime


class TransferCreate(StrictAccountModel):
    source_account_id: str = Field(..., min_length=24, max_length=24)
    destination_account_id: str = Field(..., min_length=24, max_length=24)
    amount_minor: int = Field(..., gt=0, le=100_000_000_000)
    exchange_rate: Decimal | None = Field(default=None, gt=0)
    occurred_at: datetime
    description: str | None = Field(default=None, max_length=240)
    reference_number: str | None = Field(default=None, max_length=80)
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=80)

    @model_validator(mode="after")
    def validate_distinct_accounts(self) -> "TransferCreate":
        if self.source_account_id == self.destination_account_id:
            raise ValueError("Source and destination accounts must be different")
        return self


class TransferPublic(BaseModel):
    id: str
    source_account_id: str
    source_account_name: str
    destination_account_id: str
    destination_account_name: str
    source_amount_minor: int
    source_currency: str
    source_exponent: int
    destination_amount_minor: int
    destination_currency: str
    destination_exponent: int
    exchange_rate: str
    occurred_at: datetime
    description: str | None
    reference_number: str | None
    status: Literal["posted", "reversed"]
    created_at: datetime


class AccountSummaryResponse(BaseModel):
    currency: str
    minor_unit_exponent: int
    total_assets_minor: int
    total_liabilities_minor: int
    net_worth_minor: int
    active_accounts_count: int
    accounts: list[AccountPublic]
    recent_transfers: list[TransferPublic]


class AccountTransactionItem(BaseModel):
    id: str
    title: str
    type: Literal["income", "expense", "transfer"]
    transfer_direction: Literal["in", "out"] | None
    amount_minor: int
    currency: str
    minor_unit_exponent: int
    category_name: str
    occurred_at: datetime
    status: Literal["posted", "pending", "reversed"]
    reference_number: str | None


class AccountTransactionsResponse(BaseModel):
    items: list[AccountTransactionItem]
    page: int
    page_size: int
    total_items: int
    total_pages: int


class CategoryCreate(StrictAccountModel):
    name: str = Field(..., min_length=1, max_length=50)
    type: Literal["income", "expense"]
    description: str | None = Field(default=None, max_length=200)
    icon: str = Field(default="tag", min_length=1, max_length=40)
    color: str = Field(default="#577A62", pattern=r"^#[0-9A-Fa-f]{6}$")
    is_active: bool = True


class CategoryUpdate(StrictAccountModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    icon: str | None = Field(default=None, min_length=1, max_length=40)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    is_active: bool | None = None


class CategoryPublic(BaseModel):
    id: str
    name: str
    type: Literal["income", "expense"]
    description: str | None
    icon: str
    color: str
    is_active: bool
    is_system: bool
    transaction_count: int
    created_at: datetime
    updated_at: datetime
